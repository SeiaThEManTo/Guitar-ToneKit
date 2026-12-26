# 模型部署指南 / Model Deployment Guide / モデル配置ガイド

本页提供 **中文 / English / 日本語** 三语说明，介绍 AI 分轨模型（Demucs）的下载、
离线部署、显卡与 ffmpeg 依赖。

This page is available in **中文 / English / 日本語**. It explains how the AI
stem-separation model (Demucs) is downloaded, how to deploy it offline, and the
GPU/ffmpeg requirements.

このページは **中文 / English / 日本語** で記載しています。AI 分離モデル
（Demucs）のダウンロード、オフライン配置、GPU / ffmpeg 要件について説明します。

---

# 中文

## 1. 需要哪些模型？

| 模型 | 大小（约） | 输出音轨 | 默认 |
|---|---|---|---|
| `htdemucs_6s` | 52.4 MB | 鼓 / 贝斯 / 其他 / 人声 / **吉他** / 钢琴（6 轨） | ✅ 默认 |
| `htdemucs` | 52 MB 左右 | 鼓 / 贝斯 / 其他 / 人声（吉他混入 other） | 可选 |
| `htdemucs_ft` | 约 170 MB（4 个微调模型） | 同上 4 轨，质量更高、速度更慢 | 可选 |

本项目只在**分轨**阶段使用该模型；音色分析、效果器推荐、MIDI 合成均不需要模型。
模型文件由 Meta（Facebook Research）发布，托管在 `dl.fbaipublicfiles.com`。

## 2. 方式一：首次运行自动下载（最简单）

安装依赖后，第一次执行分轨（网页点「开始分析」并勾选 AI 分轨，或 CLI
`python -m tonekit run 歌曲.mp3`）时，Demucs 会自动把权重下载到：

- Windows：`%USERPROFILE%\.cache\torch\hub\checkpoints\`
  （本机实际文件：`5c90dfd2-34c22ccb.th`，52.4 MB）
- macOS / Linux：`~/.cache/torch/hub/checkpoints/`

下载完成后再次运行会直接读取本地缓存，无需联网。

## 3. 方式二：一键脚本显式下载并内置到项目（推荐，可离线/可拷贝）

```powershell
# 先激活虚拟环境
.\.venv\Scripts\Activate.ps1

# 下载默认六轨模型，并自动复制到项目内 models\hub\checkpoints\
python scripts\download_models.py

# 只检查是否已就绪（不下载）
python scripts\download_models.py --check

# 只下载到用户缓存，不复制进项目
python scripts\download_models.py --cache-only
```

脚本成功后，项目结构为：

```
Guitar-ToneKit\
└── models\
    └── hub\
        └── checkpoints\
            └── 5c90dfd2-34c22ccb.th
```

程序启动分轨时会**优先检测项目内的 `models\` 目录**（自动设置 `TORCH_HOME`），
命中则完全离线运行。把整个项目文件夹（含 `models\`）拷到另一台电脑即可直接使用，
无需再次下载。`models/` 已在 `.gitignore` 中，权重**不会**被提交到 GitHub。

## 4. 方式三：手动部署（企业内网 / 完全离线）

1. 在一台能联网的电脑上运行 `python scripts\download_models.py`；
2. 从 `%USERPROFILE%\.cache\torch\hub\checkpoints\`（或项目 `models\hub\checkpoints\`）
   复制 `.th` 文件；
3. 放到离线电脑的以下任一位置：
   - 用户缓存：`%USERPROFILE%\.cache\torch\hub\checkpoints\`（Windows）；
   - 或任意目录，并设置环境变量后再启动程序：

     ```powershell
     # PowerShell 临时设置（仅当前窗口）
     $env:TORCH_HOME = "D:\tonekit_models"
     # 目录结构需为：D:\tonekit_models\hub\checkpoints\*.th
     ```

注意：`TORCH_HOME` 指向的目录下必须有 `hub\checkpoints\` 子目录，这是 PyTorch Hub
的固定约定。

## 5. 国内网络下载慢 / 失败

- 可先配置代理再运行脚本：`$env:HTTPS_PROXY = "http://127.0.0.1:7890"`（换成你的代理端口）；
- 或用方式三在其他机器下载后拷贝；
- 模型源为 Meta 官方 CDN，暂无官方国内镜像；脚本只访问该源，不经过任何第三方。

## 6. 显卡（GPU）与 CPU

- 程序自动检测：有 NVIDIA GPU 且安装 CUDA 版 PyTorch 时使用 `cuda`，否则回退 CPU；
- 分轨速度参考：GTX 1660 SUPER（6GB）处理 90 秒音频约 10–30 秒；纯 CPU 可能需要数分钟；
- 如需 CUDA 加速，建议安装与显卡驱动匹配的 PyTorch（示例为 CUDA 12.1）：

  ```powershell
  pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu121
  ```

  国内可配合镜像使用；安装后 `python -c "import torch; print(torch.cuda.is_available())"`
  应输出 `True`。

## 7. ffmpeg（视频音轨提取）

本项目通过 `imageio-ffmpeg` 依赖**自动携带 ffmpeg 可执行文件**，无需单独安装；
若系统 PATH 中已有 ffmpeg，程序会优先使用系统版本。检测路径：

```powershell
python -c "from tonekit.media import find_ffmpeg; print(find_ffmpeg())"
```

## 8. 许可与合规

- Demucs **代码**（facebookresearch/demucs）为 MIT 许可；
- **模型权重**由 Meta 发布，其使用许可以官方仓库/模型卡为准（部分 Meta 音频模型
  采用 CC-BY-NC 4.0，即禁止商业用途）。本项目不随仓库分发权重，请在商用前自行核实
  官方条款；
- 你输入的歌曲/视频仅在本机处理，不会上传；分轨产物与你自己的录音版权归你所有，
  请确保使用方式符合当地版权法。

## 9. 部署验证清单

```powershell
python scripts\download_models.py --check          # 模型就绪检查
python -m tonekit hardware                         # 设备档案可加载
python -m tonekit separate 你的歌曲.mp3 --out out  # 真实分轨验证（视频也可）
```

---

# English

## 1. Which models are needed?

| Model | Size (approx.) | Stems | Default |
|---|---|---|---|
| `htdemucs_6s` | 52.4 MB | drums / bass / other / vocals / **guitar** / piano (6 stems) | ✅ yes |
| `htdemucs` | ~52 MB | drums / bass / other / vocals (guitar inside `other`) | optional |
| `htdemucs_ft` | ~170 MB (4 fine-tuned) | same 4 stems, higher quality, slower | optional |

The model is used **only** for stem separation. Timbre analysis, effect-chain
recommendation and MIDI synthesis need no model. Weights are published by
Meta (Facebook Research) and hosted on `dl.fbaipublicfiles.com`.

## 2. Option A — Automatic download on first run

On the first separation run (click "Analyze" with AI separation enabled in the
web UI, or use `python -m tonekit run song.mp3`), Demucs downloads the weights to:

- Windows: `%USERPROFILE%\.cache\torch\hub\checkpoints\`
  (this machine: `5c90dfd2-34c22ccb.th`, 52.4 MB)
- macOS / Linux: `~/.cache/torch/hub/checkpoints/`

Later runs read the local cache and work offline.

## 3. Option B — Explicit script that bundles the model into the project (recommended)

```powershell
.\.venv\Scripts\Activate.ps1
python scripts\download_models.py                 # download + copy into .\models
python scripts\download_models.py --check         # readiness check only
python scripts\download_models.py --cache-only   # user cache only, do not copy
```

The project then contains `models\hub\checkpoints\<sig>.th`. The program detects
this directory automatically (it sets `TORCH_HOME`) and runs fully offline. Copy the
whole project folder (including `models\`) to another computer and separation works
with no download. `models/` is git-ignored: weights are **not** committed.

## 4. Option C — Manual / air-gapped deployment

1. On a connected machine run `python scripts\download_models.py`;
2. Copy the `.th` file from `%USERPROFILE%\.cache\torch\hub\checkpoints\`
   (or `models\hub\checkpoints\`) to the offline machine;
3. Put it into the same user-cache path, or set `TORCH_HOME` so that
   `%TORCH_HOME%\hub\checkpoints\*.th` exists:

   ```powershell
   $env:TORCH_HOME = "D:\tonekit_models"   # structure: <dir>\hub\checkpoints\*.th
   ```

## 5. Slow download in China / restricted networks

Configure a proxy before running the script, e.g.
`$env:HTTPS_PROXY = "http://127.0.0.1:7890"`. Alternatively download on another
machine and copy the file as in Option C. There is no official China mirror; the
script only contacts the official Meta CDN.

## 6. GPU / CPU

NVIDIA GPU + CUDA PyTorch is detected automatically; otherwise CPU is used.
Rough speed on GTX 1660 SUPER (6 GB): 10–30 s for 90 s of audio; CPU may take
minutes. To install a CUDA build (example: CUDA 12.1):

```powershell
pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu121
python -c "import torch; print(torch.cuda.is_available())"   # must print True
```

## 7. ffmpeg (video audio extraction)

`imageio-ffmpeg` bundles an ffmpeg binary, so no separate installation is needed.
A system ffmpeg on PATH takes priority. Check with:

```powershell
python -c "from tonekit.media import find_ffmpeg; print(find_ffmpeg())"
```

## 8. Licensing & compliance

- The Demucs **code** is MIT licensed;
- **Weights** are released by Meta under the terms on the official repository/model
  card (some Meta audio models use CC-BY-NC 4.0, i.e. non-commercial). This project
  does not redistribute weights; verify the terms before commercial use;
- Your audio stays on your machine and is never uploaded. Ensure your usage complies
  with local copyright law.

## 9. Verification

```powershell
python scripts\download_models.py --check
python -m tonekit separate song.mp3 --out out
```

---

# 日本語

## 1. 必要なモデル

| モデル | サイズ(目安) | 出力トラック | 既定 |
|---|---|---|---|
| `htdemucs_6s` | 52.4 MB | ドラム / ベース / その他 / ボーカル / **ギター** / ピアノ（6 トラック） | ✅ |
| `htdemucs` | 約52 MB | 4 トラック（ギターは other に含まれる） | 任意 |
| `htdemucs_ft` | 約170 MB | 4 トラック高精度版、低速 | 任意 |

モデルは**音源分離**でのみ使用します。音色分析・エフェクター推薦・MIDI 合成には
不要です。重みは Meta（Facebook Research）が `dl.fbaipublicfiles.com` で公開しています。

## 2. 方法 A：初回実行時の自動ダウンロード

初回の分離実行時（Web UI で AI 分離をオン、または
`python -m tonekit run 曲.mp3`）に、Demucs が自動で以下へ保存します。

- Windows：`%USERPROFILE%\.cache\torch\hub\checkpoints\`
  （実機ファイル：`5c90dfd2-34c22ccb.th`、52.4 MB）
- macOS / Linux：`~/.cache/torch/hub/checkpoints/`

以降はローカルキャッシュを使うためオフラインで動作します。

## 3. 方法 B：スクリプトでプロジェクトに同梱（推奨・オフライン対応）

```powershell
.\.venv\Scripts\Activate.ps1
python scripts\download_models.py                 # ダウンロードして models\ にコピー
python scripts\download_models.py --check         # 配置確認のみ
python scripts\download_models.py --cache-only    # ユーザーキャッシュのみ
```

`models\hub\checkpoints\` に配置され、プログラムが自動検出（`TORCH_HOME` を設定）
して完全オフラインで動作します。`models\` を含むプロジェクトフォルダを別 PC に
コピーすれば再ダウンロード不要です。`models/` は `.gitignore` 対象で、重みは
GitHub にコミットされません。

## 4. 方法 C：手動配置（社内ネットワーク / 完全オフライン）

1. ネット接続 PC で `python scripts\download_models.py` を実行；
2. `.th` ファイルを `%USERPROFILE%\.cache\torch\hub\checkpoints\` または
   `models\hub\checkpoints\` からコピー；
3. オフライン PC の同じキャッシュ位置、または `TORCH_HOME` 配下の
   `hub\checkpoints\` に配置：

   ```powershell
   $env:TORCH_HOME = "D:\tonekit_models"   # 構造: <dir>\hub\checkpoints\*.th
   ```

## 5. 中国国内などダウンロードが遅い場合

プロキシを設定してください（例：`$env:HTTPS_PROXY = "http://127.0.0.1:7890"`）。
方法 C で別 PC からコピーすることもできます。公式ミラーはなく、スクリプトは
Meta 公式 CDN のみに接続します。

## 6. GPU / CPU

NVIDIA GPU と CUDA 版 PyTorch が自動検出され、なければ CPU にフォールバックします。
GTX 1660 SUPER（6GB）では 90 秒の音源で約 10–30 秒、CPU では数分かかる場合が
あります。CUDA 版（CUDA 12.1 の例）：

```powershell
pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu121
python -c "import torch; print(torch.cuda.is_available())"   # True が表示されれば成功
```

## 7. ffmpeg（動画の音声抽出）

`imageio-ffmpeg` が ffmpeg バイナリを同梱するため、別途インストールは不要です。
PATH 上のシステム ffmpeg が優先されます。

```powershell
python -c "from tonekit.media import find_ffmpeg; print(find_ffmpeg())"
```

## 8. ライセンスと規約

- Demucs の**コード**は MIT ライセンス；
- **モデル重み**は Meta が公式リポジトリ / モデルカードの条件で公開
  （CC-BY-NC 4.0 等、商用利用禁止の場合あり）。本プロジェクトは重みを再配布
  しません。商用利用前に必ず規約を確認してください；
- 音声はローカルで処理されアップロードされません。著作権法を遵守してご利用ください。

## 9. 確認

```powershell
python scripts\download_models.py --check
python -m tonekit separate song.mp3 --out out
```
