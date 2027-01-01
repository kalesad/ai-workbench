@echo off
title Multi-Model AI Workbench  (close this window to STOP the service)
rem 切换到本脚本所在目录，文件夹改名/移动后也不受影响
cd /d "%~dp0"

set EDGE=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe
set URL=http://127.0.0.1:7860

rem 检查 HTTP 服务是否“真的能访问”（不只是端口被占用）
powershell -NoProfile -Command "try{(Invoke-WebRequest '%URL%/' -UseBasicParsing -TimeoutSec 3)|Out-Null;exit 0}catch{exit 1}"
if not errorlevel 1 (
    echo Service is already running. Opening browser...
    if exist "%EDGE%" (start "" "%EDGE%" %URL%) else (start "" %URL%)
    timeout /t 2 >nul
    exit /b
)

rem 端口被占但网页打不开（上次的僵尸进程）：先清理再启动
for /f "tokens=5" %%a in ('netstat -ano ^| findstr "127.0.0.1:7860" ^| findstr LISTENING') do (
    echo Found stale process %%a on port 7860, closing it...
    taskkill /F /PID %%a >nul 2>&1
)

rem 关闭 Gradio 联网遥测，加快启动
set GRADIO_ANALYTICS_ENABLED=False

echo Starting Multi-Model AI Workbench, please wait...
echo Your browser will open %URL% automatically.
echo.
echo *** Close THIS window when done to STOP the service. ***
echo ------------------------------------------------------------
".\.venv\Scripts\python.exe" chat_web.py

echo.
echo Service has stopped.
pause
