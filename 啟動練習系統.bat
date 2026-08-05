@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在啟動五十音手寫練習系統...
python app.py
pause
