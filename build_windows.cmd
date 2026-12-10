@echo off
cd /d "%~dp0"
py -3 -m venv .venv || goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt "pyinstaller>=6,<7" || goto fail
.venv\Scripts\python.exe -m unittest discover -s tests -v || goto fail
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --name ToneScope --collect-binaries sounddevice --collect-data sounddevice --collect-all _sounddevice_data main.py || goto fail
echo Build output: dist\ToneScope\ToneScope.exe
pause
exit /b 0
:fail
pause
exit /b 1
