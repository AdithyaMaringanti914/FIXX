@echo off
setlocal
REM FixMate AI - Desktop launcher (native UI)
cd /d "%~dp0"

REM Prefer Python on PATH, but fall back to common install path
where python >nul 2>&1
if errorlevel 1 (
  set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
  if not exist "%PYTHON_EXE%" (
    echo Python not found on PATH. Please install Python or add it to PATH.
    pause
    exit /b 1
  )
  "%PYTHON_EXE%" main.py --ui --monitor --notify
) else (
  python main.py --ui --monitor --notify
)

REM If UI didn’t open, suggest a non-monitor run
if errorlevel 1 (
  echo If the window did not open, try: python main.py --ui --no-monitor
)

endlocal
