@echo off
chcp 65001 >nul
title ToneKit 吉他扒歌音色搭配
cd /d "%~dp0"

echo ============================================================
echo   ToneKit 正在启动，请稍候（首次启动约 10-30 秒）...
echo   启动成功后浏览器会自动打开 http://127.0.0.1:7860
echo   请不要关闭本黑色窗口；关闭窗口即退出软件。
echo ============================================================
echo.

".venv\Scripts\python.exe" "webapp\app.py"

echo.
echo 软件已退出。若上方有红色错误信息，请截图发给开发者。
pause
