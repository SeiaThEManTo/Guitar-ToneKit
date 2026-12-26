# -*- coding: utf-8 -*-
"""基于音色特征 + 吉他画像的效果链推荐引擎。

这不是效果器型号识别，而是：
「听到的音色倾向 → 风格模板 → 结合吉他/拾音器特性微调参数」。
所有规则集中在本文件，便于音乐人阅读、修改与社区贡献（YAML 模板在 data/ 下）。
"""

from __future__ import annotations

import copy
from typing import Any

from .chain_order import build_steps, flow_diagram
from .guitar_db import GuitarDB, get_db


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _score_style(style: dict, features: dict, guitar: dict) -> tuple[float, list[str]]:
    """计算风格与当前音色/吉他的匹配分（0~1）及理由。"""
    scores = features["scores"]
    raw = features["raw"]
    needs = style["needs"]
    reasons: list[str] = []

    # 1) 目标失真度 vs 风格增益需求
    gain_align = 1.0 - abs(needs["gain"] - scores["distortion"])
    reasons.append(
        f"目标失真倾向 {scores['distortion']:.0%}，该风格需要增益约 {needs['gain']:.0%}。"
    )

    # 2) 亮度匹配
    bright_align = 1.0 - abs(needs["brightness"] - scores["brightness"])

    # 3) 吉他/拾音器与风格需求的契合
    traits = guitar["traits"]
    output_fit = 1.0 - abs(needs["gain"] - traits["output"])
    bright_fit = 1.0 - abs(needs["brightness"] - traits["brightness"])

    # 高增益 + 高噪敏单线圈的额外扣分（需要噪声门/推子补偿）
    noise_penalty = max(0.0, needs["gain"] - 0.6) * traits["noise"] * 0.35

    score = (
        0.5 * gain_align
        + 0.2 * bright_align
        + 0.15 * output_fit
        + 0.15 * bright_fit
        - noise_penalty
    )
    score = _clamp(score, 0, 1)

    if output_fit < 0.55 and needs["gain"] > 0.6:
        reasons.append(
            f"{guitar['pickup_name']}输出偏{('低' if traits['output'] < 0.5 else '高')}，"
            "高增益段建议用推子或噪声门补偿。"
        )
    return score, reasons


def _tune_params(style: dict, features: dict, guitar: dict) -> dict[str, dict[str, Any]]:
    """把风格模板的基准参数按实测特征与吉他画像微调。"""
    scores = features["scores"]
    raw = features["raw"]
    base = {k: dict(v) for k, v in style.get("params", {}).items()}
    tuned: dict[str, dict[str, Any]] = {}
    needs_gain = style["needs"]["gain"]
    traits = guitar["traits"]

    for effect, p in base.items():
        q = dict(p)
        if effect == "compressor":
            # 实测压缩倾向越高，压缩越狠；动态大的录音则放松
            ratio = _clamp(q.get("ratio", 2.5) + (scores["compression"] - 0.5) * 4, 1.5, 8)
            q["ratio"] = round(ratio, 2)
            q["threshold_db"] = round(_clamp(q.get("threshold_db", -20) - scores["compression"] * 6, -30, -12), 1)
        elif effect in ("overdrive", "distortion", "fuzz"):
            drive = q.get("drive", 0.5)
            # 目标歌曲失真越重，drive 越靠近实测
            q["drive"] = round(_clamp(0.55 * drive + 0.55 * scores["distortion"] + 0.1 * needs_gain, 0.05, 0.98), 3)
            if effect == "distortion" and needs_gain > 0.7:
                q["level"] = q.get("level", 0.8)
        elif effect == "noise_gate":
            # 增益越高、拾音器越容易哼，门限越严格
            thr = -(36 + needs_gain * 12 + scores["noise"] * 8 + traits["noise"] * 4)
            q["threshold_db"] = round(_clamp(thr, -55, -24), 1)
        elif effect == "delay":
            detected = raw.get("delay_ms")
            if detected and raw.get("delay_confidence", 0) > 0.25:
                q["delay_ms"] = round(_clamp(detected, 60, 600), 1)
            q["feedback"] = round(_clamp(q.get("feedback", 0.25) + scores["reverb"] * 0.1, 0.1, 0.6), 2)
        elif effect == "reverb":
            q["wet_level"] = round(
                _clamp(q.get("wet_level", 0.25) * 0.5 + scores["reverb"] * 0.55, 0.05, 0.85), 3
            )
        elif effect == "chorus" or effect == "phaser" or effect == "flanger":
            q["mix"] = round(_clamp(q.get("mix", 0.3) + (1 - scores["brightness"]) * 0.05, 0.1, 0.6), 2)
        elif effect == "eq":
            # 吉他比目标音色暗就补高频，太亮就收高频
            delta = (scores["brightness"] - traits["brightness"]) * 6
            if "high_db" in q:
                q["high_db"] = round(_clamp(q["high_db"] + delta, -8, 8), 1)
        tuned[effect] = q
    return tuned


def _step_reason(effect: str, p: dict, features: dict, guitar: dict, style: dict) -> str:
    """为每个效果生成一句「为什么放在这里/为什么这个参数」。"""
    scores = features["scores"]
    name_map = {
        "compressor": "压缩让强弱音更均匀，实测压缩倾向 {c:.0%}，据此调整了压缩比。",
        "boost": "推子提升增益与独奏音量，帮助推动箱头。",
        "fuzz": "法兹放在过载之前，避免被后续增益糊住。",
        "overdrive": "过载提供保留动态的轻度破音，驱动量按目标失真度 {d:.0%} 微调。",
        "distortion": "核心高增益失真，驱动量与目标的失真倾向 {d:.0%} 对齐。",
        "noise_gate": "高增益链噪声门，门限按增益需求 {g:.0%} 与拾音器抗噪能力设定。",
        "eq": "按吉他与目标音色的明暗差调整了高中低频。",
        "chorus": "调制类效果放在箱头之后，获得干净的立体声宽展。",
        "phaser": "相位扫频放在延迟/混响之前，空间层次更清晰。",
        "flanger": "镶边放在调制组，与延迟混响的先后可按口味微调。",
        "tremolo": "颤音放在箱头后更接近真实音箱效果。",
        "delay": "延迟先于混响；延迟时间参考实测重复周期 {t}ms。",
        "reverb": "混响收尾，混合量参考尾音长度（RT60）{r:.2f}s。",
        "wah": "哇音建议放在失真前；该效果需要外部插件/踏板，本地渲染会跳过。",
    }
    raw = features["raw"]
    if effect == "delay":
        t = raw.get("delay_ms")
        conf = raw.get("delay_confidence", 0)
        if t and conf > 0.25:
            return f"延迟先于混响；检测到约 {t:.0f}ms 的重复周期（可信度 {conf:.0%}），已据此设定。"
        return "延迟先于混响；未检测到高可信度回声，采用风格默认时间，建议用耳朵微调。"
    if effect == "reverb":
        rt = raw.get("reverb_rt60_s")
        if rt:
            return f"混响收尾，混合量参考尾音长度（RT60≈{rt:.2f}s）。"
        return "混响收尾；未检测到明确的混响尾音，混合量采用风格默认值，建议用耳朵微调。"
    tpl = name_map.get(effect, "风格模板中的标准环节。")
    try:
        return tpl.format(
            c=scores["compression"], d=scores["distortion"], g=style["needs"]["gain"],
        )
    except KeyError:
        return tpl


# ======================================================================
# 目标音色反向拟合（默认主模式）
#
# 与「风格模板」的区别：不先判断风格再套预设，而是直接把从原曲吉他轨
# 测得的特征（失真/压缩/明暗/延迟/混响/噪声）映射为效果链与每个参数。
# 风格匹配仅作为参考展示。所有映射都集中在本文件，便于音乐人校准。
# ======================================================================

def _select_amp_for_target(features: dict, db: GuitarDB) -> tuple[dict, str]:
    """按实测失真度选择增益等级，再在同等级里选明亮度最接近原曲的箱头。"""
    d = features["scores"]["distortion"]
    want_class = "clean" if d < 0.25 else ("crunch" if d < 0.6 else "high")
    cands = [a for a in db.amps.values() if a.get("gain_class") == want_class]
    if not cands:
        cands = list(db.amps.values())
    target_bright = features["scores"]["brightness"]
    amp = min(cands, key=lambda a: abs(a.get("brightness", 0.6) - target_bright))
    return amp, want_class


def _recommend_target(features: dict, guitar: dict, db: GuitarDB) -> dict[str, Any]:
    s = features["scores"]
    raw = features["raw"]
    d = s["distortion"]
    c = s["compression"]
    b = s["brightness"]
    rv = s["reverb"]
    noise = s["noise"]
    low = s["low_end"]
    dyn_db = raw.get("dynamic_range_db", 12.0)
    grit = raw.get("grit_ratio", 0.05)
    delay_ms = raw.get("delay_ms")
    delay_conf = raw.get("delay_confidence", 0.0)
    rt60 = raw.get("reverb_rt60_s")
    tempo = raw.get("tempo_bpm", 0.0)
    traits = guitar["traits"]

    entries: list[dict[str, Any]] = []
    fit_rows: list[dict[str, Any]] = []

    # ---- 1) 压缩：动态范围越小、压缩倾向越高，压得越狠 ----
    if c >= 0.30:
        ratio = round(_clamp(1.8 + c * 5.0, 1.8, 7.0), 2)
        thr = round(_clamp(-13 - c * 17, -30, -12), 1)
        attack = round(_clamp(8 + min(1.0, dyn_db / 22.0) * 24, 8, 34), 1)
        release = round(_clamp(50 + c * 170, 50, 220), 1)
        entries.append({
            "effect": "compressor",
            "params": {"threshold_db": thr, "ratio": ratio,
                       "attack_ms": attack, "release_ms": release},
            "reason": (
                f"实测压缩倾向 {c:.0%}（动态范围 {dyn_db:.1f}dB），"
                f"用压缩比 {ratio:.1f}:1、阈值 {thr:.0f}dB 把强弱音拉匀；"
                f"启动 {attack:.0f}ms 保留拨弦起音。"
            ),
        })
        fit_rows.append({
            "feature": "压缩感", "measured": f"{c:.0%}（动态 {dyn_db:.1f}dB）",
            "module": "压缩器", "param": f"ratio={ratio:.1f}, thr={thr:.0f}dB",
            "status": "已拟合",
        })

    # ---- 2) 驱动：按实测失真分位选择清音/过载/失真及驱动量 ----
    if d >= 0.22:
        if d < 0.45:
            drive = round(0.16 + (d - 0.22) / 0.23 * 0.28, 3)
            fx, fx_name = "overdrive", "过载 Overdrive"
        elif d < 0.72:
            drive = round(0.42 + (d - 0.45) / 0.27 * 0.30, 3)
            fx, fx_name = "distortion", "失真 Distortion"
        else:
            drive = round(0.70 + (d - 0.72) / 0.28 * 0.28, 3)
            fx, fx_name = "distortion", "高增益失真 Distortion"
        entries.append({
            "effect": fx,
            "params": {"drive": drive, "level": 0.78 if fx == "distortion" else 0.68},
            "reason": f"实测失真度 {d:.0%}，{fx_name}驱动量设为 {drive:.0%}，逼近原曲破音程度。",
        })
        fit_rows.append({
            "feature": "失真/增益", "measured": f"{d:.0%}",
            "module": fx_name, "param": f"drive={drive:.0%}",
            "status": "已拟合",
        })

    # 高增益 + 低输出单线圈：推子补偿
    if d > 0.62 and traits.get("output", 0.5) < 0.45:
        entries.append({
            "effect": "boost",
            "params": {"gain_db": 6.0},
            "reason": f"{guitar['pickup_name']}输出偏低，用 6dB 推子推动箱头，避免独奏时增益不足。",
        })

    # ---- 3) 噪声门：高增益或检测到哼声时启用 ----
    if d > 0.55 or noise > 0.22:
        gate_thr = round(_clamp(-46 + d * 12 + noise * 8, -52, -28), 1)
        entries.append({
            "effect": "noise_gate",
            "params": {"threshold_db": gate_thr},
            "reason": (
                f"高增益/噪声检测（哼声指标 {noise:.0%}），门限设为 {gate_thr:.0f}dB，"
                "在休止时切断噪声又不吞掉尾音。"
            ),
        })
        fit_rows.append({
            "feature": "噪声/哼声", "measured": f"{noise:.0%}",
            "module": "噪声门", "param": f"threshold={gate_thr:.0f}dB",
            "status": "已拟合",
        })

    # ---- 4) EQ：按目标与吉他本身的明暗差修正 ----
    high_db = round(_clamp((b - traits["brightness"]) * 9.0, -8, 8), 1)
    low_db = round(_clamp((low - 0.45) * 10.0, -7, 8), 1)
    mid_db = round(_clamp(1.0 - grit * 30.0, -3, 3), 1)
    entries.append({
        "effect": "eq",
        "params": {"low_hz": 120, "low_db": low_db,
                   "mid_hz": 800, "mid_db": mid_db,
                   "high_hz": 3800, "high_db": high_db},
        "reason": (
            f"原曲明亮度 {b:.0%}（质心 {raw.get('centroid_hz', 0):.0f}Hz），"
            f"吉他拾音器天然明亮度 {traits['brightness']:.0%}；"
            f"低频 {low_db:+.1f}dB、中频 {mid_db:+.1f}dB、高频 {high_db:+.1f}dB 做补偿。"
        ),
    })
    fit_rows.append({
        "feature": "明暗/均衡", "measured": f"质心 {raw.get('centroid_hz', 0):.0f}Hz（{b:.0%}）",
        "module": "均衡 EQ", "param": f"低{low_db:+.1f}/中{mid_db:+.1f}/高{high_db:+.1f}dB",
        "status": "已拟合",
    })

    # ---- 5) 箱头：按增益等级 + 亮度匹配 ----
    amp, want_class = _select_amp_for_target(features, db)

    # ---- 6) 延迟：仅在自相关可信时采用实测时间 ----
    if delay_ms and delay_conf > 0.25:
        dl = round(_clamp(delay_ms, 60, 500), 1)
        feedback = round(_clamp(0.2 + rv * 0.2 + delay_conf * 0.1, 0.1, 0.55), 2)
        mix = round(_clamp(0.1 + delay_conf * 0.18 + rv * 0.1, 0.08, 0.4), 2)
        tempo_hint = ""
        if tempo and tempo > 40:
            eighth = 60000.0 / tempo / 2
            tempo_hint = f"速度约 {tempo:.0f} BPM，八分音符约 {eighth:.0f}ms，可据此在设备上切换拍点同步。"
        entries.append({
            "effect": "delay",
            "params": {"delay_ms": dl, "feedback": feedback, "mix": mix},
            "reason": (
                f"检测到约 {dl:.0f}ms 的重复周期（可信度 {delay_conf:.0%}），"
                f"反馈 {feedback:.0%}、混合 {mix:.0%}。{tempo_hint}"
            ),
        })
        fit_rows.append({
            "feature": "延迟回声", "measured": f"{dl:.0f}ms（可信度 {delay_conf:.0%}）",
            "module": "延迟 Delay", "param": f"{dl:.0f}ms, fb={feedback:.0%}",
            "status": "已拟合",
        })

    # ---- 7) 混响：RT60 驱动空间大小与湿声 ----
    if (rt60 and rv >= 0.10) or rv >= 0.30:
        if rt60:
            room = round(_clamp((rt60 - 0.2) / 2.6, 0.1, 0.9), 2)
        else:
            room = 0.35
        wet = round(_clamp(0.1 + rv * 0.55, 0.08, 0.65), 2)
        entries.append({
            "effect": "reverb",
            "params": {"room_size": room, "wet_level": wet},
            "reason": (
                f"混响倾向 {rv:.0%}"
                + (f"，尾音 RT60≈{rt60:.2f}s" if rt60 else "（未测到明确尾音，按倾向估计）")
                + f"；空间 {room:.0%}、湿声 {wet:.0%}。"
            ),
        })
        fit_rows.append({
            "feature": "混响空间", "measured": (f"RT60≈{rt60:.2f}s" if rt60 else f"{rv:.0%} 倾向"),
            "module": "混响 Reverb", "param": f"room={room:.0%}, wet={wet:.0%}",
            "status": "已拟合",
        })

    # 调制类（合唱/相位/哇音）无法从混音可靠识别：不猜，明确告知需人工确认
    fit_rows.append({
        "feature": "调制/哇音", "measured": "混音分轨无法可靠识别",
        "module": "MOD 模块（需手动）", "param": "对照原曲听感开启",
        "status": "需人工确认",
    })

    steps = build_steps(entries, amp_id=amp["id"], amp_name=amp["name"])

    # ---- 拟合覆盖度：激活特征中被对应模块覆盖的比例（依据完整度，非音质相似度）----
    active = 0.0
    covered = 0.0
    have = {e["effect"] for e in entries}
    weighted = [
        ("drive", d >= 0.22, 0.24),
        ("compressor", c >= 0.30, 0.16),
        ("noise_gate", d > 0.55 or noise > 0.22, 0.08),
        ("eq", abs(b - traits["brightness"]) > 0.05, 0.14),
        ("delay", bool(delay_ms and delay_conf > 0.25), 0.18),
        ("reverb", (bool(rt60) and rv >= 0.10) or rv >= 0.30, 0.14),
    ]
    for fx, active_flag, w in weighted:
        if active_flag:
            active += w
            if fx in have:
                covered += w
    coverage = round(covered / active, 2) if active > 0 else 0.0

    # ---- 参考风格（仅作参考）----
    scored = []
    for style in db.styles:
        score, why = _score_style(style, features, guitar)
        scored.append((score, style, why))
    scored.sort(key=lambda x: x[0], reverse=True)
    ref_score, ref_style, _ = scored[0]

    warnings: list[str] = [
        "合唱/相位/镶边/哇音等调制效果无法从混音分轨中可靠自动识别，本方案未替你猜测；"
        "请对照原曲听感，在设备的 MOD 模块手动开启（建议先从短延迟/轻合唱试起）。",
        "AI 分出的吉他轨仍带有原曲的箱头与空间效果尾音；本方案是按该音色目标反推你设备上的参数，"
        "建议用你自己的吉他干声在效果器上验证，再用页面的反馈按钮微调。",
    ]
    if traits["noise"] > 0.55 and d > 0.6:
        warnings.append(
            f"{guitar['pickup_name']}哼声敏感度较高，高增益链请保留噪声门，"
            "并尽量使用屏蔽线或切到降噪档位。"
        )
    if guitar.get("default_amp_id") and guitar["default_amp_id"] != amp["id"]:
        default_amp = db.amps.get(guitar["default_amp_id"])
        warnings.append(
            f"{guitar['brand_name']} {guitar['model_name']} 的经典搭配是 "
            f"{default_amp['name'] if default_amp else guitar['default_amp_id']}；"
            f"本次按原曲增益/亮度选择了 {amp['name']}，可在设备 AMP 菜单对比 A/B。"
        )
    if delay_ms and delay_conf <= 0.25:
        warnings.append("检测到的重复周期可信度不高（可能是歌曲节拍而非延迟），未采用，请用耳朵核对延迟时间。")

    confidence = _clamp(
        0.5 + (0.15 if delay_ms and delay_conf > 0.25 else 0)
        + (0.15 if rt60 else 0) + (0.1 if d >= 0.22 else 0) + coverage * 0.1,
        0.3, 0.95,
    )

    gain_label = ["清音", "轻度过载", "高增益失真"][min(2, round(d * 2))]
    summary = (
        f"已直接测量原曲吉他音色：{gain_label}（失真 {d:.0%}）、明亮度 {b:.0%}、"
        f"压缩倾向 {c:.0%}"
        + (f"、延迟约 {delay_ms:.0f}ms" if delay_ms and delay_conf > 0.25 else "")
        + (f"、混响尾音 {rt60:.1f}s" if rt60 else "")
        + f"；据此反推 {len(steps)} 个设备模块。参考风格：{ref_style['name']}（{ref_score:.0%}）。"
    )

    return {
        "version": 2,
        "fit_mode": "target",
        "style": {
            "id": "target",
            "name": "原曲音色拟合",
            "tagline": "直接测量原曲特征反向计算参数（主模式）",
            "needs": {"gain": d, "brightness": b},
            "match_score": round(coverage, 2),
            "fit_note": "参数由实测特征直接映射，风格仅作参考。",
            "auto_matched": True,
        },
        "reference_style": {"id": ref_style["id"], "name": ref_style["name"],
                            "match_score": round(ref_score, 3)},
        "guitar": guitar,
        "amp": amp,
        "steps": steps,
        "flow_diagram": flow_diagram(steps),
        "warnings": warnings,
        "unsupported_hint": ["wah", "pitch"],
        "alternatives": [
            {"id": s["id"], "name": s["name"], "score": round(sc, 3)}
            for sc, s, _ in scored[:4]
        ],
        "confidence": round(confidence, 2),
        "summary": summary,
        "feature_evidence": features["evidence"],
        "features": features,
        "tone_profile": features["scores"],
        "fit_report": fit_rows,
        "fit_coverage": coverage,
        "feedback_log": [],
    }


# 试听反馈微调：在设备适配后的最终 steps 上直接改参数
FEEDBACK_ACTIONS: dict[str, tuple[tuple[str, ...], str, float, str]] = {
    "brighter": (("eq",), "high_db", 2.0, "高频 +2dB，音色更亮"),
    "darker":   (("eq",), "high_db", -2.0, "高频 -2dB，音色更暗"),
    "more_gain": (("overdrive", "distortion", "fuzz"), "drive", 0.08, "驱动量 +8%，失真更重"),
    "less_gain": (("overdrive", "distortion", "fuzz"), "drive", -0.08, "驱动量 -8%，失真更轻"),
    "more_delay": (("delay",), "mix", 0.08, "延迟湿声 +8%，回声更明显"),
    "less_delay": (("delay",), "mix", -0.08, "延迟湿声 -8%，回声更弱"),
    "more_reverb": (("reverb",), "wet_level", 0.08, "混响湿声 +8%，空间更大"),
    "less_reverb": (("reverb",), "wet_level", -0.08, "混响湿声 -8%，空间更小"),
}


def apply_feedback(recommendation: dict, action: str) -> tuple[dict, str]:
    """根据试听反馈微调最终方案，返回 (新推荐, 说明文字)。"""
    rec = copy.deepcopy(recommendation)
    if action not in FEEDBACK_ACTIONS:
        return rec, "未知反馈类型。"

    effects, key, delta, label = FEEDBACK_ACTIONS[action]
    target_step = None
    for step in rec.get("steps", []):
        if step.get("effect") in effects and key in step.get("params", {}):
            target_step = step
            break

    if target_step is None:
        fx_name = {
            "eq": "EQ", "delay": "延迟", "reverb": "混响",
        }.get(effects[0], "驱动模块")
        msg = (
            f"当前设备方案中没有可调节的{fx_name}参数（可能已被设备块数/互斥限制裁剪）。"
            f"请在效果器编辑器中手动调整{fx_name}，或减少一个装饰效果腾出模块。"
        )
        rec.setdefault("feedback_log", []).append(msg)
        return rec, msg

    old = float(target_step["params"][key])
    if key == "high_db":
        new = round(_clamp(old + delta, -12, 12), 1)
    else:
        upper = 0.98 if key == "drive" else 0.9
        new = round(_clamp(old + delta, 0.02, upper), 2)
    target_step["params"][key] = new
    msg = f"{label}：{old:g} → {new:g}" + (
        "dB" if key.endswith("_db") else ""
    )
    rec.setdefault("feedback_log", []).append(msg)
    return rec, msg


def recommend(
    features: dict,
    guitar: dict,
    style_id: str | None = None,
    db: GuitarDB | None = None,
) -> dict[str, Any]:
    """生成完整推荐结果。

    参数：
        features: features.extract_features 的输出
        guitar:   guitar_db.resolve_guitar 的输出
        style_id: 指定风格；为 None 时进入「原曲音色反向拟合」主模式
    """
    db = db or get_db()

    # 未指定风格：直接按原曲实测特征拟合参数（用户的核心诉求）
    if not style_id:
        return _recommend_target(features, guitar, db)

    # ---- 风格匹配 ----
    scored = []
    for style in db.styles:
        score, why = _score_style(style, features, guitar)
        scored.append((score, style, why))
    scored.sort(key=lambda x: x[0], reverse=True)

    if style_id:
        chosen = db.get_style(style_id)
        chosen_score, chosen_why = _score_style(chosen, features, guitar)
        # 显式选择时仍展示自动匹配排名
        auto_top = scored[0][1]
    else:
        chosen_score, chosen, chosen_why = scored[0]
        auto_top = chosen

    # ---- 参数微调 ----
    tuned = _tune_params(chosen, features, guitar)

    # ---- 组装效果链步骤（含箱头自动插入与标准排序）----
    entries = []
    for effect in chosen["chain"]:
        entries.append({
            "effect": effect,
            "params": tuned.get(effect, {}),
            "reason": _step_reason(effect, tuned.get(effect, {}), features, guitar, chosen),
        })

    amp_id = chosen.get("amp") or guitar.get("default_amp_id")
    amp = db.amps.get(amp_id) if amp_id else None
    steps = build_steps(entries, amp_id=amp_id, amp_name=(amp or {}).get("name"))

    # ---- 警告与提示 ----
    warnings: list[str] = []
    if guitar["traits"]["noise"] > 0.55 and chosen["needs"]["gain"] > 0.6:
        warnings.append(
            f"当前 {guitar['pickup_name']} 哼声敏感度较高，而风格增益需求高；"
            "请务必保留噪声门，并尽量使用屏蔽线/单线圈降噪档位。"
        )
    if guitar.get("default_amp_id") and amp_id and guitar["default_amp_id"] != amp_id:
        default_amp = db.amps.get(guitar["default_amp_id"])
        warnings.append(
            f"该型号的经典搭配是 {default_amp['name'] if default_amp else guitar['default_amp_id']}，"
            f"本推荐按风格选择了 {amp['name'] if amp else amp_id}；可在界面中切换箱头 A/B。"
        )
    if features["raw"].get("delay_ms") and features["raw"].get("delay_confidence", 0) <= 0.25:
        warnings.append("延迟检测可信度不高，已使用风格默认值，建议用耳朵微调延迟时间。")

    unsupported = [e for e in chosen["chain"] if e in ("wah", "pitch")]

    alternatives = [
        {"id": s["id"], "name": s["name"], "score": round(sc, 3)}
        for sc, s, _ in scored[:4]
        if s["id"] != chosen["id"]
    ]

    confidence = _clamp(
        0.55
        + (0.2 if features["raw"].get("delay_ms") else 0)
        + (0.15 if features["raw"].get("reverb_rt60_s") else 0)
        + (0.1 if chosen_score > 0.7 else 0),
        0.3, 0.95,
    )

    summary = (
        f"检测到目标吉他轨以「{['干净', '轻度过载', '高增益失真'][min(2, round(features['scores']['distortion'] * 2))]}」"
        f"为主，自动匹配「{chosen['name']}」（匹配度 {chosen_score:.0%}）。"
        f"基于 {guitar['brand_name']} {guitar['model_name']}（{guitar['pickup_name']}）"
        f"选择箱头 {amp['name'] if amp else '默认'}，共 {len(steps)} 个环节。"
    )

    return {
        "version": 1,
        "style": {
            "id": chosen["id"],
            "name": chosen["name"],
            "tagline": chosen.get("tagline", ""),
            "needs": chosen["needs"],
            "match_score": round(chosen_score, 3),
            "fit_note": chosen.get("fit_note", ""),
            "auto_matched": auto_top["id"] == chosen["id"],
        },
        "guitar": guitar,
        "amp": amp,
        "steps": steps,
        "flow_diagram": flow_diagram(steps),
        "warnings": warnings,
        "unsupported_hint": unsupported,
        "alternatives": alternatives,
        "confidence": round(confidence, 2),
        "summary": summary,
        "feature_evidence": features["evidence"],
        "features": features,
    }
