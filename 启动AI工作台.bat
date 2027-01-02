@echo off
setlocal
cd /d "%~dp0"
if not exist ".env" echo NOTE: Copy your existing .env file or configure .env.template.
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv
  if errorlevel 1 goto end
)
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, dotenv, openai"
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto end
)
".venv\Scripts\python.exe" chat_web.py
:end
pause
