@echo off
chcp 65001 >nul
title 番茄钟 Pomodoro Timer
cd /d "%~dp0"
python pomodoro.py
pause
