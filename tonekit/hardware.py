# -*- coding: utf-8 -*-
"""设备能力适配：把「理想效果链」裁剪成「这台设备真能实现的方案」。

解决新手三个痛点：
1. 综合效果器效果块数量有限 → 按优先级保核心、砍装饰；
2. 某些效果器在同一设备上互斥（只能二选一）→ 按风格与音色特征决定保留谁；
3. 廉价设备每块只有两三个可调旋钮 → 只输出设备开放的参数，并标注哪些参数不可调。

适配结果会同时给出：
- steps：可直接在设备上照做的步骤（参数已投影到设备能力）；
- removed：被砍掉的效果及原因；
- exclusive_decisions：互斥组的取舍决定；
- manual：需要在设备编辑器/真实踏板上完成的事项。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from .chain_order import EFFECT_CATALOG, build_steps, flow_diagram

DATA_DIR = Path(__file__).resolve().parent / "data"

# 互斥组内的取舍偏好（按风格 id）
DRIVE_PREFERENCE = {
    "metal": ["distortion", "boost", "overdrive", "fuzz"],
    "djent": ["distortion", "boost", "overdrive", "fuzz"],
    "hard_rock": ["distortion", "boost", "overdrive", "fuzz"],
    "shred": ["distortion", "boost", "overdrive", "fuzz"],
    "punk": ["distortion", "fuzz", "overdrive", "boost"],
    "grunge": ["fuzz", "overdrive", "distortion", "boost"],
    "indie_shoegaze": ["fuzz", "overdrive", "distortion", "boost"],
    "ambient": ["overdrive", "fuzz", "distortion", "boost"],
    "blues": ["overdrive", "fuzz", "distortion", "boost"],
    "country": ["overdrive", "distortion", "fuzz", "boost"],
    "classic_rock": ["overdrive", "distortion", "boost", "fuzz"],
    "funk": ["boost", "overdrive", "distortion", "fuzz"],
    "clean_pop": ["overdrive", "boost", "distortion", "fuzz"],
    "jazz": ["overdrive", "boost", "fuzz", "distortion"],
}

# 设备没有某效果时的近似替代（按顺序尝试）
SUBSTITUTE = {
    "fuzz": ["overdrive", "distortion"],
    "phaser": ["chorus", "flanger"],
    "flanger": ["chorus", "phaser"],
    "tremolo": ["chorus"],
    "wah": [],  # 哇音通常需要真实踏板/表情踏板，不自动替代
    "pitch": [],
    "limiter": ["compressor"],
}


@lru_cache(maxsize=1)
def load_profiles() -> dict[str, dict]:
    with (DATA_DIR / "hardware.yaml").open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return {p["id"]: p for p in data["profiles"]}


def list_profiles() -> list[dict[str, Any]]:
    return [
        {"id": p["id"], "name": p["name"], "type": p.get("type", ""),
         "max_blocks": p["max_blocks"], "note": p.get("note", "")}
        for p in load_profiles().values()
    ]


def get_profile(profile_id: str, max_blocks: int | None = None) -> dict:
    if profile_id not in load_profiles():
        raise KeyError(f"未知设备档案 {profile_id!r}，可用：{', '.join(load_profiles())}")
    import copy
    profile = copy.deepcopy(load_profiles()[profile_id])
    if max_blocks is not None:
        profile["max_blocks"] = max_blocks
    return profile


def _support_for(profile: dict, effect: str, core_params: dict) -> list[str] | None:
    """返回该效果在设备上开放的参数列表；None 表示设备不支持该效果。"""
    if effect == "amp_sim":
        return [] if profile.get("amp_modeling", True) else None
    unavailable = set(profile.get("unavailable", []))
    if effect in unavailable:
        return None
    explicit = profile.get("params", {}).get(effect)
    if explicit is not None:
        return list(explicit)
    if profile.get("default_support", "basic") == "full":
        # full：保留模板中的全部参数（调用方投影时以模板键为准）
        return ["*"]
    return list(core_params.get(effect, []))


def _priority(effect: str, style: dict, features: dict) -> float:
    """块数不足时的保留优先级（分数越高越优先保留）。"""
    gain_need = style.get("needs", {}).get("gain", 0.5)
    scores = features.get("scores", {}) if features else {}
    base = {
        "amp_sim": 100,
        "distortion": 90,
        "overdrive": 88,
        "fuzz": 86,
        "boost": 55,
        "noise_gate": 80 if gain_need > 0.6 else 35,
        "compressor": 72 + scores.get("compression", 0.3) * 15,
        "eq": 52,
        "delay": 62,
        "reverb": 60,
        "chorus": 46,
        "phaser": 45,
        "flanger": 45,
        "tremolo": 44,
        "wah": 50,
        "pitch": 40,
        "limiter": 30,
    }
    return base.get(effect, 40)


def adapt_to_hardware(
    recommendation: dict,
    profile_id: str | None = None,
    max_blocks: int | None = None,
) -> dict[str, Any] | None:
    """把推荐结果适配到设备档案。profile_id 为 None/daw/pedal 且未限块数时返回 None（不裁剪）。"""
    if not profile_id:
        return None
    profile = get_profile(profile_id, max_blocks)
    if profile.get("max_blocks", 99) >= 99 and not profile.get("unavailable"):
        # 全开放设备：只做参数完整性说明，不做裁剪
        return {
            "profile_id": profile["id"],
            "profile_name": profile["name"],
            "max_blocks": profile["max_blocks"],
            "blocks_used": len(recommendation["steps"]),
            "count_amp": profile.get("count_amp", False),
            "steps": recommendation["steps"],
            "removed": [],
            "exclusive_decisions": [],
            "param_notes": [],
            "manual": [],
            "summary": "该设备无块数与参数限制，完整保留推荐链。",
        }

    style_id = recommendation["style"]["id"]
    style = {"needs": recommendation["style"].get("needs", {})}
    features = recommendation.get("features", {})
    core_params = load_profiles_core_params()

    amp_id = recommendation.get("amp", {}).get("id") if recommendation.get("amp") else None
    amp_name = (recommendation.get("amp") or {}).get("name")

    entries: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    param_notes: list[str] = []
    manual: list[str] = []
    exclusive_decisions: list[dict[str, Any]] = []

    # 1) 可用性与参数投影
    for step in recommendation["steps"]:
        fx = step["effect"]
        params = dict(step.get("params", {}))

        if fx == "amp_sim":
            if not profile.get("amp_modeling", True):
                removed.append({"effect": fx, "name": step["name"],
                                "reason": "设备无箱头模拟模块"})
                manual.append("该设备没有箱头建模：请把吉他接入真实吉他音箱，"
                              "并按顺序把驱动/调制/空间效果摆到音箱前级前后。")
                continue
            entries.append({"effect": fx, "params": {}, "reason": step.get("reason", ""),
                           "amp_id": step.get("amp_id"), "amp_name": step.get("amp_name")})
            if not profile.get("ir_support", False):
                param_notes.append(
                    f"箱头模块：在设备 AMP 菜单选择「{amp_name or amp_id}」相近模型；"
                    "该机型不支持自定义 IR，箱体/麦克风为出厂模拟。"
                )
            continue

        if fx == "cabinet":
            # AMP/CAB 独立模块的设备（如 FB-100）保留为单独一块；
            # 一体箱/音箱建模设备的箱体已含在 AMP 模型中，不额外占块。
            if profile.get("separate_cab", False):
                entries.append({
                    "effect": "cabinet", "params": {}, "reason": step.get("reason", ""),
                    "amp_id": step.get("amp_id"), "amp_name": step.get("amp_name"),
                })
                if profile.get("ir_support", False):
                    param_notes.append(
                        f"CAB 模块：选择与 {amp_name or amp_id} 匹配的箱体/IR（设备支持导入自定义 IR）。"
                    )
                else:
                    param_notes.append("CAB 模块：选择与箱头匹配的出厂箱体模拟。")
            else:
                param_notes.append(
                    f"该设备箱头与箱体一体（{profile['name']}），CAB 不单独占块，"
                    "箱体染色已包含在 AMP 模型中，无需另设。"
                )
            continue

        allowed = _support_for(profile, fx, core_params)
        if allowed is None:
            # 尝试替代
            substitute = None
            for cand in SUBSTITUTE.get(fx, []):
                if _support_for(profile, cand, core_params) is not None:
                    substitute = cand
                    break
            if substitute:
                sub_meta = EFFECT_CATALOG.get(substitute, {})
                removed.append({
                    "effect": fx, "name": step["name"],
                    "reason": f"设备无此效果，用「{sub_meta.get('name', substitute)}」近似替代",
                })
                params = _filter_params(params, core_params.get(substitute, []))
                entries.append({"effect": substitute, "params": params,
                                 "reason": f"设备适配替代：{step['name']} → {sub_meta.get('name', substitute)}"})
            else:
                removed.append({"effect": fx, "name": step["name"],
                                "reason": "设备不支持该效果"})
                if fx in ("wah", "pitch"):
                    manual.append(
                        f"「{step['name']}」需要外接表情踏板/独立效果器；"
                        "若没有，可跳过，用压缩+驱动替代主要手感。"
                    )
            continue

        if allowed != ["*"]:
            kept_params = _filter_params(params, allowed)
            dropped_keys = [k for k in params if k not in kept_params]
            if dropped_keys:
                param_notes.append(
                    f"{EFFECT_CATALOG.get(fx, {}).get('name', fx)}：设备仅开放 "
                    f"{('、'.join(allowed)) or '固定预设'}，"
                    f"以下参数保持出厂默认/需在电脑编辑器中调整：{('、'.join(dropped_keys))}"
                )
            params = kept_params

        entries.append({"effect": fx, "params": params, "reason": step.get("reason", "")})

    # 1.5) 同效果去重：替代可能与链中原有效果撞车（如 fuzz→overdrive 而 overdrive 已存在）
    seen_effects: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for entry in entries:
        fx = entry["effect"]
        if fx in seen_effects:
            removed.append({
                "effect": fx,
                "name": EFFECT_CATALOG.get(fx, {}).get("name", fx),
                "reason": "同类效果在该设备上只能保留一个，已合并重复项",
            })
            continue
        seen_effects.add(fx)
        deduped.append(entry)
    entries = deduped

    # 2) 互斥组二选一
    preference = DRIVE_PREFERENCE.get(style_id, ["overdrive", "distortion", "fuzz"])
    for group in profile.get("exclusive_groups", []):
        present = [e for e in entries if e["effect"] in group]
        if len(present) <= 1:
            continue
        ordered = sorted(present, key=lambda e: _choice_rank(e["effect"], preference, group))
        winner = ordered[0]
        for loser in ordered[1:]:
            entries.remove(loser)
            removed.append({
                "effect": loser["effect"],
                "name": EFFECT_CATALOG.get(loser["effect"], {}).get("name", loser["effect"]),
                "reason": "与保留效果共用设备模块（互斥二选一）",
            })
        exclusive_decisions.append({
            "group": group,
            "kept": EFFECT_CATALOG.get(winner["effect"], {}).get("name", winner["effect"]),
            "dropped": [EFFECT_CATALOG.get(e["effect"], {}).get("name", e["effect"]) for e in ordered[1:]],
            "reason": f"按「{recommendation['style']['name']}」风格优先保留 {winner['effect']}",
        })

    # 3) 效果块预算（AMP 与独立 CAB 都可能占用设备模块）
    budget = profile["max_blocks"]
    amp_count = 1 if any(e["effect"] == "amp_sim" for e in entries) else 0
    cab_count = 1 if profile.get("separate_cab", False) and any(
        e["effect"] == "cabinet" for e in entries
    ) else 0
    if profile.get("count_amp", True):
        effect_budget = budget - amp_count - cab_count
    else:
        effect_budget = budget

    def is_effect(e: dict) -> bool:
        return e["effect"] not in ("amp_sim", "cabinet")

    effect_entries = [e for e in entries if is_effect(e)]
    while len(effect_entries) > effect_budget and effect_entries:
        victim = min(effect_entries, key=lambda e: _priority(e["effect"], style, features))
        effect_entries.remove(victim)
        entries.remove(victim)
        removed.append({
            "effect": victim["effect"],
            "name": EFFECT_CATALOG.get(victim["effect"], {}).get("name", victim["effect"]),
            "reason": f"设备最多 {budget} 个块（箱头占 {1 if profile.get('count_amp', True) else 0} 个），按优先级舍弃",
        })
        if victim["effect"] in ("delay", "reverb"):
            manual.append(f"块数不足无法同时开启延迟与混响：优先保留当前的空间效果，另一个可在独奏时手动切换。")

    # 4) 重新按标准信号流排序并编号（build_steps 会自动补回 AMP；
    #    CAB 已在 entries 中时保留，不会重复插入）
    final_steps = build_steps(
        [{"effect": e["effect"], "params": e["params"], "reason": e.get("reason", "")}
         for e in entries if e["effect"] != "amp_sim"],
        amp_id=amp_id, amp_name=amp_name,
        # 只有 AMP/CAB 独立模块的设备才保留独立 CAB；一体箱的箱体已含在 AMP 内
        include_cabinet=bool(profile.get("separate_cab", False)),
    )
    # build_steps 会重新插入 amp；保证箱头参数为空
    blocks_used = len(final_steps)

    summary = (
        f"已按「{profile['name']}」适配：使用 {blocks_used}/{budget} 个效果块，"
        f"保留 {('、'.join(s['name'] for s in final_steps)) or '仅箱头'}；"
        f"裁剪 {len(removed)} 项。"
    )

    return {
        "profile_id": profile["id"],
        "profile_name": profile["name"],
        "type": profile.get("type", ""),
        "max_blocks": budget,
        "blocks_used": blocks_used,
        "count_amp": profile.get("count_amp", True),
        "ir_support": profile.get("ir_support", False),
        "steps": final_steps,
        "flow_diagram": flow_diagram(final_steps),
        "removed": removed,
        "exclusive_decisions": exclusive_decisions,
        "param_notes": param_notes,
        "manual": manual,
        "summary": summary,
    }


def _filter_params(params: dict, allowed: list[str]) -> dict:
    if allowed == ["*"]:
        return dict(params)
    return {k: v for k, v in params.items() if k in allowed}


def _choice_rank(effect: str, preference: list[str], group: list[str]) -> int:
    # 组内按风格偏好排序；不在偏好表里的排最后
    pref = preference if effect in preference else []
    return preference.index(effect) if effect in preference else 100 + group.index(effect)


@lru_cache(maxsize=1)
def load_profiles_core_params() -> dict[str, list[str]]:
    with (DATA_DIR / "hardware.yaml").open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data.get("core_params", {})
