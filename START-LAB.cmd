@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" lab.py
if errorlevel 1 pause
