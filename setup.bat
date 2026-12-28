@echo off
cd /d "%~dp0"
py -3.11 -c "import sys" >nul 2>&1 || (echo Python 3.11 64-bit not found. Install it from python.org with the py launcher, then rerun. & exit /b 1)
if not exist ".venv\Scripts\python.exe" py -3.11 -m venv .venv || goto fail
set PY=.venv\Scripts\python.exe
%PY% -m pip install pip==25.3 || goto fail
%PY% -m pip install --only-binary=:all: -r requirements-lock.txt || goto fail
%PY% -m pip check || goto fail
%PY% -c "import langgraph.checkpoint.sqlite.aio, langchain_groq, mcp, fastapi, uvicorn, streamlit" || goto fail
%PY% -m app.core || goto fail
%PY% -m pytest -q -k "mcp or resume" || goto fail
if not exist .env copy .env.example .env >nul
echo SETUP SUCCEEDED. Next: run.bat, then dashboard.bat
exit /b 0
:fail
echo SETUP FAILED. See the error above and README troubleshooting.
exit /b 1
