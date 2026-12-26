# -*- coding: utf-8 -*-
"""吉他品牌 / 型号 / 拾音器数据库加载与解析。"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

DATA_DIR = Path(__file__).resolve().parent / "data"


def _load_yaml(filename: str) -> dict[str, Any]:
    path = DATA_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"数据库文件缺失: {path}")
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


class GuitarDB:
    """只读数据库：品牌型号、拾音器布局、风格、音箱。"""

    def __init__(self) -> None:
        pickups = _load_yaml("pickups.yaml")
        guitars = _load_yaml("guitars.yaml")
        styles = _load_yaml("styles.yaml")
        self.pickup_types: dict[str, dict] = pickups["pickup_types"]
        self.configs: dict[str, dict] = pickups["configs"]
        self.brands: list[dict] = guitars["brands"]
        self.amps: dict[str, dict] = {a["id"]: a for a in styles["amps"]}
        self.styles: list[dict] = styles["styles"]
        self._brand_index = {b["id"]: b for b in self.brands}
        self._model_index: dict[tuple[str, str], dict] = {}
        for b in self.brands:
            for m in b.get("models", []):
                self._model_index[(b["id"], m["id"])] = m

    # ---------- 拾音器 ----------
    def pickup_config(self, code: str) -> dict:
        if code not in self.configs:
            raise KeyError(
                f"未知拾音器布局 {code!r}，可选：{', '.join(self.configs)}"
            )
        return self.configs[code]

    def pickup_traits(self, code: str) -> dict[str, float]:
        """返回布局的归一化特征；型号可再用 profile 覆盖。"""
        return dict(self.pickup_config(code)["traits"])

    # ---------- 品牌型号 ----------
    def list_brands(self) -> list[dict[str, Any]]:
        """品牌列表（含型号摘要），供界面下拉框使用。"""
        out = []
        for b in self.brands:
            out.append({
                "id": b["id"],
                "name": b["name"],
                "country": b.get("country", ""),
                "tier": b.get("tier", ""),
                "models": [
                    {"id": m["id"], "name": m["name"], "pickup": m.get("pickup")}
                    for m in b.get("models", [])
                ],
            })
        return out

    def get_brand(self, brand_id: str) -> dict:
        if brand_id not in self._brand_index:
            raise KeyError(f"未知品牌 {brand_id!r}")
        return self._brand_index[brand_id]

    def get_model(self, brand_id: str, model_id: str) -> dict:
        key = (brand_id, model_id)
        if key not in self._model_index:
            raise KeyError(f"未知型号 {brand_id}/{model_id}")
        return self._model_index[key]

    def resolve_guitar(
        self,
        brand_id: str | None = None,
        model_id: str | None = None,
        pickup_override: str | None = None,
        custom_config: str | None = None,
    ) -> dict[str, Any]:
        """把用户选择解析成完整的吉他画像。

        优先级：显式拾音器布局 > 型号自带布局。
        只选品牌未选型号时，使用该品牌第一个型号的布局作为代表。
        """
        brand = None
        model = None
        if brand_id:
            brand = self.get_brand(brand_id)
            if model_id:
                model = self.get_model(brand_id, model_id)
            elif brand.get("models"):
                model = brand["models"][0]

        code = pickup_override or (model or {}).get("pickup") or custom_config
        if not code:
            # 没有任何选择时给一个中性默认（SSS）
            code = "SSS"

        cfg = self.pickup_config(code)
        traits = dict(cfg["traits"])
        if model and isinstance(model.get("profile"), dict):
            traits.update(model["profile"])

        amp_id = (model or {}).get("amp")
        amp = self.amps.get(amp_id) if amp_id else None

        return {
            "brand_id": brand_id,
            "brand_name": brand["name"] if brand else "未指定品牌",
            "model_id": model_id if model else None,
            "model_name": model["name"] if model else "自定义",
            "pickup_code": code,
            "pickup_name": cfg["name"],
            "pickup_description": cfg["description"],
            "positions": cfg.get("positions", {}),
            "traits": traits,
            "tags": (model or {}).get("tags", []),
            "default_amp_id": amp_id,
            "default_amp": amp,
            "note": (model or {}).get("note", ""),
        }

    def get_style(self, style_id: str) -> dict:
        for s in self.styles:
            if s["id"] == style_id:
                return s
        raise KeyError(f"未知风格 {style_id!r}")


@lru_cache(maxsize=1)
def get_db() -> GuitarDB:
    return GuitarDB()
