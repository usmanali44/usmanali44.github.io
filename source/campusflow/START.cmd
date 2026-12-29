@echo off
cd /d "%~dp0"
title CampusFlow - Local simulation
"python\python.exe" "src\app.py"
if errorlevel 1 pause

