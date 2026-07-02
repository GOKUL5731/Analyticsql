@echo off
REM start_ide.bat — Launch the AnalyticsQL IDE
REM This script uses the explicit Python 3.10 path to avoid MSYS2 conflicts.

echo ============================================
echo   AnalyticsQL IDE - Launcher
echo ============================================

set PY_EXE="C:\Users\gokul\AppData\Local\Programs\Python\Python310\python.exe"
set MSYS_BIN="D:\msys2\ucrt64\bin"

echo [1/3] Ensuring compiler is unblocked...
powershell -Command "Unblock-File .\compiler\compiler.exe"

echo [2/3] Adding MSYS2 binaries to PATH for C compiler support...
set PATH=%MSYS_BIN%;%PATH%

echo [3/3] Launching IDE...
%PY_EXE% -m gui.app

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [!] IDE exited with error code %ERRORLEVEL%.
    echo Please ensure all dependencies are installed:
    echo %PY_EXE% -m pip install -r requirements.txt
    pause
)
