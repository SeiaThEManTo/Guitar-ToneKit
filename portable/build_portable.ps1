<#
.SYNOPSIS
    构建 ToneKit Windows 便携版（免安装 Python，解压即用）。

.DESCRIPTION
    1. 下载 Python 3.12 embeddable 运行时到 portable/cache；
    2. 启用 site-packages 并安装 pip；
    3. 安装 CPU 版 torch/torchaudio（体积小、兼容任意 Win10/11）+ requirements.txt；
    4. 复制 ToneKit 源码、三语文档、示例、模型权重（若已下载）；
    5. 生成「启动ToneKit.bat」；
    6. 打包为 portable/dist/ToneKit-<version>-windows-portable.zip。

    国内网络可加镜像：
      .\portable\build_portable.ps1 -PipIndex https://pypi.tuna.tsinghua.edu.cn/simple

    如需 NVIDIA CUDA 版（体积约 5GB+，仅适合有 N 卡的用户）：
      .\portable\build_portable.ps1 -Cuda

.NOTES
    便携版使用 CPU 推理：90 秒音频在普通 CPU 上约需数分钟。
    最终用户仍需安装 Visual C++ 2015-2022 x64 运行库（Win10/11 大多已自带）。
#>
param(
    [string]$PythonVersion = "3.12.10",
    [string]$Version = "0.0.1b1",
    [string]$PipIndex = "https://pypi.org/simple",
    [string]$TorchIndex = "https://download.pytorch.org/whl/cpu",
    [switch]$Cuda,
    [switch]$NoZip,
    [switch]$SkipModel
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$RepoRoot   = Split-Path -Parent $PSScriptRoot
$CacheDir   = Join-Path $PSScriptRoot "cache"
$BuildRoot  = Join-Path $PSScriptRoot "dist"
$AppDir     = Join-Path $BuildRoot "ToneKit"
$RuntimeDir = Join-Path $AppDir "runtime"
$PyExe      = Join-Path $RuntimeDir "python.exe"

New-Item -ItemType Directory -Force -Path $CacheDir, $BuildRoot | Out-Null

function Write-Step($msg) { Write-Host "`n========== $msg ==========" -ForegroundColor Cyan }

# 1. 下载并解压 embeddable Python ------------------------------------------------
$PyZipName = "python-$PythonVersion-embed-amd64.zip"
$PyZip     = Join-Path $CacheDir $PyZipName
if (-not (Test-Path $PyExe)) {
    Write-Step "下载 Python $PythonVersion embeddable"
    if (-not (Test-Path $PyZip)) {
        $url = "https://www.python.org/ftp/python/$PythonVersion/$PyZipName"
        Write-Host "GET $url"
        Invoke-WebRequest -Uri $url -OutFile $PyZip -UseBasicParsing
    }
    if (Test-Path $AppDir) { Remove-Item $AppDir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $RuntimeDir | Out-Null
    Expand-Archive -Path $PyZip -DestinationPath $RuntimeDir -Force

    # 启用 site（embeddable 默认禁用，否则无法 import 第三方包）
    # 并加入相对路径 ".."（项目根目录），使 tonekit 包可被导入；
    # 相对路径随解压位置自动适配，无需硬编码绝对路径。
    $pth = Get-ChildItem $RuntimeDir -Filter "python*._pth" | Select-Object -First 1
    if ($pth) {
        $content = Get-Content $pth.FullName
        $content = $content -replace "^#\s*import site", "import site"
        if ($content -notcontains "..") { $content += ".." }
        Set-Content -Path $pth.FullName -Value $content -Encoding ASCII
    }
} else {
    Write-Step "运行时已存在，跳过下载"
}

# 2. 安装 pip -------------------------------------------------------------------
Write-Step "安装 pip"
$getPip = Join-Path $CacheDir "get-pip.py"
if (-not (Test-Path $getPip)) {
    Invoke-WebRequest "https://bootstrap.pypa.io/get-pip.py" -OutFile $getPip -UseBasicParsing
}
& $PyExe $getPip --no-warn-script-location -i $PipIndex
if ($LASTEXITCODE -ne 0) { throw "pip 安装失败" }

# 3. 安装依赖 -------------------------------------------------------------------
Write-Step "安装 PyTorch（$(if ($Cuda) {'CUDA 版'} else {'CPU 版'})）"
if ($Cuda) {
    & $PyExe -m pip install --no-warn-script-location -i $PipIndex `
        "torch==2.5.1" "torchaudio==2.5.1"
} else {
    & $PyExe -m pip install --no-warn-script-location `
        "torch==2.5.1" "torchaudio==2.5.1" `
        --index-url $TorchIndex
}
if ($LASTEXITCODE -ne 0) { throw "PyTorch 安装失败" }

Write-Step "安装 ToneKit 其余依赖"
& $PyExe -m pip install --no-warn-script-location -i $PipIndex -r (Join-Path $RepoRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "requirements 安装失败" }

# 4. 复制程序文件 ---------------------------------------------------------------
Write-Step "复制 ToneKit 程序文件"
if (-not (Test-Path $AppDir)) { New-Item -ItemType Directory -Force -Path $AppDir | Out-Null }
foreach ($item in @("tonekit", "webapp", "scripts", "examples", "docs", ".github")) {
    $src = Join-Path $RepoRoot $item
    if (Test-Path $src) {
        Copy-Item $src (Join-Path $AppDir $item) -Recurse -Force
    }
}
foreach ($f in @("README.md", "README.en.md", "README.ja.md", "LICENSE",
                 "requirements.txt", "pyproject.toml", ".gitignore", ".gitattributes")) {
    $src = Join-Path $RepoRoot $f
    if (Test-Path $src) { Copy-Item $src (Join-Path $AppDir $f) -Force }
}
# 保留空的 IR/采样目录
New-Item -ItemType Directory -Force -Path (Join-Path $AppDir "irs"), (Join-Path $AppDir "samples") | Out-Null
Copy-Item (Join-Path $RepoRoot "irs\.gitkeep") (Join-Path $AppDir "irs\.gitkeep") -Force -ErrorAction SilentlyContinue
Copy-Item (Join-Path $RepoRoot "samples\.gitkeep") (Join-Path $AppDir "samples\.gitkeep") -Force -ErrorAction SilentlyContinue

# 清理缓存，缩小体积
Get-ChildItem $AppDir -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

# 5. 模型权重 -------------------------------------------------------------------
$modelSrc = Join-Path $RepoRoot "models"
if ((-not $SkipModel) -and (Test-Path (Join-Path $modelSrc "hub\checkpoints"))) {
    Write-Step "内置 Demucs 模型权重（离线可用）"
    Copy-Item $modelSrc (Join-Path $AppDir "models") -Recurse -Force
} else {
    Write-Step "未内置模型；首次分轨时会自动下载（约 52MB）"
}

# 6. 启动器 ---------------------------------------------------------------------
Write-Step "生成启动器"
$bat = @'
@echo off
chcp 65001 >nul
title ToneKit 吉他扒歌音色搭配（便携版）
cd /d "%~dp0"

echo ============================================================
echo   ToneKit 便携版正在启动，约 10-30 秒后浏览器会自动打开...
echo   地址 http://127.0.0.1:7860
echo   请不要关闭本窗口；关闭窗口即退出软件。
echo ============================================================

"runtime\python\python.exe" "webapp\app.py"

echo.
echo 软件已退出。若上方有红色报错，请截图联系反馈邮箱或 GitHub Issues。
pause
'@
# bat 用 UTF-8 无 BOM（配合 chcp 65001；BOM 会让 cmd 首行报错）
[System.IO.File]::WriteAllText(
    (Join-Path $AppDir "启动ToneKit.bat"), $bat,
    (New-Object System.Text.UTF8Encoding($false)))

# 便携版说明
$readmePortable = @"
ToneKit Windows 便携版 v$Version
================================

【使用方法】
1. 解压整个文件夹到任意目录（路径尽量不要含特殊符号）；
2. 双击「启动ToneKit.bat」；
3. 首次启动约 10-30 秒，浏览器会自动打开 http://127.0.0.1:7860；
4. 使用期间不要关闭黑色命令窗口，关闭窗口即退出。

【系统要求】
- Windows 10/11 64 位；
- 需安装 Visual C++ 2015-2022 x64 运行库（多数系统已自带，
  若提示缺少 VCRUNTIME140.dll，请安装 vc_redist.x64.exe）；
- CPU 版可直接运行（本包为 CPU 版）；有 NVIDIA 显卡的用户可使用
  源码版 + CUDA 版 PyTorch 获得加速，详见 README.md。

【模型】
$(if (Test-Path (Join-Path $AppDir "models\hub\checkpoints")) {"本包已内置 Demucs 六轨模型，可离线分轨。"} else {"首次分轨时自动下载约 52MB 模型（需联网），之后可离线。"})

【反馈】
- GitHub Issues: https://github.com/SeiaThEManTo/Guitar-ToneKit/issues
- 351137462@qq.com / ut100528@gmail.com

完整文档见 README.md / README.en.md / README.ja.md。
"@
Set-Content -Path (Join-Path $AppDir "便携版说明.txt") -Value $readmePortable -Encoding UTF8

# 7. 打包 ZIP -------------------------------------------------------------------
if (-not $NoZip) {
    Write-Step "压缩 ZIP（可能需要数分钟）"
    $zip = Join-Path $BuildRoot "ToneKit-$Version-windows-portable.zip"
    if (Test-Path $zip) { Remove-Item $zip -Force }
    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    # 手动写入条目：保留顶层 ToneKit/ 目录，并统一使用 ZIP 规范要求的正斜杠路径
    # （.NET Framework 的 CreateFromDirectory 会在条目里写反斜杠，跨平台工具兼容性差）
    $fs = [System.IO.File]::Open($zip, [System.IO.FileMode]::CreateNew)
    $archive = New-Object System.IO.Compression.ZipArchive(
        $fs, [System.IO.Compression.ZipArchiveMode]::Create)
    try {
        $files = Get-ChildItem $AppDir -Recurse -File
        foreach ($f in $files) {
            $rel = $f.FullName.Substring($AppDir.Length + 1).Replace('\', '/')
            $entry = $archive.CreateEntry("ToneKit/" + $rel,
                [System.IO.Compression.CompressionLevel]::Optimal)
            $es = $entry.Open()
            try {
                $in = [System.IO.File]::OpenRead($f.FullName)
                try { $in.CopyTo($es) } finally { $in.Close() }
            } finally { $es.Close() }
        }
    } finally {
        $archive.Dispose()
        $fs.Close()
    }
    $sizeMB = [math]::Round((Get-Item $zip).Length / 1MB, 1)
    Write-Host "`n便携版 ZIP：$zip ($sizeMB MB)" -ForegroundColor Green
}

Write-Step "完成"
Write-Host "目录：$AppDir"
