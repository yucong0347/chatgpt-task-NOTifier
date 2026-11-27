@echo off
cd /d "%~dp0"
python notifier.py --bind 0.0.0.0 %*
pause
