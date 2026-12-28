@echo off
chcp 65001 >nul
cd /d %~dp0
echo Motion Control Studio - dang khoi dong...
echo Neu bao loi khong tim thay python, hay cai Python 3 tu python.org va tick "Add to PATH".
python server.py || py server.py
pause
