# ToneKit · AI 吉他分轨与效果器搭配工具

**语言 / Language / 言語：** 中文（当前） · [English](README.en.md) · [日本語](README.ja.md)

> 上传一首歌，AI 分出吉他轨，分析音色特征，结合你的**吉他品牌型号与拾音器布局**，
> 推荐一套带**信号流顺序引导**的效果器链和参数，并直接渲染试听。
>
> **全程本地运行，音频不上传。**

ToneKit 面向正在扒歌、学音色搭配的音乐人。它不声称能“100% 还原原版音色”——
真实歌曲经过录音、音箱、麦克风、母带和演奏手法的层层加工，自动识别具体效果器型号
仍是业界难题。ToneKit 的核心做法是：**分轨 → 实测原曲吉他的音色特征 →
反向拟合你效果器上该拧的参数（目标模式）→ 按设备能力裁剪 → A/B 试听 → 反馈微调**，
并把每一步“听到了什么、为什么是这个参数、为什么这么排”讲清楚。
风格模板只作为参考/可手动指定，不再是默认结论。

## 功能特性

- **AI 吉他分轨**：基于 Demucs `htdemucs_6s` 六轨模型，输出独立吉他轨（可选鼓/贝斯/人声等全部音轨），支持 NVIDIA GPU 加速，无显卡自动回退 CPU。
- **视频直接输入**：支持 MP4/MOV/MKV/AVI/WebM/FLV/TS 等视频，自动用 ffmpeg 提取 44.1kHz 立体声音轨后再分轨（ffmpeg 由 `imageio-ffmpeg` 自带，无需手动安装配置）。
- **完整吉他数据库**：收录 41 个主流品牌、136+ 型号，包括 **Fender / Squier / Gibson / Epiphone / ESP / LTD / PRS / Strandberg / Ibanez / Jackson / Charvel / Schecter / Music Man / Suhr / Mayones / Ormsby / Aristides** 等；每个型号标注拾音器布局与经典搭配音箱。
- **拾音器布局库**：`SSS / HSS / SSH / HSH / HH / SS / SH / HS / P90`，显式标注颈/中/桥位置，避免厂商命名歧义；单双线圈、P90、Filter'Tron 等类型的音色特征参与推荐。
- **效果链顺序引导（新手核心）**：内置标准信号流
  `调音器 → 哇音 → 压缩 → 推子 → 法兹/过载/失真 → 噪声门 → EQ → 箱头/箱体 → 调制 → 延迟 → 混响`，
  每个位置都有中文原因与常见例外说明，防止“瞎子摸象乱排”。
- **🎯 原曲音色反向拟合（默认主模式）**：直接提取明亮度、失真/削波、压缩动态、延迟周期、混响尾音、市电哼声等特征，**逐特征映射为效果链与参数**（失真度→驱动量、动态→压缩比/阈值、自相关→延迟时间、RT60→混响空间与湿声、明暗差→三段 EQ），输出「原曲音色画像」、拟合依据表与特征覆盖度；风格匹配（14 种模板）仅作参考，也可手动强制按风格出方案。
- **试听反馈闭环**：网页端提供「太亮/太暗、失真加重/减轻、延迟/混响增减」按钮，在当前方案上即时改参数并重新渲染，无需重新分轨。
- **诚实的能力边界**：合唱/相位/哇音等调制效果无法从混音分轨可靠识别，软件不猜测，明确标注「需手动」；AI 分轨仍带原曲箱头/空间尾音，参数方案建议用自己的干声吉他在设备上验证。
- **按真实设备适配方案（新手友好）**：内置常见综合效果器档案（**VING Flybro FB-100**、**JOYO JAM BUDDY / JAM BUDDY II**、Zoom G1Xon/G1 Four、Boss GT-1/ME-80/GX-100、NUX MG-101/MG-300、Valeton GP-100、Mooer GE150/GE200、Line 6 POD Go/HX Stomp、Joyo 等），自动处理三类现实约束：**效果块数量上限**（按优先级保核心砍装饰）、**效果互斥二选一**（如廉价机型驱动块/调制块/空间块共用，按风格决定保留谁）、**参数开放程度**（只输出设备旋钮能调的参数，其余标注“出厂默认/需编辑器调整”）。也支持 `--max-blocks` 自定义任意设备。
- **类硬件仿真效果链界面**：网页端按真实综合效果器 App 的风格渲染信号流——暗色机架、彩色描边踏板（SVG 图标+缩写）、连线箭头、DRIVE/EQ/AMP·CAB 虚线分组；**点击任意踏板**即切换下方参数面板（参数比例条、推荐理由、建议位置），纯 CSS 实现，无需 JavaScript 即可交互。
- **独立箱体模拟 CAB**：AMP（箱头前级）与 CAB（箱体/麦克风）分为两个环节，对应 FB-100 等设备的 AMP/CAB 模块；有 `irs/<amp_id>.wav` 时加载真实 IR，否则使用内置合成 4×12 箱体脉冲响应卷积。FB-100 按 8 大模块（含独立 CAB）计数，一体箱设备的 CAB 自动并入 AMP 不重复占块。
- **Guitar Pro 式 MIDI 音源**：上传 Guitar Pro 导出的 `.mid`，软件用 Karplus-Strong 物理建模合成吉他音符（采样优先：把你的单音干声按 MIDI 音符号命名（如 `45.wav`=A2）放进 `samples/` 即自动优先使用你的琴的采样），再套同一套效果链输出调制音色。
- **本地渲染试听**：基于 Spotify `pedalboard` 实时渲染效果链；支持把自备 IR 箱体采样放入 `irs/` 目录获得真实箱头+麦克风音色；无 IR 时给出算法近似并明确标注。
- **我的干声标准对照（最准的试听方式）**：可再上传自己吉他的 **DI 干声**（音频或视频，视频自动提取音轨），软件用原曲拟合出的同一套参数处理它，输出「你的吉他 + 目标效果器」的对照音色；反馈微调时干声对照会同步重渲染。若录音时效果器已开启箱体/音箱模拟，勾选"已带音箱/箱体模拟"可跳过软件 AMP/CAB 避免二次染色。注意：处理分轨得到的"原曲参考音"属于二次加工，干声对照才是在你真实吉他上的预期效果。通用干声录制教程见下文（FB-100 仅作参考示例）。
- **命令行 + 网页界面**：CLI 适合脚本化，Gradio 网页界面支持上传、品牌联动选择、设备档案选择、A/B 试听与配置 JSON 导出。

### 如何录干声（通用教程，适用于任意品牌效果器/声卡）

不同人的设备各不相同（Boss、Zoom、NUX、Line 6、Mooer、Joyo、VING 等），但录音思路
完全一致。目标是得到一段**未经驱动、压缩、调制、延迟、混响染色的干净吉他信号**，
这是在 ToneKit 里做"我的效果器会调出什么声"最准确的输入。

**第 1 步：在你的效果器上做一个「干净预设」**

- DRV / 驱动 / 失真：关闭或置 0；
- AMP / 箱头：选最干净的清音模型（Clean / Tube Preamp 之类）；
- CAB / 箱体：尽量旁路（Bypass）或选「无 IR / 直出」；若无法关闭，记住它，录音后勾选
  ToneKit 的「已带音箱/箱体模拟」；
- EQ：全部居中（0）；
- MOD / DLY / RVB：合唱、相位、延迟、混响全部关闭；
- 噪声门可保留（阈值设低），也可关闭。

**第 2 步：把吉他信号接入电脑（三选一，按你的设备决定）**

1. **效果器 USB 直连（最常见）**：用 USB 线连接电脑，大多数综合效果器自带 USB 声卡，
   在录音软件里把输入设备选为该效果器的 USB 输入通道即可；
2. **独立声卡 / 音频接口**：吉他经效果器（干净预设）的 OUT 口，或经 DI 盒接入声卡的
   乐器/线路输入；
3. **只有音箱/耳机输出的设备**：用 6.35mm 转 3.5mm 线接电脑声卡的 Line In（不建议用
   普通麦克风孔直插高阻抗吉他，音质差）；也可先用手机 OTG 录，再把文件传到电脑。

**第 3 步：用录音软件录制（Audacity / Adobe Audition / 任意 DAW）**

1. 新建工程，采样率选 **44100 Hz**（与 ToneKit 一致）；
2. 输入通道选对，开启输入监听并**戴耳机**（避免音箱回授啸叫）；
3. 先弹一个**最响的开放和弦**，把输入电平调到峰值约 **-6 dBFS**（绝不能顶到 0 爆音）；
4. 录 10–30 秒：单音旋律 + 一两个和弦，节奏随意、弹错可重录；
5. 导出为 **WAV（PCM 16/24 位，44.1kHz）**；视频格式（手机录像）也能直接上传，会自动提取音轨。

**第 4 步：在 ToneKit 中对照**

- 上传 WAV/视频到「② 我的吉他干声」；
- 若录音**已经过效果器的箱体模拟**（第 1 步 CAB 没关掉，或用了箱头模型），勾选
  「我的录音已带音箱/箱体模拟」，软件会跳过自己的 AMP/CAB，避免二次染色；
- 点渲染按钮后用「太暗/失真加重」等反馈按钮逼近目标音色。

> 为什么必须是干声？AI 分出的原曲吉他轨本身已带原曲的失真、箱头和混响尾音，再套效果链
> 属于"二次加工"；而你的干声只含吉他本身，套上推荐链才是对"你的琴 + 你的效果器"的
> 真实预测。

#### 参考示例：VING Flybro FB-100（其他品牌同理，仅菜单名不同）

- USB 连接后在多数电脑识别为 **2 进 2 出 USB 声卡**（MIDI 部分免驱）；`FX REC` 默认录
  效果链输出，所以务必先按上面第 1 步做干净预设；
- 设备上可用 GLOBAL 里的 **Input Level**（-20～+20dB）调输入电平；
- ⚠️ **Windows 声卡异常（代码 10）排查**：若设备管理器中「VING FB-100 Audio」带黄色感叹号
  （Code 10，无法启动），先用取卡针按机身复位孔重启、换数据线并直连电脑 USB 口；
  仍无效则到官网支持页 <http://www.musicving.com/?XZ/> 下载配套软件/固件（新版手册注明
  Windows 用作声卡可能需要安装驱动），或联系官网客服（电话/微信 15116105851）。
- JOYO JAM BUDDY、Boss GT-1、Zoom G1Xon、NUX MG 系列等设备操作思路完全相同，
  差异只在预设保存位置和 USB 驱动。

> 想做 GP 式采样音源：按上面方法分别录 6 根弦的空弦音（或 0–12 品单音），命名为 MIDI 音符号（`40.wav`=E2、`43.wav`=G2、`45.wav`=A2……）放入项目 `samples/` 目录即可。

## 安装

需要 **Python 3.12**（3.14 等过新版本依赖链可能不兼容）。

```powershell
# 1. 创建虚拟环境
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2a. NVIDIA 显卡（推荐，CUDA 12.1 版 PyTorch）
pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu121

# 国内网络若官方源很慢/卡死，可用阿里云镜像直接下载 wheel 后本地安装：
#   https://mirrors.aliyun.com/pytorch-wheels/cu121/
# pip install torch-2.5.1+cu121-cp312-cp312-win_amd64.whl

# 2b. 无显卡则安装 CPU 版
# pip install torch==2.5.1

# 3. 安装其余依赖（含网页界面、MIDI 与 ffmpeg）
pip install -r requirements.txt
# 国内网络可加镜像：-i https://pypi.tuna.tsinghua.edu.cn/simple
```

> 不想装 Python 也可以用项目自带的 `启动ToneKit.bat`（前提是已按上面步骤建好 `.venv`），
> 双击后自动启动网页并打开浏览器。

> 📦 **不想克隆源码？** 可在 [Releases](https://github.com/SeiaThEManTo/Guitar-ToneKit/releases)
> 下载预构建的 wheel/sdist 后 `pip install tonekit-0.0.1b1-py3-none-any.whl`
> （仍需按 `requirements.txt` 安装 torch/demucs 等依赖，模型权重按下方章节部署）。
> GitHub Packages 目前不支持 PyPI 注册表，因此 Python 包通过 Release 附件分发。

## Windows 便携版（免安装 Python）

不想配置 Python 环境，可直接在 [Releases](https://github.com/SeiaThEManTo/Guitar-ToneKit/releases)
下载 `ToneKit-0.0.1b1-windows-portable.zip`：解压后**双击「启动ToneKit.bat」**即可，
内置 Python 运行时、CPU 版依赖和 Demucs 模型（约 1.5–2GB 解压体积）。

- 要求 Windows 10/11 64 位；若提示缺少 `VCRUNTIME140.dll`，安装微软
  [VC++ 2015-2022 x64 运行库](https://aka.ms/vs/17/release/vc_redist.x64.exe)；
- 便携版为 CPU 推理（无 NVIDIA 显卡也能用，90 秒音频可能需数分钟）；
- 自行构建便携版：`powershell -ExecutionPolicy Bypass -File portable\build_portable.ps1`
  （国内可加 `-PipIndex https://pypi.tuna.tsinghua.edu.cn/simple
  -TorchIndex https://mirrors.aliyun.com/pytorch-wheels/cpu`；有 N 卡可加 `-Cuda`）。

## 模型部署（重要）

分轨功能需要 Demucs 模型权重（默认 `htdemucs_6s`，约 **52.4MB**）。**首次分轨时会
自动从 Meta 官方源下载**到用户缓存目录；国内网络或离线环境建议先用一键脚本显式部署：

```powershell
python scripts/download_models.py          # 下载并内置到项目 models/（之后可离线拷贝使用）
python scripts/download_models.py --check  # 检查模型是否就绪
```

完整教程（手动部署、`TORCH_HOME`、离线拷贝、CUDA/CPU、ffmpeg、权重许可）见
**[docs/MODEL_DEPLOYMENT.md](docs/MODEL_DEPLOYMENT.md)**（中/英/日三语）。
模型权重不随本仓库分发（`models/` 已被 gitignore），许可以 Meta 官方模型卡为准。

## 使用

### 一键流程（推荐）

```powershell
# 分轨 → 分析 → 推荐 → 渲染
python -m tonekit run "我的歌.mp3" -o output --brand ltd --model ec1000

# 指定拾音器布局与风格
python -m tonekit run "song.wav" --brand fender --model stratocaster --pickup SSS --style blues
```

输出目录包含：

- `*.guitar.wav`：AI 分离出的吉他轨
- `recommendation.json`：完整推荐（顺序、参数、理由、特征）
- `*.tonekit.wav`：套用推荐效果链后的音频

### 分步命令

```powershell
python -m tonekit brands        # 查看全部品牌型号
python -m tonekit pickups       # 查看拾音器布局
python -m tonekit styles        # 查看风格模板
python -m tonekit hardware      # 查看设备能力档案

# 按你的综合效果器适配（块数/互斥/参数）
python -m tonekit run song.mp3 --brand esp --model ec1000 --hardware boss_me80
python -m tonekit recommend guitar.wav --hardware generic_multi --max-blocks 4

python -m tonekit separate song.mp3 -o output           # 仅分轨
python -m tonekit analyze output/song.guitar.wav        # 分析音色特征
python -m tonekit recommend output/song.guitar.wav --brand prs --model custom24
python -m tonekit render output/song.guitar.wav --recommendation output/recommendation.json -o out.wav
```

### 网页界面

```powershell
python webapp/app.py
# 浏览器打开 http://127.0.0.1:7860
```

## 效果链为什么是这个顺序

| 顺序 | 环节 | 为什么 |
|---|---|---|
| 1 | 调音器 | 必须在最前，否则效果尾音会干扰调音 |
| 2 | 哇音/移调 | 放在失真前，滤波扫频才会被增益染色 |
| 3 | 压缩 | 统一力度、延长延音，并推动后续失真 |
| 4 | 推子 | 干净增益推动箱头，提升独奏音量 |
| 5 | 法兹 → 过载 → 失真 | 法兹对前端信号敏感，通常放过载前 |
| 6 | 噪声门 | 高增益下收紧失真噪底 |
| 7 | EQ | 箱头前塑造进箱音色，或进效果回路做混音调整 |
| 8 | 箱头/箱体 | 音色核心；无箱体的箱头模拟会刺耳 |
| 9 | 合唱/相位/镶边/颤音 | 调制类放箱头后更干净 |
| 10 | 延迟 | 先有清晰回声，再叠混响 |
| 11 | 混响 | 通常收尾，模拟空间 |

常见例外（压缩放失真后、门放失真前、调制进效果回路等）会在推荐结果的 `warnings`
与每条效果的 `tip` 中说明——顺序是主流经验，不是教条。

## 项目结构

```
tonekit/
├── tonekit/
│   ├── separation.py    # Demucs 分轨（全时长、44.1kHz 立体声契约）
│   ├── media.py         # 视频/音频输入探测与 ffmpeg 音轨提取
│   ├── features.py      # 音色特征提取（亮度/失真/压缩/延迟/混响/哼声）
│   ├── guitar_db.py     # 品牌型号与拾音器数据库
│   ├── recommend.py     # 目标音色反向拟合引擎 + 风格模板 + 反馈微调
│   ├── hardware.py      # 设备能力适配（块数/互斥/参数裁剪）
│   ├── chain_order.py   # 效果链顺序规则与引导文案
│   ├── chain.py         # pedalboard 渲染 + 合成/真实 IR 箱体
│   ├── chain_visual.py  # 仿真踏板链与音色画像 HTML 组件
│   ├── midi_synth.py    # MIDI → Karplus-Strong/采样音源
│   ├── cli.py           # 命令行
│   └── data/
│       ├── guitars.yaml  # 品牌型号库（可直接 PR 扩充）
│       ├── pickups.yaml  # 拾音器布局与特征
│       ├── styles.yaml   # 音箱库与风格效果链模板
│       └── hardware.yaml # 综合效果器能力档案（可按说明书校正）
├── webapp/app.py        # Gradio 界面
├── scripts/
│   └── download_models.py # 模型一键下载/内置（离线部署）
├── docs/
│   └── MODEL_DEPLOYMENT.md # 模型部署教程（中/英/日）
├── examples/            # 示例 MIDI
├── models/              # 模型权重（脚本生成，不入库）
├── irs/                 # 自备 IR（不入库）
├── samples/             # 自备吉他采样（不入库，命名见上文）
├── tests/
└── 启动ToneKit.bat       # Windows 双击启动
```

## 音频格式说明

- 分轨与渲染统一为 **44.1kHz 立体声 float32**，长音频由 Demucs 内部分段处理，不截断。
- 推荐引擎使用启发式特征，**不是效果器型号识别**；参数为起始值，请用耳朵微调。
- 检测到的“延迟时间”可能是歌曲节奏周期，可信度低时会自动回退到风格默认值并提示。

## 版权与合规（重要）

- ToneKit 仅供**个人学习、扒歌练习与研究**使用。请尊重音乐人的著作权，不要将分离/处理后的
  他人作品用于公开传播、商用或任何侵权用途。
- 本仓库**不包含、也不授权任何商业插件、箱体 IR 采样或吉他采样**。`irs/` 与 `samples/`
  目录请只放入你拥有授权、CC0 或自行录制的素材；商业音箱模拟插件（Neural DSP 等）需自行
  购买授权后在 DAW 中使用。
- Demucs 模型权重由 Facebook Research 发布，遵循其各自许可，首次运行时从官方渠道下载；
  本工具生成的音频（含分轨与处理结果）默认仅供个人学习，请勿公开传播或商用。
- 仓库中的示例 MIDI 仅为演示用原创简单 riff，可自由用于学习。

## 反馈与支持

你的真实听感反馈是改进算法的关键。遇到分轨串音、音色偏差、设备档案有误、便携版/模型
下载问题，或希望收录新品牌型号，欢迎通过以下渠道反馈：

- **GitHub Issues（推荐，可附音频与截图）**：
  <https://github.com/SeiaThEManTo/Guitar-ToneKit/issues>
- **邮箱（中文）**：[351137462@qq.com](mailto:351137462@qq.com)
- **Email（English / 日本語）**：[ut100528@gmail.com](mailto:ut100528@gmail.com)

反馈时建议附上：软件版本号、Windows 版本、效果器型号、原曲/干声文件，以及页面可下载的
`recommendation.json`。音频仅用于改进算法，不会被公开或上传。

## 贡献

品牌库和风格模板都是 YAML，补充一个型号只需在 `tonekit/data/guitars.yaml` 增加一条：

```yaml
- {id: my-model, name: My Model, pickup: HSH, amp: mesa_rectifier,
   tags: [metal], note: 一句话特点}
```

欢迎提交：新品牌/型号、风格模板与参数修正、特征算法改进、界面翻译、测试音频。
提交前请运行 `python tests/test_smoke.py`。

## 路线图

- [x] Demucs 六轨分轨
- [x] 品牌/拾音器数据库与顺序引导
- [x] 特征分析 + 规则推荐 + pedalboard 渲染
- [x] Gradio 界面
- [ ] 更强分轨模型（BS-RoFormer / MelBand RoFormer）可选后端
- [ ] 和弦/六线谱识别（扒歌延伸）
- [ ] 用户反馈驱动的参数权重自学习
- [ ] NAM 神经网络箱头模型与 IR 管理
- [ ] Windows 便携版打包

## License

[MIT](LICENSE)
