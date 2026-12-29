@echo off
REM start_ide.bat — Launch the AnalyticsQL IDE
setlocal
cd /d "%~dp0"

echo ============================================
echo   AnalyticsQL IDE - Launcher
echo ============================================

set PY_EXE="%~dp0.venv\Scripts\python.exe"
if not exist %PY_EXE% (
    echo Create .venv and install requirements.txt first.
    exit /b 1
)
if not exist compiler\compiler_runtime.exe (
    call compiler\build-msvc.cmd || exit /b 1
)
echo Launching IDE...
%PY_EXE% -m gui.app

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [!] IDE exited with error code %ERRORLEVEL%.
    echo Please ensure all dependencies are installed:
    echo %PY_EXE% -m pip install -r requirements.txt
    pause
)
