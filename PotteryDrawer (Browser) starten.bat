@echo off
cd /d "%~dp0"
python potterydrawer_browser.py
if errorlevel 1 pause
