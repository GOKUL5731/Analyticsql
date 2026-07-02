@echo off
REM build.bat — Build the C compiler using MSYS2 GCC on Windows
REM Run this from the project root directory

echo ============================================
echo  AnalyticsQL Compiler - Build Script
echo ============================================

REM Try MSYS2 gcc locations
SET GCC=gcc
WHERE gcc >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    IF EXIST "C:\msys64\ucrt64\bin\gcc.exe" (
        SET GCC=C:\msys64\ucrt64\bin\gcc.exe
    ) ELSE IF EXIST "C:\msys64\mingw64\bin\gcc.exe" (
        SET GCC=C:\msys64\mingw64\bin\gcc.exe
    ) ELSE (
        echo ERROR: gcc not found. Install MSYS2 and run: pacman -S mingw-w64-ucrt-x86_64-gcc
        pause
        exit /b 1
    )
)

echo Using GCC: %GCC%
echo.

cd compiler

%GCC% -Wall -Wextra -std=c11 -O2 ^
    main.c lexer.c ast.c parser.c semantic.c ^
    sql_generator.c optimizer.c natural_language.c levenshtein.c ^
    -o compiler.exe

IF %ERRORLEVEL% EQU 0 (
    echo.
    echo [SUCCESS] compiler.exe built successfully!
    echo.
    echo Quick test:
    compiler.exe "SELECT region, SUM(amount) FROM sales GROUP BY region;" 1 sales 3 region TEXT amount REAL month TEXT
) ELSE (
    echo.
    echo [FAILED] Build failed. Check errors above.
    pause
    exit /b 1
)

cd ..

echo.
echo ============================================
echo  Now install Python deps:
echo    pip install -r requirements.txt
echo.
echo  Then launch the IDE:
echo    python -m gui.app
echo ============================================
pause
