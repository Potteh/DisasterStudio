@echo off
cd /d "%~dp0"
call BUILD.bat
if errorlevel 1 exit /b 1
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
 echo Install Inno Setup 6 first from https://jrsoftware.org/isinfo.php
 exit /b 1
)
"%ISCC%" DisasterStudio.iss
exit /b %errorlevel%
