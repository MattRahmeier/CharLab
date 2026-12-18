@echo off
rem Double-click to install CharLab into ComfyUI. Optional: drag your ComfyUI folder onto this file.
set "PY=%LOCALAPPDATA%\Comfy-Desktop\ComfyUI-Installs\ComfyUI\standalone-env\python.exe"
if not exist "%PY%" (where py >nul 2>nul && (set "PY=py") || (set "PY=python"))
if "%~1"=="" ("%PY%" "%~dp0deploy.py" install) else ("%PY%" "%~dp0deploy.py" install --comfy "%~1")
if errorlevel 1 echo Something went wrong. If Python was not found, install it from python.org and run this again.
pause
