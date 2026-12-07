@echo off
cd /d "%~dp0"
where cl >nul 2>nul || (echo Open an x64 Native Tools Command Prompt for Visual Studio first. & exit /b 1)
cl /nologo /std:c++17 /EHsc /O2 /LD native\capture.cpp /link d3d11.lib dxgi.lib /OUT:ds_capture.dll
if errorlevel 1 exit /b 1
call BUILD.bat
exit /b %errorlevel%
