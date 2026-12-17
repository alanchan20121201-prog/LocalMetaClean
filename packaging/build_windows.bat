@echo off
setlocal
rem Build the single-file LocalMetaClean.exe on Windows 10/11.
rem Run this file from anywhere (double-click or from a terminal).
cd /d "%~dp0\.."

python -m pip install --upgrade ".[build]"
if errorlevel 1 goto :error

pyinstaller --noconfirm --clean packaging\LocalMetaClean.spec
if errorlevel 1 goto :error

echo.
echo Build finished: dist\LocalMetaClean.exe
exit /b 0

:error
echo.
echo Build failed. See the messages above.
exit /b 1
