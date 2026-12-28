@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run setup.bat first. ^& exit /b 1)
.venv\Scripts\python.exe -c "import socket;socket.socket().bind(('127.0.0.1',8000))" 2>nul || (echo Port 8000 is already in use. Close the other program. ^& exit /b 1)
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
