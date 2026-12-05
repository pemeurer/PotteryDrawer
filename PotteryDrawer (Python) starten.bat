@echo off
cd /d "%~dp0"
python native\main.py %*
if errorlevel 1 pause
