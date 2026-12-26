# -*- coding: utf-8 -*-
"""ToneKit 网页界面（Gradio）。

启动：.venv\\Scripts\\python webapp\\app.py
浏览器打开 http://127.0.0.1:7860

所有音频处理均在本机完成，不上传任何文件。
"""

from __future__ import annotations

import copy
import json
import sys
import tempfile
from pathlib import Path

import gradio as gr

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tonekit.guitar_db import get_db
from tonekit.features import extract_features
from tonekit.recommend import recommend, apply_feedback
from tonekit.chain import render_chain
from tonekit.separation import separate_guitar
from tonekit.media import extract_audio, is_video
from tonekit.midi_synth import render_midi_to_wav
from tonekit.hardware import adapt_to_hardware, list_profiles
from tonekit.chain_visual import render_chain_html, render_tone_profile

DB = get_db()

PICKUP_CHOICES = ["跟随型号（不覆盖）"] + list(DB.configs.keys())
STYLE_CHOICES = [("🎯 按原曲音色自动拟合（推荐，直接反推参数）", "")] + [
    (f"强制按风格模板：{s['name']}", s["id"]) for s in DB.styles
]
BRAND_CHOICES = [(f"{b['name']}（{b['id']}）", b["id"]) for b in DB.list_brands()]
HARDWARE_CHOICES = [("DAW/独立单块（不限）", "")] + [
    (f"{p['name']}（{p['max_blocks']} 块）", p["id"]) for p in list_profiles()
]


def model_choices(brand_id: str):
    if not brand_id:
        return [], None
    brand = DB.get_brand(brand_id)
    choices = [(f"{m['name']} [{m.get('pickup') or '-'}]", m["id"]) for m in brand.get("models", [])]
    return choices, choices[0][1] if choices else None


def _pickup_override(label: str) -> str | None:
    if not label or label.startswith("跟随"):
        return None
    return label


def hardware_section_md(plan: dict) -> str:
    """设备适配明细 Markdown（首次分析与反馈重绘共用）。"""
    ex = "\n".join(
        f"- 二选一：保留 **{d['kept']}**，舍弃 {('、'.join(d['dropped']))}（{d['reason']}）"
        for d in plan.get("exclusive_decisions", [])
    )
    removed = "\n".join(
        f"- {r['name']}：{r['reason']}" for r in plan.get("removed", [])
    )
    pnotes = "\n".join(f"- {n}" for n in plan.get("param_notes", []))
    manual = "\n".join(f"- {m}" for m in plan.get("manual", []))
    return f"""### 设备适配：{plan['profile_name']}（{plan['blocks_used']}/{plan['max_blocks']} 块）
{plan['summary']}

{ex}
{removed}
{pnotes}
{manual}
"""


def steps_table(rec: dict) -> list[list]:
    rows = []
    for s in rec["steps"]:
        params = "，".join(f"{k}={v}" for k, v in s.get("params", {}).items())
        rows.append([s["order"], s["name"], s.get("position", ""), params, s.get("reason", "")])
    return rows


def report_markdown(rec: dict, render_report: dict | None = None) -> str:
    """生成文字报告（目标拟合 / 风格模板两种模式通用）。"""
    feats = rec.get("features", {})
    evidence = "\n".join(f"- {e}" for e in feats.get("evidence", [])) or "无"
    warnings = "\n".join(f"- {w}" for w in rec.get("warnings", [])) or "无"
    hardware_md = (
        hardware_section_md(rec["hardware_plan"]) if rec.get("hardware_plan") else ""
    )

    if rec.get("fit_mode") == "target":
        ref = rec.get("reference_style")
        title = "🎯 原曲音色反向拟合方案"
        sub = (
            f"特征覆盖度 **{rec.get('fit_coverage', 0):.0%}**"
            + (f"｜参考风格：{ref['name']}（{ref['match_score']:.0%}）" if ref else "")
        )
        mode_note = (
            "> 本方案不是套风格预设：每个参数都由软件实测的原曲吉他特征直接反推。"
            "请在你的效果器上照参数设置，用自己的吉他试奏，再用下方「试听反馈」微调。"
        )
    else:
        title = f"{rec['style']['name']}（风格匹配度 {rec['style']['match_score']:.0%}）"
        sub = ""
        mode_note = ""

    skipped = notes = "无"
    if render_report:
        skipped = "\n".join(
            f"- {x['name']}：{x['reason']}" for x in render_report.get("skipped", [])
        ) or "无"
        notes = "\n".join(f"- {n}" for n in render_report.get("notes", [])) or "无"

    feedback_log = rec.get("feedback_log") or []
    feedback_md = ""
    if feedback_log:
        feedback_md = "### 你的反馈调整记录\n" + "\n".join(f"- {m}" for m in feedback_log) + "\n"

    return f"""## {title}

{sub}

**{rec['summary']}**

{mode_note}

### 信号流顺序（吉他 → 音箱）
```
{rec['flow_diagram']}
```

### 音色分析（软件听到的证据）
{evidence}

{hardware_md}
{feedback_md}
### 提示与注意
{warnings}

### 渲染说明
{notes}

### 未本地渲染的效果（建议在 DAW/设备中补全）
{skipped}

### 其他参考风格
{('、'.join(f"{a['name']}({a['score']:.0%})" for a in rec.get('alternatives', [])[:4])) or '—'}
"""


def run_pipeline(audio_path, brand_label, model_id, pickup_label, style_id, hardware_id, do_separate, progress=gr.Progress()):
    if not audio_path:
        raise gr.Error("请先上传音频文件")

    brand_id = None
    if brand_label:
        # Gradio 元组选项回传的是 value（品牌 id）；兼容直接传入显示文本
        if brand_label in {b["id"] for b in DB.list_brands()}:
            brand_id = brand_label
        else:
            brand_id = brand_label.split("（")[-1].rstrip("）")

    workdir = Path(tempfile.mkdtemp(prefix="tonekit_"))

    # 视频输入：无论是否分轨，都先提取音轨（soundfile 不能直接读 MP4/AAC）
    source_audio = audio_path
    try:
        if is_video(Path(audio_path)):
            extracted_input = workdir / "input.extracted.wav"
            extract_audio(audio_path, extracted_input)
            source_audio = str(extracted_input)
    except Exception as exc:
        raise gr.Error(
            "无法从视频中提取音轨：文件可能损坏或没有音轨。"
            f"技术信息：{type(exc).__name__}: {str(exc)[:150]}"
        )

    guitar_wav = source_audio

    try:
        if do_separate:
            progress(0.1, desc="AI 分轨中（首次运行需下载模型）...")
            sep = separate_guitar(source_audio, workdir)
            guitar_wav = sep["guitar_path"]

        progress(0.5, desc="提取音色特征...")
        feats = extract_features(guitar_wav)
    except gr.Error:
        raise
    except Exception as exc:
        raise gr.Error(
            "无法读取这个音频/视频文件。常见原因：文件上传不完整或已损坏、"
            "视频里没有音轨、或编码格式不受支持（建议先用 ffmpeg/格式工厂转为 MP4/WAV）。"
            f"技术信息：{type(exc).__name__}: {str(exc)[:200]}"
        )

    progress(0.65, desc="反向拟合效果器参数...")
    guitar = DB.resolve_guitar(
        brand_id=brand_id or None,
        model_id=model_id or None,
        pickup_override=_pickup_override(pickup_label),
    )
    rec = recommend(feats, guitar, style_id=style_id or None, db=DB)

    # 按真实设备能力裁剪方案
    if hardware_id:
        plan = adapt_to_hardware(rec, hardware_id)
        if plan:
            rec["full_steps"] = rec["steps"]
            rec["hardware_plan"] = plan
            rec["steps"] = plan["steps"]

    progress(0.85, desc="渲染效果链...")
    out_wav = workdir / "tonekit_result.wav"
    render_report = render_chain(guitar_wav, out_wav, rec)
    (workdir / "recommendation.json").write_text(
        json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    chain_html = render_chain_html(rec)
    profile_html = render_tone_profile(rec)

    md = report_markdown(rec, render_report)
    state = {"rec": rec, "guitar_wav": str(guitar_wav),
             "source_file": source_audio,
             "workdir": str(workdir), "feedback_count": 0,
             "dry_input": None, "midi_input": None}

    return (
        md,
        profile_html,
        chain_html,
        steps_table(rec),
        str(guitar_wav),
        str(out_wav),
        str(workdir / "recommendation.json"),
        json.dumps(rec, ensure_ascii=False, indent=2),
        state,
    )


def _dry_render_rec(rec: dict, skip_amp: bool) -> dict:
    """干声已带音箱/箱体模拟（如 FB-100 干净预设录音）时，跳过软件的 AMP/CAB，
    避免二次前级失真与箱体染色；驱动/压缩/EQ/空间等效果照常叠加。"""
    if not skip_amp:
        return rec
    r = copy.deepcopy(rec)
    r["steps"] = [s for s in r["steps"] if s.get("effect") not in ("amp_sim", "cabinet")]
    return r


def render_my_dry(dry_file, skip_amp, state: dict):
    """上传/选择干声后，用当前方案渲染标准对照音频。

    若②区未选文件，自动回退使用①区主上传的文件（防止用户传错位置）。
    """
    if not state or not state.get("rec"):
        raise gr.Error("请先在上方点「① 开始分析原曲并搭配」，得到效果器参数后再生成干声对照")

    used_fallback = False
    source = dry_file
    if not source:
        source = state.get("source_file")
        used_fallback = bool(source)
    if not source:
        raise gr.Error(
            "没有检测到干声文件。请在「② 我的吉他干声」区域点上传框选择文件"
            "（音频或视频均可），选好后再点渲染按钮。"
        )

    workdir = Path(state["workdir"])
    dry_in = Path(source)
    try:
        if is_video(dry_in):
            extracted = workdir / "my_dry.extracted.wav"
            extract_audio(dry_in, extracted)
            dry_in = extracted
        # 先验证干声可解码，给出友好错误
        extract_features(str(dry_in))
    except gr.Error:
        raise
    except Exception as exc:
        raise gr.Error(
            "无法读取干声文件，请确认上传完整且为未加效果的吉他 DI 录音；"
            f"视频会自动提取音轨。技术信息：{type(exc).__name__}: {str(exc)[:150]}"
        )

    state["dry_input"] = str(dry_in)
    state["dry_skip_amp"] = bool(skip_amp)
    out_wav = workdir / "my_dry_reference.wav"
    render_chain(str(dry_in), out_wav, _dry_render_rec(state["rec"], bool(skip_amp)))
    if used_fallback:
        gr.Info("②区未选文件，已自动使用①区上传的文件作为干声；对照音频就在本按钮下方")
    else:
        gr.Info("已用当前参数处理你的干声，对照音频就在本按钮下方，可直接播放")
    return str(out_wav), state


def render_my_midi(midi_file, state: dict):
    """Guitar Pro 式：MIDI 乐谱 → 吉他音源（采样/合成）→ 当前效果链。"""
    if not midi_file:
        raise gr.Error("请先选择 MIDI 文件（Guitar Pro 中可「导出 MIDI」）")
    if not state or not state.get("rec"):
        raise gr.Error("请先分析原曲得到效果器参数，再生成 MIDI 对照音色")

    workdir = Path(state["workdir"])
    midi_dry = workdir / "midi_dry.wav"
    try:
        stats = render_midi_to_wav(midi_file, midi_dry)
    except Exception as exc:
        raise gr.Error(
            f"MIDI 渲染失败：请确认是标准 .mid 文件且包含音符。{type(exc).__name__}: {str(exc)[:150]}"
        )

    state["midi_input"] = str(midi_dry)
    out_wav = workdir / "my_midi_reference.wav"
    render_chain(str(midi_dry), out_wav, state["rec"])
    engine = (f"{stats['sampled']} 个采样音符 + {stats['synthesized']} 个合成音符"
              if stats["samples_available"] else f"Karplus-Strong 合成音源（{stats['synthesized']} 个音符）")
    gr.Info(f"MIDI 已渲染：{stats['notes']} 个音符，{engine}")
    return str(out_wav), state


def on_feedback(action: str, state: dict):
    """试听反馈：在当前方案上微调参数并重新渲染（不重新分轨）。"""
    if not state or not state.get("rec"):
        raise gr.Error("请先完成一次分析")
    rec = state["rec"]
    rec, msg = apply_feedback(rec, action)

    workdir = Path(state["workdir"])
    state["feedback_count"] = state.get("feedback_count", 0) + 1
    out_wav = workdir / f"feedback_{state['feedback_count']}.wav"
    render_report = render_chain(state["guitar_wav"], out_wav, rec)

    # 若已上传干声/MIDI，用新参数同步重渲染对照音频
    dry_audio_update = gr.update()
    if state.get("dry_input"):
        dry_out = workdir / f"my_dry_feedback_{state['feedback_count']}.wav"
        dry_rec = _dry_render_rec(rec, state.get("dry_skip_amp", False))
        render_chain(state["dry_input"], dry_out, dry_rec)
        dry_audio_update = str(dry_out)
    midi_audio_update = gr.update()
    if state.get("midi_input"):
        midi_out = workdir / f"my_midi_feedback_{state['feedback_count']}.wav"
        render_chain(state["midi_input"], midi_out, rec)
        midi_audio_update = str(midi_out)

    (workdir / "recommendation.json").write_text(
        json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    md = report_markdown(rec, render_report)
    chain_html = render_chain_html(rec)
    profile_html = render_tone_profile(rec)
    new_state = dict(state)
    new_state["rec"] = rec
    gr.Info(msg)
    return (
        md, profile_html, chain_html, steps_table(rec),
        str(out_wav), json.dumps(rec, ensure_ascii=False, indent=2),
        dry_audio_update, midi_audio_update, new_state,
    )


def build_ui() -> gr.Blocks:
    with gr.Blocks(title="ToneKit 吉他扒歌音色搭配") as demo:
        gr.Markdown(
            "# ToneKit · 识别原曲音色 → 反推你的效果器参数\n"
            "上传歌曲/视频 → AI 分出吉他轨 → **实测原曲的失真/明暗/压缩/延迟/混响** → "
            "结合你的吉他品牌、拾音器和效果器型号，给出**每个模块该拧到的参数与顺序**；"
            "听完可点反馈按钮持续微调。全程本地运行，音频不上传。"
        )

        with gr.Row():
            with gr.Column(scale=3):
                audio = gr.File(
                    label="歌曲音频 或 视频（wav/mp3/flac/m4a · mp4/mov/mkv/avi/webm，视频自动提取音轨）",
                    file_types=[
                        ".wav", ".mp3", ".flac", ".m4a", ".aac", ".ogg",
                        ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".flv", ".ts",
                    ],
                    type="filepath",
                )
                with gr.Row():
                    separate_chk = gr.Checkbox(value=True, label="先 AI 分离吉他轨（htdemucs_6s）")
                    style_dd = gr.Dropdown(STYLE_CHOICES, value="",
                                           label="拟合方式（默认按原曲音色直接反推）")
                with gr.Row():
                    brand_dd = gr.Dropdown(BRAND_CHOICES, value=None, label="吉他品牌", allow_custom_value=False)
                    model_dd = gr.Dropdown([], value=None, label="型号")
                    pickup_dd = gr.Dropdown(PICKUP_CHOICES, value=PICKUP_CHOICES[0], label="拾音器布局")
                hardware_dd = gr.Dropdown(HARDWARE_CHOICES, value="",
                                          label="我的效果器（按设备块数/互斥/可调参数适配）")
                run_btn = gr.Button("① 开始分析原曲并搭配", variant="primary")

                with gr.Accordion("📖 不会录干声？点这里看通用录音教程（适用于任意效果器/声卡）", open=False):
                    gr.Markdown(
                        "**通用四步法（任何综合效果器都适用）**\n\n"
                        "1. **在你的效果器上做一个「干净预设」**：驱动/失真关闭或置 0、箱头选最干净的清音模型、"
                        "箱体 CAB 尽量旁路或选无 IR、EQ 居中、调制/延迟/混响全部关闭；\n"
                        "2. **把吉他接到电脑**：效果器用 USB 线连接（多数型号自带声卡，在录音软件里选它的 USB 输入）；"
                        "没有 USB 声卡的设备，可接独立声卡/DI 盒，或用效果器的耳机/线路输出进声卡；\n"
                        "3. **用 Audacity / Adobe Audition / 任意 DAW 录音**：输入选对应通道，"
                        "弹最响的和弦，把峰值调到约 **-6dB**（不爆音），录 10–30 秒单音+和弦；\n"
                        "4. **导出 WAV** 后上传到下方；若录音里已含效果器的箱体模拟，勾选下面的"
                        "「已带音箱/箱体模拟」。\n\n"
                        "> 以 **VING FB-100** 为例（仅作参考）：USB 识别为 2 进 2 出声卡，"
                        "`FX REC` 默认录效果链输出，所以必须按第 1 步做干净预设；若设备管理器里 "
                        "「VING FB-100 Audio」报代码 10，需到官网装驱动/固件（详见 README 与 "
                        "docs/MODEL_DEPLOYMENT.md）。其他品牌（Boss/Zoom/NUX/Line 6/Joyo 等）思路完全相同，"
                        "只是菜单名称不同。"
                    )
                with gr.Group():
                    gr.Markdown(
                        "#### 🎸 ② 我的吉他干声（可选，但最准的对照）\n"
                        "上传你用自己吉他录的**未加效果 DI 干声**（音频或视频均可，视频自动提取音轨），"
                        "再点按钮：软件会用上面算出的参数处理它，得到「你的吉他 + 目标效果器」的标准对照。"
                    )
                    dry_audio = gr.File(
                        label="我的干声（wav/mp3/flac/m4a · mp4/mov/mkv 等视频）",
                        file_types=[
                            ".wav", ".mp3", ".flac", ".m4a", ".aac", ".ogg",
                            ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".flv", ".ts",
                        ],
                        type="filepath",
                    )
                    dry_skip_cb = gr.Checkbox(
                        value=False,
                        label="我的录音已带音箱/箱体模拟（录音时效果器开了 CAB/音箱模型就勾选：跳过软件 AMP/CAB，避免二次染色）",
                    )
                    dry_btn = gr.Button("用当前参数渲染我的干声对照")
                    dry_ref_audio = gr.Audio(
                        label="🎸 干声调制后对照（点上方按钮后，音频出现在这里）",
                        interactive=False,
                    )

                    gr.Markdown(
                        "#### 🎹 ③ Guitar Pro 式乐谱对照（MIDI）\n"
                        "从 Guitar Pro「文件 → 导出 → MIDI」得到 `.mid`，或任何吉他 MIDI；"
                        "软件用 Karplus-Strong 合成吉他音源（把你的单音采样按 MIDI 音符号"
                        "放进项目 `samples/` 目录可优先使用你的琴的采样），再套同一套参数出音色。"
                    )
                    midi_file = gr.File(
                        label="MIDI 乐谱（.mid/.midi）",
                        file_types=[".mid", ".midi"],
                        type="filepath",
                    )
                    midi_btn = gr.Button("按 MIDI 生成调制后模拟吉他音色")
                    midi_ref_audio = gr.Audio(
                        label="🎹 MIDI 调制后模拟吉他音色（点上方按钮后出现在这里）",
                        interactive=False,
                    )

            with gr.Column(scale=2):
                result_md = gr.Markdown("等待分析……")
                profile_view = gr.HTML(label="原曲音色画像与拟合依据")
                chain_view = gr.HTML(
                    label="仿真效果器链（点击踏板查看参数）",
                    elem_id="tk-chain-wrap",
                )
                steps_df = gr.Dataframe(
                    headers=["顺序", "效果器", "建议位置", "参数", "推荐理由"],
                    label="效果链顺序与参数（完整数据表）",
                    wrap=True,
                )

                with gr.Group():
                    gr.Markdown("#### 🎧 听完后告诉软件哪里不像（参数即时微调，无需重新分轨）")
                    with gr.Row():
                        fb_brighter = gr.Button("太暗 → 更亮")
                        fb_darker = gr.Button("太亮 → 更暗")
                        fb_gain_up = gr.Button("失真太轻 → 加重")
                        fb_gain_dn = gr.Button("失真太重 → 减轻")
                    with gr.Row():
                        fb_delay_up = gr.Button("延迟太少 → 增多")
                        fb_delay_dn = gr.Button("延迟太多 → 减少")
                        fb_reverb_up = gr.Button("混响太少 → 增大")
                        fb_reverb_dn = gr.Button("混响太多 → 减小")

        with gr.Row():
            guitar_audio = gr.Audio(label="吉他轨（分轨结果，原曲）")
            processed_audio = gr.Audio(label="原曲分轨 + 效果链（二次处理参考）")
        with gr.Row():
            json_file = gr.File(label="下载推荐配置 JSON")
            rec_json = gr.Code(label="完整推荐结果", language="json")

        rec_state = gr.State(None)

        run_btn.click(
            run_pipeline,
            inputs=[audio, brand_dd, model_dd, pickup_dd, style_dd, hardware_dd, separate_chk],
            outputs=[result_md, profile_view, chain_view, steps_df, guitar_audio,
                     processed_audio, json_file, rec_json, rec_state],
        )

        dry_btn.click(
            render_my_dry,
            inputs=[dry_audio, dry_skip_cb, rec_state],
            outputs=[dry_ref_audio, rec_state],
        )
        midi_btn.click(
            render_my_midi,
            inputs=[midi_file, rec_state],
            outputs=[midi_ref_audio, rec_state],
        )

        feedback_bindings = [
            (fb_brighter, "brighter"), (fb_darker, "darker"),
            (fb_gain_up, "more_gain"), (fb_gain_dn, "less_gain"),
            (fb_delay_up, "more_delay"), (fb_delay_dn, "less_delay"),
            (fb_reverb_up, "more_reverb"), (fb_reverb_dn, "less_reverb"),
        ]
        for btn, action in feedback_bindings:
            btn.click(
                lambda st, a=action: on_feedback(a, st),
                inputs=[rec_state],
                outputs=[result_md, profile_view, chain_view, steps_df,
                         processed_audio, rec_json, dry_ref_audio, midi_ref_audio,
                         rec_state],
            )

        def on_brand_change(brand_id):
            choices, default = model_choices(brand_id)
            return gr.Dropdown(choices=choices, value=default)

        brand_dd.change(on_brand_change, inputs=[brand_dd], outputs=[model_dd])

        gr.Markdown(
            "### 小知识\n"
            "标准信号流：调音器 → 哇音 → 压缩 → 推子 → 法兹/过载/失真 → 噪声门 → "
            "EQ → 箱头/箱体 → 调制（合唱/相位）→ 延迟 → 混响。\n"
            "顺序错了，效果会互相打架；每条推荐都附了为什么放这个位置。"
        )

        with gr.Accordion("📮 反馈与支持（Bug 上报 / 品牌型号勘误 / 音色不准）", open=False):
            gr.Markdown(
                "**我们非常需要你的真实听感反馈！** 出现以下情况请联系我们：\n\n"
                "- 分轨串音严重、分析结果明显不对、推荐参数与听到的差距大；\n"
                "- 你的效果器品牌/型号不在列表，或设备块数、互斥逻辑、参数名称有误；\n"
                "- 便携版启动失败、模型下载失败、界面报错（请附黑窗口里的红色报错截图）。\n\n"
                "**反馈渠道：**\n\n"
                "- GitHub Issues（推荐，可附音频/截图）："
                "[github.com/SeiaThEManTo/Guitar-ToneKit/issues]"
                "(https://github.com/SeiaThEManTo/Guitar-ToneKit/issues)\n"
                "- 邮箱：[351137462@qq.com](mailto:351137462@qq.com)（中文）\n"
                "- Email: [ut100528@gmail.com](mailto:ut100528@gmail.com)（English / 日本語）\n\n"
                "> 邮件建议附上：软件版本号、系统版本、效果器型号、原曲/干声音频与"
                "`recommendation.json`（页面可下载）。音频仅用于改进算法，不会公开。\n\n"
                "**ToneKit v0.0.1-beta · 全程本地运行，音频不上传**"
            )

    return demo


if __name__ == "__main__":
    build_ui().launch(server_name="127.0.0.1", server_port=7860, inbrowser=True)
