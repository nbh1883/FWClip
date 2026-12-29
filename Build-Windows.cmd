@echo off
cd /d "%~dp0"
py -3.12 -m venv .venv || goto fail
.venv\Scripts\python -m pip install -r requirements.txt pyinstaller || goto fail
.venv\Scripts\python -m unittest -v || goto fail
.venv\Scripts\python -m PyInstaller --clean --onefile --windowed --name FWClip --collect-all tkinterdnd2 --collect-all imageio_ffmpeg app.py || goto fail
start "" /wait dist\FWClip.exe --self-test
if errorlevel 1 goto fail
explorer dist
exit /b 0
:fail
echo Build failed. Check Python 3.12 and the error above.
pause
exit /b 1
