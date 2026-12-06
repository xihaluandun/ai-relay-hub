@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3.11 -m venv .venv
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m pip install -r pc-hub\requirements.txt
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -c "import pywinauto,win32gui,win32clipboard,winrt.windows.ui.notifications.management,winrt.windows.applicationmodel" >nul 2>&1
if errorlevel 1 (
    .venv\Scripts\python.exe -m pip install -r pc-hub\requirements-desktop.txt
    if errorlevel 1 echo Optional desktop dependencies unavailable; the hub will still start.
)
if not exist config.yaml copy config.example.yaml config.yaml >nul
.venv\Scripts\python.exe pc-hub\run.py
