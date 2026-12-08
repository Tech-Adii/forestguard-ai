@echo off
setlocal
if defined FORESTGUARD_PYTHON (
    "%FORESTGUARD_PYTHON%" "%~dp0start_forestguard.py" %*
) else if exist "%~dp0.venv312\Scripts\python.exe" (
    "%~dp0.venv312\Scripts\python.exe" "%~dp0start_forestguard.py" %*
) else (
    py -3.12 "%~dp0start_forestguard.py" %*
)
set "forestguard_exit=%errorlevel%"
if not "%forestguard_exit%"=="0" pause
exit /b %forestguard_exit%

