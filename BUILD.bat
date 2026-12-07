@echo off
cd /d "%~dp0"
py -3 -m venv .venv || goto fail
call .venv\Scripts\activate.bat
python -m pip install psutil websocket-client pyinstaller PySide6 keyring pillow mss opencv-python numpy soundcard imageio-ffmpeg || goto fail
set "NATIVE_ARGS="
if exist ds_capture.dll set NATIVE_ARGS=--add-binary "ds_capture.dll;."
python -m PyInstaller %NATIVE_ARGS% --noconfirm --clean --onefile --windowed --collect-all keyring --collect-all soundcard --collect-all imageio_ffmpeg --name DisasterStudio qtstudio.py || goto fail
echo Built dist\DisasterStudio.exe
pause
exit /b 0
:fail
echo Build failed. Install Python 3.11 or newer and try again.
pause
exit /b 1
