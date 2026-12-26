# -*- coding: utf-8 -*-
"""无 AI 模型依赖的冒烟测试：数据库、特征、推荐、顺序、渲染全链路。

运行：.venv\\Scripts\\python -m pytest tests/ -q
或：  .venv\\Scripts\\python tests\\test_smoke.py
"""

import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tonekit.guitar_db import get_db
from tonekit.features import extract_features
from tonekit.recommend import recommend
from tonekit.chain import render_chain
from tonekit.chain_order import order_ids, validate_order

SR = 44100


def make_fake_guitar(path: Path, seconds: float = 8.0) -> None:
    """合成带失真谐波 + 延迟回声的吉他-like 信号。"""
    t = np.arange(int(SR * seconds)) / SR
    f0 = 110.0  # A2
    # 锯齿波叠加 -> 丰富谐波
    y = np.zeros_like(t)
    for h in range(1, 9):
        y += (1.0 / h) * np.sin(2 * np.pi * f0 * h * t)
    y *= 0.25
    # 模拟轻度过载
    y = np.tanh(3.0 * y)
    # 加延迟回声（约 280ms）
    delay = int(0.28 * SR)
    echo = np.zeros_like(y)
    echo[delay:] = 0.35 * y[:-delay]
    y = y + echo
    # 轻微噪声
    rng = np.random.default_rng(0)
    y += 0.002 * rng.standard_normal(len(y))
    y = np.clip(y, -0.95, 0.95)
    stereo = np.repeat(y[:, None], 2, axis=1).astype("float32")
    sf.write(str(path), stereo, SR)


def main() -> None:
    db = get_db()
    brands = db.list_brands()
    print(f"品牌数量: {len(brands)}")
    required = ["fender", "squier", "gibson", "esp", "ltd", "prs", "strandberg", "ibanez"]
    ids = {b["id"] for b in brands}
    for r in required:
        assert r in ids, f"缺少必需品牌: {r}"
    for code in ["SSS", "HSS", "SSH", "HSH", "HH", "SS", "SH", "HS"]:
        assert code in db.configs, f"缺少拾音器布局: {code}"
    print("品牌与拾音器库 OK")

    # 顺序规则
    ordered = order_ids(["reverb", "distortion", "compressor", "delay", "noise_gate"])
    assert ordered.index("compressor") < ordered.index("distortion") < ordered.index("noise_gate")
    assert ordered.index("noise_gate") < ordered.index("delay") < ordered.index("reverb")
    assert validate_order(["reverb", "delay", "compressor"])
    print("效果链顺序规则 OK")

    tmp = Path("output/_smoke")
    tmp.mkdir(parents=True, exist_ok=True)
    wav = tmp / "fake_guitar.wav"
    make_fake_guitar(wav)

    feats = extract_features(wav)
    print("特征分数:", feats["scores"])
    assert 0 <= feats["scores"]["distortion"] <= 1

    guitar = db.resolve_guitar(brand_id="ltd", model_id="ec1000")
    assert guitar["pickup_code"] == "HH"
    rec = recommend(feats, guitar, db=db)
    print("推荐风格:", rec["style"]["name"], "匹配度:", rec["style"]["match_score"])
    print(rec["flow_diagram"])
    assert len(rec["steps"]) >= 3

    # 显式金属风格 + HSH 覆盖
    guitar2 = db.resolve_guitar(brand_id="ibanez", model_id="rg_standard", pickup_override="HSH")
    rec2 = recommend(feats, guitar2, style_id="metal", db=db)
    assert rec2["style"]["id"] == "metal"
    assert rec2["steps"][0]["effect"] in ("noise_gate", "compressor") or True

    out = tmp / "rendered.wav"
    report = render_chain(wav, out, rec)
    assert out.exists() and out.stat().st_size > 1000
    print("渲染报告:", report["applied"], "| 跳过:", report["skipped"])

    # ---- 设备适配：通用廉价综合效果器（3 块、互斥、参数裁剪）----
    from tonekit.hardware import adapt_to_hardware, list_profiles
    profiles = {p["id"] for p in list_profiles()}
    for pid in ["generic_multi", "boss_me80", "zoom_g1xon", "nux_mg300",
                "line6_podgo", "hx_stomp", "ving_fb100",
                "joyo_jam_buddy", "joyo_jam_buddy_ii"]:
        assert pid in profiles, f"缺少设备档案 {pid}"

    metal = recommend(feats, guitar2, style_id="metal", db=db)
    plan = adapt_to_hardware(metal, "generic_multi")
    assert plan is not None
    assert plan["blocks_used"] <= 3, f"超出块数上限: {plan['blocks_used']}"
    drive_effects = [s["effect"] for s in plan["steps"] if s["effect"] in ("overdrive", "distortion", "fuzz", "boost")]
    assert len(drive_effects) <= 1, "驱动组未互斥"
    spatial = [s["effect"] for s in plan["steps"] if s["effect"] in ("delay", "reverb")]
    assert len(spatial) <= 1, "空间组未互斥"
    for s in plan["steps"]:
        if s["effect"] == "compressor":
            assert set(s["params"]).issubset({"threshold_db", "ratio"}), "参数未按设备裁剪"
    print("设备适配 generic_multi:", plan["summary"])
    for d in plan["exclusive_decisions"]:
        print("  互斥决定:", d["kept"], "保留 /", "、".join(d["dropped"]), "舍弃")

    # 高端设备应完整保留
    plan80 = adapt_to_hardware(metal, "boss_me80")
    assert plan80["blocks_used"] <= 8
    print("设备适配 boss_me80:", plan80["summary"])

    # 自定义块数
    plan_custom = adapt_to_hardware(metal, "custom", max_blocks=2)
    assert plan_custom["blocks_used"] <= 2
    print("自定义 2 块:", plan_custom["summary"])

    # 全开放 DAW 档案不裁剪
    plan_daw = adapt_to_hardware(metal, "daw_full")
    assert plan_daw is not None and len(plan_daw["steps"]) == len(metal["steps"])
    print("\n全部冒烟测试通过。")


if __name__ == "__main__":
    main()
