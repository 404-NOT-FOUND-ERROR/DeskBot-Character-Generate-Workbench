@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "OPENBLAS_NUM_THREADS=1"
set "WISH_PY=.venv\Scripts\python.exe"
if not exist "%WISH_PY%" (
    echo Python environment not found. Please see README.md.
    pause
    exit /b 1
)
if not exist "config\local.json" copy /b "config\local.example.json" "config\local.json" >nul
"%WISH_PY%" workshop.py
if errorlevel 1 (
    echo The workshop did not start. Check the Python environment in README.md.
    pause
    exit /b 1
)
endlocal
