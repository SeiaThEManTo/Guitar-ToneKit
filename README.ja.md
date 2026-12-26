# ToneKit · AI ギター分離・エフェクター設定支援ツール

**Language / 言語：** [中文](README.md) · [English](README.en.md) · 日本語（現在）

> 曲をアップロードすると、AI がギタートラックを分離し、音色の特徴を分析。
> あなたの**ギターのブランド・モデルとピックアップ構成**に合わせて、
> **信号フローの順序ガイド付き**エフェクターチェーンと具体的な設定値を提案し、
> その場でレンダリングして A/B 試聴できます。
>
> **すべてローカルで動作し、音声はアップロードされません。**

ToneKit は耳コピや音色作りを学ぶミュージシャンのためのツールです。「原版の音色を
100% 再現」するとは主張しません。実際のレコードは録音・アンプ・キャビネット・
マイク・マスタリング・演奏のすべてが重なっており、ミックスから具体的なエフェクター
機種を自動特定することは依然として難題だからです。ToneKit の核心は次の流れです。

**分離 → 原曲ギターの音色特徴を実測 → あなたのマルチエフェクターのノブ値を逆算 →
機器の制約で調整 → A/B 試聴 → フィードバックで微調整**。「何を聞き取り、なぜその値か、
なぜその順番か」を各ステップで説明します。ジャンルテンプレートは参考・手動指定のみで、
既定の答えではありません。

## 機能

- **AI ギター分離** — Demucs `htdemucs_6s` の 6 トラックモデルで独立ギタートラックを
  出力（他のトラックも選択可）。NVIDIA GPU を加速し、非搭載時は自動で CPU に切り替え。
- **動画入力対応** — MP4/MOV/MKV/AVI/WebM/FLV/TS を受け付け、ffmpeg
  （`imageio-ffmpeg` が同梱）で 44.1kHz ステレオ音声を自動抽出してから分離。
- **ギターデータベース** — 41 ブランド・136 モデル以上。**Fender / Squier / Gibson /
  Epiphone / ESP / LTD / PRS / Strandberg / Ibanez / Jackson / Charvel / Schecter /
  Music Man / Suhr / Mayones / Ormsby / Aristides** など。各モデルにピックアップ構成と
  相性の良いアンプを記載。
- **ピックアップ構成** — `SSS / HSS / SSH / HSH / HH / SS / SH / HS / P90`。
  ネック/ミドル/ブリッジ位置を明示し、メーカー固有の呼び方の曖昧さを回避。
  シングル/ハム/P90/Filter'Tron の特性も推薦に反映。
- **チェーン順序ガイド（初心者の核心）** — 標準信号フロー
  `チューナー → ワウ → コンプ → ブースト → ファズ/OD/ディストーション → ノイズゲート →
  EQ → アンプ/キャビ → モジュレーション → ディレイ → リバーブ`。各位置に日本語の
  理由と例外例を表示し、「闇雲に並べる」を防ぎます。
- **🎯 原曲音色の逆フィッティング（既定モード）** — 明るさ、歪み/クリップ、圧縮の
  ダイナミクス、ディレイ周期、リバーブ残響、商用電源ハムを抽出し、特徴ごとに
  エフェクトとパラメータへ直接マッピング（歪み→ドライブ量、ダイナミクス→比率/閾値、
  自己相関→ディレイ時間、RT60→空間/ウェット、音の傾き→3バンド EQ）。「音色プロファイル」
  「根拠表」「カバー率」を出力。ジャンル一致（14 テンプレート）は参考のみ。
- **試聴フィードバック** — Web UI の「暗い/明るい、歪みを増/減、ディレイ/リバーブを
  増減」ボタンで、分離し直さずにその場で再レンダリング。
- **正直な限界** — コーラス/フェイザー/ワウはミックスから確実に特定できないため推測
  せず「手動」と明示。分離トラックには原曲のアンプ・空間の尾音が残るため、最終確認は
  自分の DI 音声で行うことを推奨。
- **実機に合わせた適応** — **VING Flybro FB-100**、**JOYO JAM BUDDY / JAM BUDDY II**、
  Zoom G1Xon/G1 Four、Boss GT-1/ME-80/GX-100、NUX MG-101/MG-300、Valeton GP-100、
  Mooer GE150/GE200、Line 6 POD Go/HX Stomp などのプロファイルを内蔵。3 つの現実制約を
  処理：**ブロック数上限**（重要ブロックを優先保持）、**排他ブロック**（廉価機では
  ドライブ/モジュ/空間が共用されるため、ジャンルで残す側を決定）、**パラメータ制限**
  （実際にノブがある値だけ出力し、他は「工場出荷/エディタ必要」と表示）。
  任意機器は `--max-blocks` で指定可能。
- **実機風ペダル UI** — 実際のマルチエフェクターアプリ風のラック表示：暗い筐体、
  色付きペダル（SVG アイコン＋略称）、接続矢印、DRIVE/EQ/AMP·CAB の破線グループ。
  **ペダルをクリック**すると下にパラメータパネル（値バー、理由、推奨位置）が切り替わる、
  JavaScript 不要の純 CSS 実装。
- **独立 CAB 段** — AMP（プリアンプ）と CAB（キャビネット/マイク）を分離。FB-100 の
  AMP/CAB 構成に対応。`irs/<amp_id>.wav` があれば実 IR を畳み込み、なければ内蔵の
  合成 4×12 インパルス応答を使用。一体型アンプでは CAB を AMP に統合して二重カウント
  しません。
- **Guitar Pro 風 MIDI 音源** — Guitar Pro から書き出した `.mid` をアップロードすると、
  Karplus-Strong 物理モデルでギター音を合成（`samples/` に MIDI 音番号名の単音
  （`45.wav`=A2 など）を置けばそのサンプルを優先・ピッチ変更）し、同じチェーンを適用。
- **ローカルレンダリング** — Spotify `pedalboard`。`irs/` に実キャビ IR を置けば
  リアルなアンプ＋マイク音色。無い場合はアルゴリズム近似と明記。
- **自分の DI ドライ音声での標準比較（最も正確）** — ギターのドライな DI 音声
  （音声/動画、動画は自動抽出）をアップロードすると、原曲フィッティングした同一
  パラメータを適用し、「あなたのギター × 目標機材」の参照音を生成。フィードバック
  微調整にも連動して再レンダリング。録音時に機器のキャビ/アンプシミュレーションを
  使った場合は「アンプ/キャビ含む」にチェックしてソフト AMP/CAB を省略し、二重染色を
  回避。分離トラックへの処理は二次加工なので、DI 参照が実機での期待値に最も近いです。
  汎用の録音手順を下に掲載（FB-100 は参考例のみ）。
- **CLI ＋ Web UI** — スクリプト可能なコマンドラインと、アップロード・ブランド連動・
  機器選択・A/B 試聴・JSON エクスポート付き Gradio 画面。

### ドライ音声の録音方法（どのマルチエフェクター/オーディオインターフェースにも共通）

Boss、Zoom、NUX、Line 6、Mooer、Joyo、VING など機材は様々ですが、手順は同じです。
目標は、**ドライブ・コンプ・モジュレーション・ディレイ・リバーブで色付けされていない
クリーンなギター信号**。これが「自分の機材がどんな音になるか」を予測する最も正確な
入力です。

**ステップ 1：エフェクターに「クリーンプリセット」を作る**

- DRV / ドライブ / 歪み：オフまたは 0；
- AMP：最もクリーンな Clean / Tube Preamp 系モデル；
- CAB：可能ならバイパス / IR なし / ダイレクト出力。切れない場合はその旨を覚えて
  ToneKit で「アンプ/キャビ含む」をチェック；
- EQ：すべてセンター（0）；
- MOD / DLY / RVB：コーラス・フェイザー・ディレイ・リバーブをすべてオフ；
- ノイズゲートは低閾値で残してもオフでも可。

**ステップ 2：ギター信号を PC に接続（いずれか）**

1. **USB 直結（最も一般的）**：USB で接続。多くのマルチエフェクターは USB オーディオ
   インターフェースを内蔵するので、録音ソフトの入力にその USB チャンネルを選択；
2. **単体オーディオインターフェース**：エフェクターの OUT（クリーンプリセット）または
   DI ボックスからインターフェースの楽器/ライン入力へ；
3. **スピーカー/ヘッドホン出力しかない場合**：6.35mm→3.5mm ケーブルで PC の Line In へ
   （高インピーダンスのギターをマイク入力に直挿しするのは避ける）。スマホ OTG で録音して
   後で転送する方法も可。

**ステップ 3：録音ソフトで録る（Audacity / Adobe Audition / 任意の DAW）**

1. プロジェクトのサンプルレートを **44100Hz** に（ToneKit と一致）；
2. 正しい入力を選び、入力モニターをオンにして**ヘッドホンを着用**（ハウリング防止）；
3. 最も大きい開放コードを弾き、入力ピークを **−6dBFS** 付近に調整（0 にしない）；
4. 10–30 秒：単音フレーズ＋コードを1、2個。失敗したら録り直して OK；
5. **WAV（PCM 16/24bit、44.1kHz）** で書き出し。スマホ動画も自動抽出されます。

**ステップ 4：ToneKit で比較**

- WAV/動画を「② 私のギタードライ音声」にアップロード；
- 録音時に機器のキャビ/アンプシミュレーションを通した場合（ステップ1で CAB を
  残した等）は「アンプ/キャビ含む」をチェックし、ソフト AMP/CAB を省略；
- レンダリング後、「暗い/明るい・歪み増減」ボタンで目標に近づけます。

> なぜドライでなければならないか：AI 分離トラックには原曲の歪み・アンプ・リバーブ尾音が
> 既に含まれるため、そこへの処理は二次加工です。ドライ DI だけが「あなたのギター＋
> あなたの機材」の現実的な予測になります。

#### 参考例：VING Flybro FB-100（他ブランドも同じ。メニュー名の違いのみ）

- USB 接続で多くの PC 上 **2 イン/2 アウトインターフェース**として認識（MIDI は
  ドライバ不要）。`FX REC` はチェーン出力を録音するため、ステップ1のクリーン
  プリセットが必須；
- GLOBAL の **Input Level**（−20～+20dB）で入力調整；
- ⚠️ **Windows の Code 10 音声エラー**：デバイスマネージャで「VING FB-100 Audio」に
  黄色警告が出る場合、リセット穴で再起動し、ケーブル交換・PC 直結を試行。改善しなければ
  公式 <http://www.musicving.com/?XZ/> で専用ソフト/ファームウェアを入手（新版マニュアル
  では Windows でのサウンドカード使用にドライバが必要と明記）、またはサポート
  （電話/WeChat 15116105851）へ。
- JOYO JAM BUDDY、Boss GT-1、Zoom G1Xon、NUX MG シリーズなども手順は全く同じで、
  プリセット保存位置と USB ドライバのみ異なります。

> GP 風サンプル音源：6 弦の開放弦（または 0–12 フレット）を録音し、MIDI 音番号
> （`40.wav`=E2、`43.wav`=G2、`45.wav`=A2…）で `samples/` に配置します。

## インストール

**Python 3.12** を推奨（3.14 など新しすぎる版は依存関係が壊れる可能性）。

```powershell
# 1. 仮想環境
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2a. NVIDIA GPU（推奨・CUDA 12.1 の PyTorch）
pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu121
# 中国国内で公式が遅い場合のミラー wheel:
# https://mirrors.aliyun.com/pytorch-wheels/cu121/

# 2b. GPU なし（CPU 版）
# pip install torch==2.5.1

# 3. その他の依存（Web UI・MIDI・ffmpeg）
pip install -r requirements.txt
# ミラー例: -i https://pypi.tuna.tsinghua.edu.cn/simple
```

> Python を使わず起動したい場合は `启动ToneKit.bat`（事前に `.venv` 作成が必要）を
> ダブルクリックすると Web 画面が自動で開きます。

> 📦 **ソースを clone せず使う場合**：[Releases](https://github.com/SeiaThEManTo/Guitar-ToneKit/releases)
> からビルド済み wheel/sdist をダウンロードし `pip install tonekit-0.0.1b1-py3-none-any.whl`
> （torch/demucs 等の依存は `requirements.txt` から別途必要。モデル重みは下記手順で配置）。
> GitHub Packages は PyPI レジストリを提供していないため、Python パッケージは
> Release 添付ファイルで配布されます。

## Windows ポータブル版（Python 不要）

[Releases](https://github.com/SeiaThEManTo/Guitar-ToneKit/releases) から
`ToneKit-0.0.1b1-windows-portable.zip` をダウンロードし、展開して
**「启动ToneKit.bat」をダブルクリック**するだけです。Python ランタイム・CPU 依存・
Demucs モデルを同梱（展開後 約1.5–2GB）。

- Windows 10/11 64bit が必要。`VCRUNTIME140.dll` が無い場合は
  [VC++ 2015-2022 x64 ランタイム](https://aka.ms/vs/17/release/vc_redist.x64.exe) を導入；
- NVIDIA GPU なしでも CPU 推論で動作（90 秒の音源で数分かかる場合あり）；
- 自分でビルド：`powershell -ExecutionPolicy Bypass -File portable\build_portable.ps1`
  （`-Cuda` で CUDA 版も可）。

## モデル配置（重要）

分離には Demucs の重み（既定 `htdemucs_6s`、約 **52.4MB**）が必要です。初回分離時に
Meta 公式ソースから自動ダウンロードされます。ネットワークが遅い場合やオフライン環境では
専用スクリプトで明示的に配置できます。

```powershell
python scripts/download_models.py          # ダウンロードして models\ に内蔵（オフラインコピー可能）
python scripts/download_models.py --check  # 配置確認
```

手動配置・`TORCH_HOME`・オフライン移行・CUDA/CPU・ffmpeg・重みライセンスの完全な
手順は **[docs/MODEL_DEPLOYMENT.md](docs/MODEL_DEPLOYMENT.md)**（中/英/日）を参照。
重みは `.gitignore` 対象で本リポジトリに含まれず、ライセンスは Meta の公式モデルカードに
従います。

## 使い方

### ワンコマンド（推奨）

```powershell
# 分離 → 分析 → 推薦 → レンダリング
python -m tonekit run "my_song.mp3" -o output --brand ltd --model ec1000

# ピックアップとジャンルを指定
python -m tonekit run "song.wav" --brand fender --model stratocaster --pickup SSS --style blues
```

出力：`*.guitar.wav`（分離ギター）、`recommendation.json`（順序・設定・理由・特徴）、
`*.tonekit.wav`（チェーン適用後）。

### コマンド別

```powershell
python -m tonekit brands
python -m tonekit pickups
python -m tonekit styles
python -m tonekit hardware

# 実機に合わせる（ブロック数/排他/パラメータ）
python -m tonekit run song.mp3 --brand esp --model ec1000 --hardware boss_me80
python -m tonekit recommend guitar.wav --hardware generic_multi --max-blocks 4

python -m tonekit separate song.mp3 -o output
python -m tonekit analyze output/song.guitar.wav
python -m tonekit recommend output/song.guitar.wav --brand prs --model custom24
python -m tonekit render output/song.guitar.wav --recommendation output/recommendation.json -o out.wav
```

### Web UI

```powershell
python webapp/app.py
# http://127.0.0.1:7860 を開く
```

## なぜこの順番か

| # | 段 | 理由 |
|---|---|---|
| 1 | チューナー | 最先。効果音の尾がチューニングを狂わせるのを防ぐ |
| 2 | ワウ/ピッチ | 歪みの前。フィルタ掃引をゲインで色付け |
| 3 | コンプ | ダイナミクス均一化・サステイン・後段の駆動 |
| 4 | ブースト | アンプへのクリーンゲイン、ソロの音量 |
| 5 | ファズ→OD→歪み | ファズは前段信号に敏感で OD の前が一般的 |
| 6 | ノイズゲート | 高ゲインのノイズ床を締める |
| 7 | EQ | アンプ前段の塑造、またはループ内のミックス調整 |
| 8 | アンプ/キャビ | 音色の核心。キャビ無しは耳に痛い |
| 9 | コーラス/フェイザー/フランジャー/トレモロ | アンプ後の方がクリーン |
| 10 | ディレイ | 先に明瞭なエコー、その後にリバーブ |
| 11 | リバーブ | 通常は最後尾、空間演出 |

例外（歪み後コンプ、歪み前ゲート、エフェクトループ内モジュレーションなど）は
推薦結果の `warnings` と各 `tip` に表示されます。順序は主流の経験則であり教条では
ありません。

## プロジェクト構成

```
tonekit/
├── tonekit/
│   ├── separation.py    # Demucs 分離（全尺・44.1kHz ステレオ）
│   ├── media.py         # 動画/音声検出と ffmpeg 抽出
│   ├── features.py      # 音色特徴
│   ├── guitar_db.py     # ブランド/モデル/ピックアップ DB
│   ├── recommend.py     # 逆フィッティング + ジャンル + フィードバック
│   ├── hardware.py      # 実機制約の適応
│   ├── chain_order.py   # 順序ルールと解説
│   ├── chain.py         # pedalboard + 合成/実 IR キャビ
│   ├── chain_visual.py  # ペダル UI / プロファイル HTML
│   ├── midi_synth.py    # MIDI → Karplus-Strong / サンプル
│   ├── cli.py
│   └── data/            # guitars.yaml / pickups.yaml / styles.yaml / hardware.yaml
├── webapp/app.py        # Gradio UI
├── scripts/download_models.py
├── docs/MODEL_DEPLOYMENT.md
├── examples/            # デモ MIDI
├── models/              # 重み（スクリプト生成・コミット外）
├── irs/                 # 自作 IR（コミット外）
├── samples/             # 自作サンプル（コミット外）
├── tests/
└── 启动ToneKit.bat       # Windows 起動スクリプト
```

## 音声フォーマット

- 分離・レンダリングは 44.1kHz ステレオ float32 で統一。長尺は Demucs が内部
  分割し、切断しません。
- 推薦エンジンはヒューリスティック特徴であり、**エフェクター機種識別ではありません**。
  値は出発点として耳で微調整してください。
- 検出される「ディレイ時間」は曲のリズム周期の可能性があり、信頼度が低い場合は
  ジャンル既定にフォールバックして警告します。

## 著作権とコンプライアンス

- ToneKit は**個人の学習・耳コピ練習・研究**向けです。音楽家の権利を尊重し、分離・
  処理した他人の作品を公開配布・商用利用しないでください。
- 本リポジトリに商用プラグイン・キャビ IR・ギターサンプルは含まれません。
  `irs/`・`samples/` にはライセンス許諾済み・CC0・自作の素材のみを置いてください。
- Demucs の重みは Meta/Facebook Research が独自規約で公開しており、初回実行時に
  公式源からダウンロードされます。生成音声は個人学習のみを想定しています。
- 同梱のデモ MIDI は学習用のオリジナルの簡単なリフで、自由に利用できます。

## フィードバックとサポート

実際の試聴フィードバックが算法改善の鍵です。分離の混濁、音色のずれ、機器プロファイルの
誤り、ポータブル版/モデル配置の問題、新ブランドの追加希望などをお寄せください。

- **GitHub Issues（推奨・音声/スクリーンショット可）**：
  <https://github.com/SeiaThEManTo/Guitar-ToneKit/issues>
- **中文メール**: [351137462@qq.com](mailto:351137462@qq.com)
- **Email（English / 日本語）**: [ut100528@gmail.com](mailto:ut100528@gmail.com)

バージョン、Windows バージョン、エフェクター機種、曲/ドライ音声、ダウンロード可能な
`recommendation.json` を添えてください。音声は算法改善のみに使用され、公開・アップロード
されません。

## コントリビューション

ブランドとジャンルは YAML です。`tonekit/data/guitars.yaml` に 1 行追加するだけで
モデルを登録できます。

```yaml
- {id: my-model, name: My Model, pickup: HSH, amp: mesa_rectifier,
   tags: [metal], note: 特徴の一言}
```

新規ブランド/モデル、ジャンルテンプレート、パラメータ修正、特徴アルゴリズム改善、
翻訳、テスト音声を歓迎します。PR 前に `python tests/test_smoke.py` を実行してください。

## ロードマップ

- [x] Demucs 6 トラック分離
- [x] ブランド/ピックアップ DB と順序ガイド
- [x] 特徴分析 + ルール推薦 + pedalboard レンダリング
- [x] Gradio UI
- [ ] 高精度分離バックエンド（BS-RoFormer / MelBand RoFormer）
- [ ] コード/タブ譜認識
- [ ] フィードバックによる重みの自己学習
- [ ] NAM ニューラルアンプと IR 管理
- [ ] Windows ポータブル版

## ライセンス

[MIT](LICENSE)
