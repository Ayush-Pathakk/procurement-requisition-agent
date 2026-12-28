@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run setup.bat first. ^& exit /b 1)
.venv\Scripts\python.exe -c "import socket;socket.socket().bind(('127.0.0.1',8501))" 2>nul || (echo Port 8501 is already in use. Close the other program. ^& exit /b 1)
.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address 127.0.0.1 --server.port 8501
