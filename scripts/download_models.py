# -*- coding: utf-8 -*-
"""一键下载 Demucs 分轨模型，并可选内置到项目 models/ 目录（离线部署）。

为什么需要这个脚本：
    首次运行分轨时，Demucs 会自动从 Meta 官方源下载约 52MB 的模型权重到
    用户缓存目录（Windows: %USERPROFILE%\\.cache\\torch\\hub\\checkpoints）。
    国内网络可能很慢或失败；企业/离线环境也无法联网。本脚本提供：
      1) 显式、可重试的下载入口；
      2) 把权重复制进项目 models/hub/checkpoints/，之后整个项目断网可用；
      3) 打印缓存位置与校验信息，方便在多台电脑间拷贝部署。

用法：
    python scripts/download_models.py                     # 下载默认 htdemucs_6s 并内置
    python scripts/download_models.py --model htdemucs    # 下载其他模型
    python scripts/download_models.py --cache-only        # 只下载到用户缓存，不复制进项目
    python scripts/download_models.py --check             # 只检查是否已就绪，不下载

离线部署：
    方式 A（推荐）：在能联网的机器运行本脚本（不带 --cache-only），
                   然后把整个 models/ 文件夹拷到离线机器的项目根目录。
    方式 B：把 %USERPROFILE%/.cache/torch/hub/checkpoints/ 下的 .th 文件
                   拷到离线机器相同位置；或设置环境变量
                   TORCH_HOME=你存放 hub 目录的路径。

模型许可：Demucs 代码为 MIT；模型权重由 Meta Platforms 发布，
         具体许可以官方仓库/模型卡为准（部分音频模型为 CC-BY-NC 4.0），
         商用前请自行核实。详见 docs/MODEL_DEPLOYMENT.md。
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOCAL_CKPT_DIR = PROJECT_ROOT / "models" / "hub" / "checkpoints"

# 各模型权重在 torch hub 中的签名文件名（来自 demucs.pretrained.ROOT_URLS）
KNOWN_SIGS = {
    "htdemucs_6s": "5c90dfd2-34c22ccb.th",
    "htdemucs": "955717e87534559f79e6e243c838023031d6a1f4.th",
    "htdemucs_ft": "f799d30b-71110e1d.th",
    "mdx_extra": "37eb1f10-04d31088.th",
    "mdx_extra_q": "cc71089c-f6a58f0c.th",
}


def _fmt_size(path: Path) -> str:
    return f"{path.stat().st_size / 1024 / 1024:.1f} MB"


def _sha256_short(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def _find_cached_ckpt(torch_hub_dir: Path, model_name: str) -> Path | None:
    ckpt_dir = torch_hub_dir / "checkpoints"
    if not ckpt_dir.exists():
        return None
    sig = KNOWN_SIGS.get(model_name)
    if sig and (ckpt_dir / sig).exists():
        return ckpt_dir / sig
    # 兜底：取目录中最新的 .th（不同 demucs 版本签名可能变化）
    files = sorted(ckpt_dir.glob("*.th"), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None


def main() -> int:
    parser = argparse.ArgumentParser(description="下载并部署 Demucs 模型权重")
    parser.add_argument(
        "--model",
        default="htdemucs_6s",
        choices=sorted(KNOWN_SIGS.keys()),
        help="要下载的模型（默认 htdemucs_6s，六轨含吉他）",
    )
    parser.add_argument(
        "--cache-only",
        action="store_true",
        help="只下载到用户缓存目录，不复制进项目 models/（默认会内置到项目）",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="只检查模型是否已就绪，不执行下载",
    )
    args = parser.parse_args()

    try:
        import torch
        from demucs.pretrained import get_model
    except ImportError as exc:
        print(f"[错误] 缺少依赖：{exc}\n请先运行：pip install -r requirements.txt", file=sys.stderr)
        return 1

    hub_dir = Path(torch.hub.get_dir())
    sig_name = KNOWN_SIGS.get(args.model)

    # 1) 检查项目内置目录
    local_file = LOCAL_CKPT_DIR / sig_name if sig_name else None
    if local_file and local_file.exists():
        print(f"[就绪] 项目内置模型：{local_file}（{_fmt_size(local_file)}）")
        if args.check:
            return 0

    # 2) 检查用户缓存
    cached = _find_cached_ckpt(hub_dir, args.model)
    if args.check:
        if cached:
            print(f"[就绪] 用户缓存模型：{cached}（{_fmt_size(cached)}）")
            print("提示：运行 python scripts/download_models.py 可复制进项目实现离线内置。")
            return 0
        print(f"[缺失] 未找到 {args.model} 权重，运行本脚本（不带 --check）即可下载。")
        return 2

    # 3) 触发官方下载（get_model 内部完成下载与校验加载）
    print(f"[下载] 模型 {args.model} 来自 Meta 官方源，约 52MB，首次需要联网...")
    try:
        get_model(args.model)
    except Exception as exc:  # noqa: BLE001
        print(f"[失败] 下载/加载失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        print(
            "\n排查建议：\n"
            "  1) 网络问题：重试，或配置代理后再运行；\n"
            "  2) 手动下载：打开 demucs 模型 URL（见 docs/MODEL_DEPLOYMENT.md），\n"
            f"     把 .th 文件放入 {hub_dir / 'checkpoints'}；\n"
            "  3) 国内镜像：设置 HTTPS_PROXY 后重试。",
            file=sys.stderr,
        )
        return 1

    cached = _find_cached_ckpt(hub_dir, args.model)
    if cached is None or not cached.exists():
        print("[警告] 模型已加载，但未能在缓存目录定位权重文件，请检查 demucs 版本。")
        return 0

    print(f"[完成] 缓存文件：{cached}（{_fmt_size(cached)}，sha256:{_sha256_short(cached)}…）")

    # 4) 内置到项目（离线部署）
    if not args.cache_only:
        LOCAL_CKPT_DIR.mkdir(parents=True, exist_ok=True)
        target = LOCAL_CKPT_DIR / cached.name
        if target.resolve() != cached.resolve():
            shutil.copy2(cached, target)
        print(f"[内置] 已复制到：{target}（{_fmt_size(target)}）")
        print("       之后整个项目文件夹拷到离线电脑即可直接分轨，无需联网。")
        print("       注意：models/ 已在 .gitignore 中，权重不会被提交到 Git 仓库。")

    print("\n模型许可提示：Demucs 代码 MIT；权重许可以 Meta 官方模型卡为准，商用前请核实。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
