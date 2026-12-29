@echo off
setlocal
cd /d "%~dp0"
if not defined VCToolsInstallDir call "%ProgramFiles(x86)%\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" || exit /b 1
if not exist "..\build\compiler" mkdir "..\build\compiler"
cl /nologo /std:c11 /O2 /utf-8 /D_CRT_SECURE_NO_WARNINGS /Fo..\build\compiler\ /Fe..\build\compiler\analyticsql.exe main.c lexer.c ast.c parser.c semantic.c sql_generator.c optimizer.c natural_language.c levenshtein.c /link /STACK:8388608 || exit /b 1
python verify_schema.py "..\build\compiler\analyticsql.exe" || exit /b 1
copy /y "..\build\compiler\analyticsql.exe" compiler_runtime.exe >nul
