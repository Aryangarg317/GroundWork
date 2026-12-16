@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" -m venv .venv
  ) else (
    where py >nul 2>&1
    if errorlevel 1 (
      python -m venv .venv
    ) else (
      py -3 -m venv .venv
    )
  )
  if errorlevel 1 goto failed
)

".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" manage.py migrate
if errorlevel 1 goto failed
".venv\Scripts\python.exe" manage.py seed_demo
if errorlevel 1 goto failed
".venv\Scripts\python.exe" manage.py runserver 0.0.0.0:3000
goto done

:failed
echo Setup or startup failed. Read the error above and check that Python is installed.
pause

:done
endlocal
