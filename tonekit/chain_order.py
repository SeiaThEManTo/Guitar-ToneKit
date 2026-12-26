# -*- coding: utf-8 -*-
"""效果器信号流顺序引导。

新手最常见的错误是把效果器随意排列，导致：
- 调音器被失真污染后无法校准；
- 噪声门放在高增益失真之前，门限永远打不开；
- 延迟/混响排在失真前面，空间效果被再次扭曲；
- 调制效果放在箱头前面，声音发糊。

本模块给出吉他效果链的「标准信号流」，并为每一个效果位置附上原因。
顺序不是宗教：噪声门、哇音、EQ 等都存在常见例外，代码会在 warnings
里说明这些例外成立的条件，而不是简单报错。
"""

from __future__ import annotations

from typing import Any

# 数字越小越靠近信号入口（吉他 → 音箱）
EFFECT_CATALOG: dict[str, dict[str, Any]] = {
    "tuner": {
        "name": "调音器",
        "category": "工具",
        "rank": 0,
        "tip": "必须永远放在第一。经过任何失真/混响后，调音器会把效果尾音误判为音高。",
        "position": "吉他之后、一切效果之前",
    },
    "wah": {
        "name": "哇音踏板",
        "category": "滤波/表情",
        "rank": 10,
        "tip": "放在失真/压缩之前，让哇音的滤波扫频被后续增益染色；也可放在过载后得到更现代的音色。",
        "position": "调音器之后，压缩与失真之前",
    },
    "pitch": {
        "name": "移调/八度",
        "category": "音高",
        "rank": 15,
        "tip": "通常与哇音相邻、放在失真前，避免失真破坏音高跟踪。",
        "position": "哇音之后，压缩之前",
    },
    "compressor": {
        "name": "压缩器",
        "category": "动态",
        "rank": 20,
        "tip": "让强弱音更均匀、延长延音，并推动后面的失真。放失真前是主流用法；若想保留失真动态，也可放箱头后。",
        "position": "失真之前（主流）",
    },
    "boost": {
        "name": "推子/激励",
        "category": "增益",
        "rank": 30,
        "tip": "用干净增益推动箱头或过载，提升独奏音量与延音。放在失真前；若用于提升整体音量，可放最后。",
        "position": "压缩之后、失真之前",
    },
    "fuzz": {
        "name": "法兹 Fuzz",
        "category": "增益",
        "rank": 38,
        "tip": "对前端信号极其敏感，通常放在过载/失真之前，让过载去塑造法兹的音色；放后面容易糊成一团。",
        "position": "压缩之后，过载之前",
    },
    "overdrive": {
        "name": "过载 Overdrive",
        "category": "增益",
        "rank": 42,
        "tip": "轻度过载，保留演奏动态。与法兹串联时法兹在前。",
        "position": "法兹之后、失真之前",
    },
    "distortion": {
        "name": "失真 Distortion",
        "category": "增益",
        "rank": 50,
        "tip": "高增益核心。之后再接噪声门收紧噪底；不要把延迟/混响放到它前面。",
        "position": "过载之后、噪声门之前",
    },
    "noise_gate": {
        "name": "噪声门",
        "category": "动态",
        "rank": 60,
        "tip": "高增益下最常用的位置：失真之后、箱头之前，用来切断失真产生的噪音。门限需随增益调节。",
        "position": "失真之后、EQ/箱头之前（高增益）",
    },
    "eq": {
        "name": "均衡 EQ",
        "category": "滤波",
        "rank": 70,
        "tip": "箱头前的 EQ 改变进入音箱的音色；箱头后的 EQ 更像混音调整。金属常用的中频凹陷（scoop）在箱头前或回路中。",
        "position": "噪声门之后、箱头之前（也可进效果回路）",
    },
    "amp_sim": {
        "name": "箱头模拟",
        "category": "箱头",
        "rank": 80,
        "tip": "效果链的音色核心：前级失真、后级染色都在这里。前面的效果决定推动什么音色，后面的效果负责空间。",
        "position": "所有增益类效果之后",
    },
    "cabinet": {
        "name": "箱体/IR 模拟",
        "category": "箱体",
        "rank": 90,
        "tip": "必须紧跟箱头：吉他音箱的箱体+麦克风决定了一半的音色。无箱体的箱头模拟会显得刺耳单薄。",
        "position": "箱头模拟之后",
    },
    "chorus": {
        "name": "合唱 Chorus",
        "category": "调制",
        "rank": 100,
        "tip": "调制类效果放在箱头之后，音色更干净；也可接进音箱效果回路。",
        "position": "箱体之后、延迟之前",
    },
    "phaser": {
        "name": "相位 Phaser",
        "category": "调制",
        "rank": 101,
        "tip": "与合唱同属调制类，保持在延迟/混响之前，空间层次才清楚。",
        "position": "箱体之后、延迟之前",
    },
    "flanger": {
        "name": "镶边 Flanger",
        "category": "调制",
        "rank": 102,
        "tip": "调制类效果，顺序与合唱/相位互换通常只是口味差异。",
        "position": "箱体之后、延迟之前",
    },
    "tremolo": {
        "name": "颤音 Tremolo",
        "category": "调制",
        "rank": 103,
        "tip": "音量起伏效果，放箱体后更像真实音箱颤音；放失真前会产生额外谐波。",
        "position": "箱体之后、延迟之前",
    },
    "delay": {
        "name": "延迟 Delay",
        "category": "空间",
        "rank": 110,
        "tip": "必须在混响之前：先有清晰的回声，再叠加空间混响，否则回声会被混响糊掉。",
        "position": "调制之后、混响之前",
    },
    "reverb": {
        "name": "混响 Reverb",
        "category": "空间",
        "rank": 120,
        "tip": "通常是效果链最后一环，模拟房间/弹簧/厅堂空间。只有需要特别处理时才放在延迟前。",
        "position": "延迟之后，通常为最后一环",
    },
    "limiter": {
        "name": "限制器",
        "category": "输出",
        "rank": 130,
        "tip": "防止数字削波，也可作为总线保护放在链尾。",
        "position": "链尾",
    },
}

# 常见例外说明（出现这些相邻关系时给出提示而非警告）
EXCEPTIONS = [
    {
        "pair": ("compressor", "distortion"),
        "note": "压缩也可放在失真之后，用于保留演奏动态、控制失真后的峰值。",
    },
    {
        "pair": ("noise_gate", "distortion"),
        "note": "少数做法把噪声门放在失真前（门控吉他本身噪音），高增益主流仍在失真后。",
    },
    {
        "pair": ("chorus", "delay"),
        "note": "调制与延迟的先后可按口味互换；本工具默认调制在前以保证回声清晰。",
    },
]


def order_ids(effect_ids: list[str]) -> list[str]:
    """按标准信号流排序，未知 id 排到最后并保持稳定。"""
    known = [e for e in effect_ids if e in EFFECT_CATALOG]
    unknown = [e for e in effect_ids if e not in EFFECT_CATALOG]
    known.sort(key=lambda e: EFFECT_CATALOG[e]["rank"])
    return known + unknown


def validate_order(ids: list[str]) -> list[str]:
    """检查用户手动排列的顺序是否违反主流规则，返回中文提示列表。"""
    warnings: list[str] = []
    ranks = {e: EFFECT_CATALOG[e]["rank"] for e in ids if e in EFFECT_CATALOG}

    # 按用户输入顺序检查相邻效果是否出现「后一个效果排名更靠前」的逆序
    prev_effect: str | None = None
    for effect in ids:
        if effect not in EFFECT_CATALOG:
            continue
        if prev_effect is not None and ranks[effect] < ranks[prev_effect]:
            pair = (prev_effect, effect)
            if not any(set(ex["pair"]) == set(pair) for ex in EXCEPTIONS):
                warnings.append(
                    f"{EFFECT_CATALOG[prev_effect]['name']} 排在 "
                    f"{EFFECT_CATALOG[effect]['name']} 之后，与主流信号流不符："
                    f"{EFFECT_CATALOG[effect]['tip']}"
                )
        prev_effect = effect

    if "tuner" in ids and ids[0] != "tuner":
        warnings.append("调音器不在第一位：经过效果处理后调音可能失准。")
    if "delay" in ids and "reverb" in ids and ranks.get("delay", 0) > ranks.get("reverb", 0):
        warnings.append("混响排在延迟之前：回声会被混响淹没，建议延迟在前、混响收尾。")
    return warnings


def build_steps(entries: list[dict[str, Any]], amp_id: str | None = None,
                amp_name: str | None = None,
                include_cabinet: bool = True) -> list[dict[str, Any]]:
    """把推荐结果（含 params）整理成带顺序编号、名称、原因的步骤列表。

    entries: [{"effect": "compressor", "params": {...}, "reason": "..."}]
    若提供 amp_id，则在箱头位置（rank 80）自动插入箱头模拟步骤；
    include_cabinet=False 时不自动补箱体（用于箱头/箱体一体的设备适配）。
    """
    entries = [dict(e) for e in entries]
    if amp_id and not any(e.get("effect") == "amp_sim" for e in entries):
        entries.append({
            "effect": "amp_sim",
            "amp_id": amp_id,
            "amp_name": amp_name or amp_id,
            "params": {},
            "reason": "按原曲增益/亮度选择的箱头，是整条链的音色核心（前级失真与后级染色）。",
        })
    # 箱体/IR 紧跟箱头，作为独立环节（对应 FB-100 等设备的 CAB 模块）
    if include_cabinet and amp_id and not any(e.get("effect") == "cabinet" for e in entries):
        entries.append({
            "effect": "cabinet",
            "amp_id": amp_id,
            "amp_name": amp_name or amp_id,
            "params": {},
            "reason": "吉他音箱的箱体+麦克风决定约一半音色；优先加载与箱头匹配的 IR，无 IR 时使用箱体近似。",
        })
    entries.sort(key=lambda e: EFFECT_CATALOG.get(e["effect"], {}).get("rank", 999))
    steps = []
    for i, e in enumerate(entries, start=1):
        meta = EFFECT_CATALOG.get(e["effect"], {
            "name": e["effect"], "category": "其他", "rank": 999,
            "tip": "未收录的效果器，请在 DAW 中手动添加。",
            "position": "",
        })
        steps.append({
            "order": i,
            "effect": e["effect"],
            "name": meta["name"],
            "category": meta["category"],
            "position": meta["position"],
            "tip": meta["tip"],
            "params": e.get("params", {}),
            "reason": e.get("reason", ""),
            "amp_id": e.get("amp_id") or (amp_id if e["effect"] in ("amp_sim", "cabinet") else None),
            "amp_name": e.get("amp_name") or (
                amp_name if e["effect"] in ("amp_sim", "cabinet") else None
            ),
        })
    return steps


def flow_diagram(steps: list[dict[str, Any]]) -> str:
    """生成纯文本信号流图。"""
    line = "吉他 → " + " → ".join(s["name"] for s in steps) + " → 音箱/声卡"
    return line
