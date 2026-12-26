# -*- coding: utf-8 -*-
"""ToneKit 命令行入口。

示例：
    python -m tonekit brands
    python -m tonekit separate song.mp3 -o out
    python -m tonekit run song.mp3 --brand fender --model stratocaster -o out
    python -m tonekit run song.mp3 --brand ltd --model ec1000 --pickup HH --style metal
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .guitar_db import get_db
from .features import extract_features
from .recommend import recommend
from .chain import render_chain
from .separation import separate_guitar, MODELS
from .hardware import adapt_to_hardware, list_profiles


def _print_json(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def _cmd_brands(args) -> None:
    db = get_db()
    for b in db.list_brands():
        print(f"\n{b['name']}  ({b['id']})  [{b['tier']}] {b['country']}")
        for m in b["models"]:
            pickup = m.get("pickup") or "-"
            print(f"    {m['name']:<32} [{pickup}]  ({m['id']})")


def _cmd_pickups(args) -> None:
    db = get_db()
    for code, cfg in db.configs.items():
        print(f"{code:<5} {cfg['name']} —— {cfg['description']}")


def _cmd_styles(args) -> None:
    db = get_db()
    for s in db.styles:
        print(f"{s['id']:<18} {s['name']}  {s.get('tagline', '')}")


def _cmd_hardware(args) -> None:
    for p in list_profiles():
        print(f"{p['id']:<16} [{p['type']}] 块数上限 {p['max_blocks']:>2}  {p['name']}")
        if p.get("note"):
            print(f"{'':<16} {p['note']}")


def _apply_hardware(rec: dict, args) -> dict:
    hw_id = getattr(args, "hardware", None)
    if not hw_id:
        return rec
    plan = adapt_to_hardware(rec, hw_id, getattr(args, "max_blocks", None))
    if plan is None:
        return rec
    rec["full_steps"] = rec["steps"]
    rec["hardware_plan"] = plan
    rec["steps"] = plan["steps"]
    return rec


def _print_hardware_plan(rec: dict) -> None:
    plan = rec.get("hardware_plan")
    if not plan:
        return
    print("\n" + "#" * 60)
    print(f"设备适配：{plan['profile_name']}")
    print("#" * 60)
    print(plan["summary"])
    print(plan.get("flow_diagram", ""))
    for step in plan["steps"]:
        params = ", ".join(f"{k}={v}" for k, v in step.get("params", {}).items())
        print(f"  {step['order']}. {step['name']}  {params}")
    for d in plan.get("exclusive_decisions", []):
        print(f"  二选一：保留 {d['kept']}，舍弃 {('、'.join(d['dropped']))}（{d['reason']}）")
    for r in plan.get("removed", []):
        print(f"  移除 {r['name']}：{r['reason']}")
    for n in plan.get("param_notes", []):
        print(f"  参数限制：{n}")
    for m in plan.get("manual", []):
        print(f"  需手动：{m}")


def _cmd_separate(args) -> None:
    info = separate_guitar(
        args.input, args.outdir,
        model_name=args.model,
        device=args.device,
        save_all_stems=args.all_stems,
    )
    print(f"设备: {info['device']} | 模型: {info['model']} | 时长: {info['duration_s']}s")
    if info.get("extracted_audio"):
        print(f"视频音轨已提取: {info['extracted_audio']}")
    print(f"吉他轨已保存: {info['guitar_path']}")


def _analyze_file(path: str) -> dict:
    feats = extract_features(path)
    print("=" * 60)
    print(f"音色分析：{Path(path).name}（{feats['duration_s']}s）")
    print("=" * 60)
    for k, v in feats["scores"].items():
        print(f"  {k:<12}: {v:.2f}")
    print("  原始指标:")
    for k, v in feats["raw"].items():
        print(f"    {k:<22}: {v}")
    print("  解读:")
    for e in feats["evidence"]:
        print(f"    - {e}")
    return feats


def _cmd_analyze(args) -> None:
    feats = _analyze_file(args.input)
    if args.json:
        out = Path(args.json)
        out.write_text(json.dumps(feats, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n已写入 {out}")


def _resolve(args):
    db = get_db()
    guitar = db.resolve_guitar(
        brand_id=args.brand,
        model_id=args.model,
        pickup_override=args.pickup,
    )
    return db, guitar


def _cmd_recommend(args) -> None:
    feats = extract_features(args.input)
    db, guitar = _resolve(args)
    rec = recommend(feats, guitar, style_id=args.style, db=db)
    _apply_hardware(rec, args)
    print("\n" + "=" * 60)
    print(rec["summary"])
    print("=" * 60)
    print(rec["flow_diagram"])
    print("-" * 60)
    for step in rec["steps"]:
        params = ", ".join(f"{k}={v}" for k, v in step.get("params", {}).items())
        print(f"{step['order']}. {step['name']}  {params}")
        if step.get("reason"):
            print(f"    理由：{step['reason']}")
    if rec["warnings"]:
        print("\n提示：")
        for w in rec["warnings"]:
            print(f"  ! {w}")
    if rec["alternatives"]:
        print("\n其他可能风格：" + "、".join(
            f"{a['name']}({a['score']:.0%})" for a in rec["alternatives"][:3]
        ))
    _print_hardware_plan(rec)
    if args.json:
        Path(args.json).write_text(
            json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"\n推荐结果已保存: {args.json}")


def _cmd_render(args) -> None:
    rec = json.loads(Path(args.recommendation).read_text(encoding="utf-8"))
    report = render_chain(args.input, args.output, rec)
    print(f"已渲染: {report['output']}")
    print(f"生效效果: {[s['name'] for s in report['applied']]}")
    if report["skipped"]:
        print("跳过:")
        for s in report["skipped"]:
            print(f"  - {s['name']}: {s['reason']}")
    for n in report["notes"]:
        print(f"注: {n}")


def _cmd_run(args) -> None:
    out_dir = Path(args.outdir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print("[1/4] AI 分轨中（首次运行会自动下载模型权重）...")
    sep = separate_guitar(
        args.input, out_dir,
        model_name=args.demucs_model, device=args.device,
        save_all_stems=args.all_stems,
    )
    guitar_wav = sep["guitar_path"]

    print("[2/4] 提取音色特征...")
    feats = extract_features(guitar_wav)
    for e in feats["evidence"]:
        print(f"  - {e}")

    print("[3/4] 匹配风格与效果链...")
    db, guitar = _resolve(args)
    rec = recommend(feats, guitar, style_id=args.style, db=db)
    _apply_hardware(rec, args)
    (out_dir / "recommendation.json").write_text(
        json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(rec["summary"])
    print(rec["flow_diagram"])
    for step in rec["steps"]:
        print(f"  {step['order']}. {step['name']}")
    for w in rec["warnings"]:
        print(f"  ! {w}")
    _print_hardware_plan(rec)

    print("[4/4] 渲染处理后吉他轨...")
    processed = out_dir / f"{Path(args.input).stem}.tonekit.wav"
    report = render_chain(guitar_wav, processed, rec)
    print(f"完成！输出目录: {out_dir}")
    print(f"  - 吉他分轨: {guitar_wav}")
    print(f"  - 推荐配置: {out_dir / 'recommendation.json'}")
    print(f"  - 效果链音频: {processed}")
    for n in report["notes"]:
        print(f"  注: {n}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tonekit", description="本地 AI 扒歌与吉他音色搭配工具")
    p.add_argument("--version", action="version", version=f"tonekit {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("brands", help="列出全部品牌与型号").set_defaults(func=_cmd_brands)
    sub.add_parser("pickups", help="列出拾音器布局").set_defaults(func=_cmd_pickups)
    sub.add_parser("styles", help="列出风格模板").set_defaults(func=_cmd_styles)
    sub.add_parser("hardware", help="列出设备能力档案").set_defaults(func=_cmd_hardware)

    sp = sub.add_parser("separate", help="仅分轨（支持 mp4/mov/mkv 等视频，自动提取音轨）")
    sp.add_argument("input", help="歌曲音频或视频文件")
    sp.add_argument("-o", "--outdir", default="output")
    sp.add_argument("--model", default="htdemucs_6s", choices=list(MODELS))
    sp.add_argument("--device", choices=["cuda", "cpu"])
    sp.add_argument("--all-stems", action="store_true")
    sp.set_defaults(func=_cmd_separate)

    sp = sub.add_parser("analyze", help="分析吉他音频特征")
    sp.add_argument("input")
    sp.add_argument("--json")
    sp.set_defaults(func=_cmd_analyze)

    sp = sub.add_parser("recommend", help="分析并推荐效果链")
    sp.add_argument("input")
    sp.add_argument("--brand", help="品牌 id，如 fender / ltd / strandberg")
    sp.add_argument("--model", help="型号 id，如 stratocaster / ec1000")
    sp.add_argument("--pickup", help="强制拾音器布局，如 HSH / HH / SSS")
    sp.add_argument("--style", help="强制风格 id，如 metal / blues")
    sp.add_argument("--hardware", help="设备档案 id，如 boss_me80 / nux_mg300 / generic_multi")
    sp.add_argument("--max-blocks", type=int, help="自定义设备效果块上限（配合 custom 使用）")
    sp.add_argument("--json")
    sp.set_defaults(func=_cmd_recommend)

    sp = sub.add_parser("render", help="按推荐 JSON 渲染音频")
    sp.add_argument("input", help="吉他轨 wav")
    sp.add_argument("--recommendation", required=True)
    sp.add_argument("-o", "--output", required=True)
    sp.set_defaults(func=_cmd_render)

    sp = sub.add_parser("run", help="一键：分轨→分析→推荐→渲染（支持视频输入）")
    sp.add_argument("input", help="歌曲音频或视频文件（mp4/mov/mkv 等）")
    sp.add_argument("-o", "--outdir", default="output")
    sp.add_argument("--brand")
    sp.add_argument("--model")
    sp.add_argument("--pickup")
    sp.add_argument("--style")
    sp.add_argument("--hardware", help="设备档案 id，如 boss_me80 / zoom_g1xon")
    sp.add_argument("--max-blocks", type=int, help="自定义效果块上限")
    sp.add_argument("--demucs-model", default="htdemucs_6s", choices=list(MODELS))
    sp.add_argument("--device", choices=["cuda", "cpu"])
    sp.add_argument("--all-stems", action="store_true")
    sp.set_defaults(func=_cmd_run)

    return p


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    args = build_parser().parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
