@echo off
cd /d "%~dp0"
start "" /B "%~dp0.venv\Scripts\pythonw.exe" "%~dp0pc-hub\desktop_app.py"
