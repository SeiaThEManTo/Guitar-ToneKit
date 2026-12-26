# -*- coding: utf-8 -*-
"""类硬件仿真效果链 HTML（Gradio gr.HTML 专用，纯 CSS 无 JS）。

视觉对标综合效果器 App（如 VING FB-100）的信号流界面：
暗色机架 + 彩色描边踏板（内联 SVG 图标 + 缩写）+ 连线 + 虚线分组，
点击踏板通过隐藏 radio + CSS 兄弟选择器切换下方参数面板。
Gradio 的 HTML 组件通过 innerHTML 注入，<script> 不会执行，
因此交互全部用 <input type="radio"> 与 :checked 实现。
"""

from __future__ import annotations

import html
import math
from typing import Any

# ---- 视觉元数据：缩写、主题色、图标 key ----
META: dict[str, dict[str, str]] = {
    "tuner":       {"abbr": "TUN",  "color": "#7fd4ff", "icon": "tuner"},
    "wah":         {"abbr": "WAH",  "color": "#c792ea", "icon": "wah"},
    "pitch":       {"abbr": "PIT",  "color": "#c792ea", "icon": "pitch"},
    "compressor":  {"abbr": "COMP", "color": "#8fd8ff", "icon": "comp"},
    "boost":       {"abbr": "BOOST","color": "#ffb84d", "icon": "boost"},
    "fuzz":        {"abbr": "FUZZ", "color": "#ff7a4d", "icon": "fuzz"},
    "overdrive":   {"abbr": "ODRV", "color": "#ff6a3d", "icon": "od"},
    "distortion":  {"abbr": "DIST", "color": "#ff5252", "icon": "dist"},
    "noise_gate":  {"abbr": "GATE", "color": "#9aa7b8", "icon": "gate"},
    "eq":          {"abbr": "EQ",   "color": "#7dffa8", "icon": "eq"},
    "amp_sim":     {"abbr": "AMP",  "color": "#ffc24d", "icon": "amp"},
    "cabinet":     {"abbr": "CAB",  "color": "#e8ece9", "icon": "cab"},
    "chorus":      {"abbr": "CHOR", "color": "#b0b8c4", "icon": "mod"},
    "phaser":      {"abbr": "PHAS", "color": "#b0b8c4", "icon": "mod"},
    "flanger":     {"abbr": "FLNG", "color": "#b0b8c4", "icon": "mod"},
    "tremolo":     {"abbr": "TRMO", "color": "#b0b8c4", "icon": "trem"},
    "delay":       {"abbr": "DLY",  "color": "#9fb0c3", "icon": "delay"},
    "reverb":      {"abbr": "RVB",  "color": "#6fe3e0", "icon": "reverb"},
    "limiter":     {"abbr": "LIM",  "color": "#ffd166", "icon": "limiter"},
}

# 虚线分组（连续效果归入同一组，模拟参考图的 DRV/AMP 虚线框）
DRIVE_GROUP = {"boost", "fuzz", "overdrive", "distortion", "noise_gate"}
AMP_GROUP = {"amp_sim", "cabinet"}
EQ_GROUP = {"eq"}

GROUP_LABEL = {"drive": "DRIVE", "amp": "AMP / CAB", "eq": "EQ"}

# ---- 参数中文标签与归一化范围（用于数值条）----
PARAM_LABELS = {
    "threshold_db": ("阈值", "dB"),
    "ratio": ("压缩比", ""),
    "attack_ms": ("启动", "ms"),
    "release_ms": ("释放", "ms"),
    "makeup_db": ("补偿增益", "dB"),
    "drive": ("驱动量", ""),
    "tone": ("音色", ""),
    "level": ("音量", ""),
    "gain_db": ("增益", "dB"),
    "delay_ms": ("延迟时间", "ms"),
    "feedback": ("反馈", ""),
    "mix": ("混合", ""),
    "room_size": ("空间大小", ""),
    "wet_level": ("湿声", ""),
    "rate_hz": ("速率", "Hz"),
    "depth": ("深度", ""),
    "low_hz": ("低频", "Hz"),
    "low_db": ("低频", "dB"),
    "mid_hz": ("中频", "Hz"),
    "mid_db": ("中频", "dB"),
    "high_hz": ("高频", "Hz"),
    "high_db": ("高频", "dB"),
    "centre_delay_ms": ("中心延迟", "ms"),
}

PARAM_RANGES = {
    "threshold_db": (-60.0, -10.0),
    "ratio": (1.0, 10.0),
    "attack_ms": (0.0, 50.0),
    "release_ms": (0.0, 300.0),
    "makeup_db": (0.0, 12.0),
    "drive": (0.0, 1.0),
    "tone": (0.0, 1.0),
    "level": (0.0, 1.0),
    "gain_db": (-20.0, 20.0),
    "delay_ms": (0.0, 600.0),
    "feedback": (0.0, 0.8),
    "mix": (0.0, 1.0),
    "room_size": (0.0, 1.0),
    "wet_level": (0.0, 1.0),
    "rate_hz": (0.0, 5.0),
    "depth": (0.0, 1.0),
    "low_db": (-12.0, 12.0),
    "mid_db": (-12.0, 12.0),
    "high_db": (-12.0, 12.0),
    "low_hz": (60.0, 400.0),
    "mid_hz": (300.0, 3000.0),
    "high_hz": (2000.0, 8000.0),
}

# ---- 内联 SVG 图标（24x24，圆角粗线，风格接近参考图）----
_ICONS = {
    "comp": '<path d="M3 12h4l2-6 4 12 2-6h6"/>',
    "boost": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "fuzz": '<path d="M2 12c2 0 2-7 4-7s2 14 4 14 2-14 4-14 2 7 4 7h4"/>',
    "od": '<path d="M2 12c2.5 0 2.5-5 5-5s2.5 10 5 10 2.5-10 5-10 2.5 5 5 5"/>',
    "dist": '<path d="M2 12h3l2-8 3 16 3-16 3 16 2-8h6"/>',
    "gate": '<path d="M4 12h6M14 12h6M9 8l6 8"/>',
    "eq": '<path d="M5 4v16M5 9h4M5 15h4M12 4v16M12 13h4M19 4v16M19 8h2"/>',
    "amp": '<rect x="4" y="3" width="16" height="18" rx="2"/><circle cx="12" cy="14" r="4"/><path d="M8 7h8"/>',
    "cab": '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 7h8M8 11h8M8 15h8M8 19h5"/>',
    "mod": '<path d="M12 4l7 8-7 8-7-8z"/>',
    "trem": '<path d="M3 8c3 0 3 8 6 8s3-8 6-8 3 8 6 8"/>',
    "delay": '<path d="M3 12h6M11 12h2M15 12h2M19 12h2"/><circle cx="7" cy="12" r="2.5"/><circle cx="17" cy="12" r="2.5"/>',
    "reverb": '<path d="M5 12a7 7 0 0 1 14 0M8 12a4 4 0 0 1 8 0"/><path d="M12 12v6"/>',
    "tuner": '<path d="M12 3v9M8 14a4 4 0 1 0 8 0M10 3h4"/>',
    "wah": '<path d="M3 16c3-8 6 8 9 0s6 8 9 0"/>',
    "pitch": '<path d="M7 7l5-4 5 4M12 3v18M7 17l5 4 5-4"/>',
    "limiter": '<path d="M4 18V6M9 18V10M14 18V8M19 18V4"/>',
}


def _esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def _fmt_value(key: str, value: Any) -> str:
    if isinstance(value, float):
        if key in ("drive", "tone", "level", "mix", "feedback", "room_size", "wet_level", "depth"):
            return f"{value * 100:.0f}%"
        if key.endswith("_ms"):
            return f"{value:.0f}"
        if key.endswith("_hz"):
            return f"{value:.0f}"
        if key.endswith("_db"):
            return f"{value:+.1f}"
        return f"{value:.2f}"
    return str(value)


def _fill_percent(key: str, value: Any) -> float | None:
    if key not in PARAM_RANGES or not isinstance(value, (int, float)):
        return None
    lo, hi = PARAM_RANGES[key]
    v = float(value)
    if key.endswith("_hz") and key in ("low_hz", "mid_hz", "high_hz"):
        # 频率用对数映射
        ratio = (math.log10(max(v, 1)) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))
    else:
        ratio = (v - lo) / (hi - lo)
    return max(4.0, min(100.0, ratio * 100.0))


def _group_of(effect: str) -> str | None:
    if effect in DRIVE_GROUP:
        return "drive"
    if effect in AMP_GROUP:
        return "amp"
    if effect in EQ_GROUP:
        return "eq"
    return None


def _svg_icon(icon_key: str, color: str) -> str:
    path = _ICONS.get(icon_key, _ICONS["mod"])
    return (
        f'<svg viewBox="0 0 24 24" fill="none" stroke="{color}" '
        f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">{path}</svg>'
    )


def _pedal_html(step: dict, idx: int) -> str:
    effect = step["effect"]
    meta = META.get(effect, {"abbr": effect[:4].upper(), "color": "#9aa7b8", "icon": "mod"})
    color = meta["color"]
    name = step.get("name", effect)
    enabled = effect != "amp_sim"
    return f'''
    <label class="tk-pedal" for="tkp{idx}" style="--c:{color}">
      <span class="tk-jack tk-jack-l"></span>
      <span class="tk-jack tk-jack-r"></span>
      <span class="tk-icon">{_svg_icon(meta['icon'], color)}</span>
      <span class="tk-abbr">{_esc(meta['abbr'])}</span>
      <span class="tk-full">{_esc(name)}</span>
      <span class="tk-led{' on' if enabled else ''}"></span>
    </label>'''


def _panel_html(step: dict, idx: int) -> str:
    effect = step["effect"]
    meta = META.get(effect, {"abbr": effect[:4].upper(), "color": "#9aa7b8"})
    color = meta["color"]
    name = step.get("name", effect)
    params = step.get("params", {}) or {}

    rows = []
    for key, value in params.items():
        label, unit = PARAM_LABELS.get(key, (key, ""))
        fill = _fill_percent(key, value)
        fill_bar = (
            f'<span class="tk-bar"><i style="width:{fill:.0f}%;background:{color}"></i></span>'
            if fill is not None else ""
        )
        val_text = _fmt_value(key, value) + (f" {unit}" if unit and not str(value).endswith(unit) else "")
        rows.append(f'''
          <div class="tk-prow">
            <span class="tk-plabel">{_esc(label)}</span>
            <span class="tk-pvalue">{_esc(val_text)}{fill_bar}</span>
          </div>''')
    if not rows:
        rows.append('<div class="tk-prow"><span class="tk-plabel">模块参数</span>'
                    '<span class="tk-pvalue">由所选模型/预设决定</span></div>')

    reason = step.get("reason", "")
    position = step.get("position", "")
    amp_name = step.get("amp_name")
    amp_line = f'<div class="tk-amp">箱头模型：{_esc(amp_name)}</div>' if amp_name else ""

    return f'''
    <div class="tk-panel" id="tkpanel{idx}">
      <div class="tk-phead">
        <span class="tk-pname" style="color:{color}">{_esc(name)}</span>
        <span class="tk-switch" aria-hidden="true"><i></i></span>
        <span class="tk-preset">{_esc(meta['abbr'])} MODULE</span>
      </div>
      {amp_line}
      <div class="tk-props">{''.join(rows)}</div>
      {f'<div class="tk-reason">{_esc(reason)}</div>' if reason else ''}
      {f'<div class="tk-pos">建议位置：{_esc(position)}</div>' if position else ''}
    </div>'''


def render_chain_html(recommendation: dict[str, Any]) -> str:
    """生成仿真链完整 HTML（含 scoped 样式）。"""
    steps = recommendation.get("steps", [])
    if not steps:
        return ""

    # 按组切段，组内踏板连续；组间插入连线
    segments: list[list[dict]] = []
    current_group: str | None = None
    current: list[dict] = []
    for step in steps:
        g = _group_of(step["effect"])
        if g != current_group:
            if current:
                segments.append(current)
            current_group = g
            current = []
        current.append(step)
    if current:
        segments.append(current)

    radios = []
    pedals_flat = []
    panels = []
    rack_parts = []
    idx = 0
    for seg_index, seg in enumerate(segments):
        group = _group_of(seg[0]["effect"])
        seg_pedals = []
        for step in seg:
            radios.append(
                f'<input class="tk-radio" type="radio" name="tkpedal" id="tkp{idx}" '
                f'{"checked" if idx == 0 else ""}>'
            )
            seg_pedals.append(_pedal_html(step, idx))
            panels.append(_panel_html(step, idx))
            idx += 1
        if group:
            color = next((META[s["effect"]]["color"] for s in seg if s["effect"] in META), "#888")
            label = GROUP_LABEL[group]
            rack_parts.append(
                f'<fieldset class="tk-group" style="--gc:{color}">'
                f'<legend>{label}</legend>'
                f'<div class="tk-gpedals">{"".join(seg_pedals)}</div>'
                f'</fieldset>'
            )
        else:
            rack_parts.append(f'<div class="tk-gpedals tk-nogroup">{"".join(seg_pedals)}</div>')
        if seg_index < len(segments) - 1:
            rack_parts.append('<span class="tk-wire tk-wire-group"></span>')

    # 硬件适配摘要
    plan = recommendation.get("hardware_plan")
    hw_bar = ""
    if plan:
        removed = plan.get("removed", [])
        removed_html = "".join(
            f"<li>{_esc(r['name'])}：{_esc(r['reason'])}</li>" for r in removed
        )
        hw_bar = f'''
        <div class="tk-hw">
          <span class="tk-hw-title">设备适配 · {_esc(plan.get('profile_name', ''))}
            （{plan.get('blocks_used', 0)}/{plan.get('max_blocks', 0)} 块）</span>
          <span class="tk-hw-summary">{_esc(plan.get('summary', ''))}</span>
          {f'<ul class="tk-hw-removed">{removed_html}</ul>' if removed_html else ''}
        </div>'''

    style = """
<style>
.tk{font-family:'Segoe UI','Microsoft YaHei',sans-serif;background:linear-gradient(180deg,#151817,#0c0e0d);
border:1px solid #262c29;border-radius:18px;padding:18px 16px 14px;color:#e8ece9;
box-shadow:0 10px 30px rgba(0,0,0,.45);margin:6px 0;user-select:none}
.tk-radio{position:absolute;opacity:0;pointer-events:none}
.tk-rack{display:flex;flex-wrap:wrap;align-items:center;gap:10px;justify-content:flex-start}
.tk-gpedals{display:flex;flex-wrap:wrap;align-items:center;gap:12px}
.tk-nogroup{gap:12px}
.tk-group{border:1.5px dashed var(--gc);border-radius:16px;padding:14px 12px 12px;margin:0;
position:relative;min-width:0}
.tk-group legend{font-size:10px;letter-spacing:2px;color:var(--gc);padding:0 8px;font-weight:700}
.tk-pedal{position:relative;width:92px;height:112px;border-radius:14px;cursor:pointer;
background:linear-gradient(180deg,#1d2320,#111513);border:2px solid var(--c);
display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;
box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 4px 10px rgba(0,0,0,.5);
transition:transform .12s ease, box-shadow .12s ease;overflow:hidden}
.tk-pedal:hover{transform:translateY(-3px)}
.tk-icon{width:34px;height:34px;display:flex;align-items:center;justify-content:center}
.tk-icon svg{width:34px;height:34px}
.tk-abbr{font-size:19px;font-weight:800;letter-spacing:1px;color:var(--c);line-height:1}
.tk-full{font-size:9px;color:#8b958f;max-width:84px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tk-led{position:absolute;top:7px;right:8px;width:7px;height:7px;border-radius:50%;background:#3a423e}
.tk-led.on{background:var(--c);box-shadow:0 0 8px var(--c)}
.tk-jack{position:absolute;top:50%;width:7px;height:14px;background:#0a0c0b;border:1px solid #39413d;
border-radius:3px;transform:translateY(-50%)}
.tk-jack-l{left:-6px}.tk-jack-r{right:-6px}
.tk-wire{display:inline-block;width:26px;height:2px;background:#5b6660;position:relative;flex:0 0 auto}
.tk-wire::after{content:'';position:absolute;right:-1px;top:-3px;border-left:7px solid #5b6660;
border-top:4px solid transparent;border-bottom:4px solid transparent}
.tk-wire-group{width:18px}
#tkp0:checked ~ .tk-rack label[for=tkp0],#tkp1:checked ~ .tk-rack label[for=tkp1],
#tkp2:checked ~ .tk-rack label[for=tkp2],#tkp3:checked ~ .tk-rack label[for=tkp3],
#tkp4:checked ~ .tk-rack label[for=tkp4],#tkp5:checked ~ .tk-rack label[for=tkp5],
#tkp6:checked ~ .tk-rack label[for=tkp6],#tkp7:checked ~ .tk-rack label[for=tkp7],
#tkp8:checked ~ .tk-rack label[for=tkp8],#tkp9:checked ~ .tk-rack label[for=tkp9],
#tkp10:checked ~ .tk-rack label[for=tkp10],#tkp11:checked ~ .tk-rack label[for=tkp11],
#tkp12:checked ~ .tk-rack label[for=tkp12],#tkp13:checked ~ .tk-rack label[for=tkp13],
#tkp14:checked ~ .tk-rack label[for=tkp14],#tkp15:checked ~ .tk-rack label[for=tkp15]{
box-shadow:0 0 0 2px rgba(255,255,255,.15),0 0 22px color-mix(in srgb,var(--c) 55%,transparent),
inset 0 0 18px color-mix(in srgb,var(--c) 18%,transparent);transform:translateY(-3px)}
.tk-panels{margin-top:16px}
.tk-panel{display:none;border:1px solid #2a312d;border-radius:14px;background:#141816;
padding:14px 16px}
#tkp0:checked ~ .tk-panels #tkpanel0,#tkp1:checked ~ .tk-panels #tkpanel1,
#tkp2:checked ~ .tk-panels #tkpanel2,#tkp3:checked ~ .tk-panels #tkpanel3,
#tkp4:checked ~ .tk-panels #tkpanel4,#tkp5:checked ~ .tk-panels #tkpanel5,
#tkp6:checked ~ .tk-panels #tkpanel6,#tkp7:checked ~ .tk-panels #tkpanel7,
#tkp8:checked ~ .tk-panels #tkpanel8,#tkp9:checked ~ .tk-panels #tkpanel9,
#tkp10:checked ~ .tk-panels #tkpanel10,#tkp11:checked ~ .tk-panels #tkpanel11,
#tkp12:checked ~ .tk-panels #tkpanel12,#tkp13:checked ~ .tk-panels #tkpanel13,
#tkp14:checked ~ .tk-panels #tkpanel14,#tkp15:checked ~ .tk-panels #tkpanel15{display:block;
animation:tkfade .18s ease}
@keyframes tkfade{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.tk-phead{display:flex;align-items:center;gap:14px;margin-bottom:10px}
.tk-pname{font-size:20px;font-weight:800;letter-spacing:1px}
.tk-preset{margin-left:auto;font-size:12px;letter-spacing:2px;color:#7c8781}
.tk-switch{width:52px;height:28px;border-radius:14px;background:#2a332e;position:relative;display:inline-block}
.tk-switch i{position:absolute;top:3px;left:3px;width:22px;height:22px;border-radius:50%;background:#e9f3ec;
transition:left .15s ease}
.tk-switch{background:#3fd98a}
.tk-switch i{left:27px}
.tk-amp{font-size:12px;color:#c9d4ce;margin-bottom:8px}
.tk-props{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.tk-prow{display:grid;grid-template-columns:110px 1fr;border-radius:8px;overflow:hidden;
border:1px solid #262d29}
.tk-plabel{background:#1e4632;color:#8ff0b4;font-size:14px;font-weight:700;
display:flex;align-items:center;padding:9px 12px}
.tk-pvalue{background:#202623;color:#dfe7e2;font-size:14px;padding:9px 12px;display:flex;
align-items:center;gap:10px;font-variant-numeric:tabular-nums}
.tk-bar{flex:1;height:6px;border-radius:3px;background:#333b36;overflow:hidden;min-width:40px}
.tk-bar i{display:block;height:100%;border-radius:3px}
.tk-reason{margin-top:10px;font-size:12px;line-height:1.7;color:#aeb9b3}
.tk-pos{margin-top:4px;font-size:11px;color:#77827c}
.tk-hw{margin-top:14px;border-top:1px solid #262c29;padding-top:10px;font-size:12px;color:#aab5ae}
.tk-hw-title{color:#8fd8ff;font-weight:700;margin-right:10px}
.tk-hw-summary{color:#c9d4ce}
.tk-hw-removed{margin:8px 0 0;padding-left:18px;line-height:1.8}
.tk-hw-removed li{color:#d8a08a}
@media(max-width:640px){.tk-props{grid-template-columns:1fr}.tk-prow{grid-template-columns:92px 1fr}}
</style>
"""

    return f'''
<meta charset="utf-8">
<div class="tk">
  {''.join(radios)}
  <div class="tk-rack">{''.join(rack_parts)}</div>
  <div class="tk-panels">{''.join(panels)}</div>
  {hw_bar}
</div>
{style}
'''


# ---- 原曲音色画像（实测特征条 + 拟合依据表）----
PROFILE_METRICS = [
    ("brightness", "明亮度", "#7fd4ff"),
    ("distortion", "失真/增益", "#ff5252"),
    ("compression", "压缩感", "#8fd8ff"),
    ("reverb", "混响空间", "#6fe3e0"),
    ("low_end", "低频厚度", "#ffc24d"),
    ("noise", "噪声/哼声", "#9aa7b8"),
]


def render_tone_profile(rec: dict[str, Any]) -> str:
    """渲染「原曲音色画像」：实测特征条 + 原始数值 + 拟合依据表。"""
    feats = rec.get("features") or {}
    scores = feats.get("scores", rec.get("tone_profile", {}))
    raw = feats.get("raw", {})

    bars = []
    for key, label, color in PROFILE_METRICS:
        val = float(scores.get(key, 0) or 0)
        bars.append(f'''
        <div class="tkpf-row">
          <span class="tkpf-label">{label}</span>
          <span class="tkpf-track"><i style="width:{val*100:.0f}%;background:{color}"></i></span>
          <span class="tkpf-val" style="color:{color}">{val*100:.0f}%</span>
        </div>''')

    chips = []
    chip_map = [
        ("频谱质心", lambda: f"{raw.get('centroid_hz', 0):.0f} Hz"),
        ("动态范围", lambda: f"{raw.get('dynamic_range_db', 0):.1f} dB"),
        ("峰值因子", lambda: f"{raw.get('crest_factor', 0):.1f}"),
        ("延迟周期", lambda: (f"{raw['delay_ms']:.0f} ms" if raw.get("delay_ms") else "未检出")),
        ("延迟可信度", lambda: f"{raw.get('delay_confidence', 0):.0%}"),
        ("混响 RT60", lambda: (f"{raw['reverb_rt60_s']:.2f} s" if raw.get("reverb_rt60_s") else "未检出")),
        ("速度", lambda: (f"{raw['tempo_bpm']:.0f} BPM" if raw.get("tempo_bpm") else "—")),
    ]
    for name, fn in chip_map:
        chips.append(f'<span class="tkpf-chip"><b>{name}</b>{_esc(fn())}</span>')

    report_rows = []
    for row in rec.get("fit_report", []):
        manual = row.get("status") == "需人工确认"
        badge = ("<span class='tkpf-badge warn'>需手动</span>" if manual
                 else "<span class='tkpf-badge ok'>已拟合</span>")
        report_rows.append(f'''
        <tr>
          <td>{_esc(row.get("feature", ""))}</td>
          <td>{_esc(row.get("measured", ""))}</td>
          <td>{_esc(row.get("module", ""))}</td>
          <td class="tkpf-param">{_esc(row.get("param", ""))}</td>
          <td>{badge}</td>
        </tr>''')

    coverage = rec.get("fit_coverage")
    coverage_html = ""
    if coverage is not None:
        coverage_html = f'''
        <div class="tkpf-cov">
          <div class="tkpf-cov-num">{coverage*100:.0f}%</div>
          <div class="tkpf-cov-text">
            <b>特征覆盖度</b><br>
            原曲中可识别的音色特征，已被对应设备模块覆盖的比例。<br>
            <span>这是「分析依据完整度」，不是与原曲的听感相似度——最终请用耳朵校准。</span>
          </div>
        </div>'''

    table_html = f'''
    <table class="tkpf-table">
      <thead><tr><th>原曲特征</th><th>实测值</th><th>对应模块</th><th>拟合参数</th><th>状态</th></tr></thead>
      <tbody>{''.join(report_rows)}</tbody>
    </table>''' if report_rows else ""

    return f'''
<meta charset="utf-8">
<div class="tkpf">
  <div class="tkpf-title">🎯 原曲音色画像（软件实测，非风格猜测）</div>
  <div class="tkpf-bars">{''.join(bars)}</div>
  <div class="tkpf-chips">{''.join(chips)}</div>
  {coverage_html}
  {table_html}
</div>
<style>
.tkpf{{font-family:'Segoe UI','Microsoft YaHei',sans-serif;background:linear-gradient(180deg,#151817,#0c0e0d);
border:1px solid #262c29;border-radius:18px;padding:16px 18px;color:#e8ece9;margin:6px 0;user-select:none}}
.tkpf-title{{font-size:15px;font-weight:800;letter-spacing:.5px;margin-bottom:12px;color:#eaf3ed}}
.tkpf-bars{{display:grid;grid-template-columns:1fr 1fr;gap:8px 22px}}
.tkpf-row{{display:grid;grid-template-columns:78px 1fr 42px;align-items:center;gap:10px;font-size:13px}}
.tkpf-label{{color:#aeb9b3}}
.tkpf-track{{height:8px;border-radius:4px;background:#2a312d;overflow:hidden}}
.tkpf-track i{{display:block;height:100%;border-radius:4px}}
.tkpf-val{{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}}
.tkpf-chips{{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 4px}}
.tkpf-chip{{font-size:12px;color:#c9d4ce;background:#1b201e;border:1px solid #2a312d;
border-radius:999px;padding:5px 12px}}
.tkpf-chip b{{color:#8fd8ff;margin-right:6px;font-weight:700}}
.tkpf-cov{{display:flex;gap:16px;align-items:center;background:#141816;border:1px solid #2a312d;
border-radius:14px;padding:12px 16px;margin:12px 0}}
.tkpf-cov-num{{font-size:34px;font-weight:800;color:#7dffa8;line-height:1}}
.tkpf-cov-text{{font-size:12px;color:#aeb9b3;line-height:1.7}}
.tkpf-cov-text span{{color:#77827c}}
.tkpf-table{{width:100%;border-collapse:collapse;font-size:12.5px;margin-top:10px}}
.tkpf-table th{{text-align:left;color:#8ff0b4;background:#1e4632;padding:8px 10px;font-weight:700}}
.tkpf-table td{{padding:8px 10px;border-bottom:1px solid #232925;color:#d3dcd6;vertical-align:top}}
.tkpf-table .tkpf-param{{color:#ffd9a0;font-variant-numeric:tabular-nums;white-space:nowrap}}
.tkpf-badge{{padding:2px 9px;border-radius:999px;font-size:11px;font-weight:700;white-space:nowrap}}
.tkpf-badge.ok{{background:#14402c;color:#7dffa8}}
.tkpf-badge.warn{{background:#4a3a12;color:#ffd166}}
@media(max-width:640px){{.tkpf-bars{{grid-template-columns:1fr}}}}
</style>
'''
