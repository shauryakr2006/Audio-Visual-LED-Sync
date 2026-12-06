@echo off
cd /d "%~dp0"
python -c "import PyInstaller" 2>nul || pip install pyinstaller pillow
python app\build_exe.py %*
pause
