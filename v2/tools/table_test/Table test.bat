@echo off
rem Finds a Python and starts the table test with it.
setlocal
cd /d "%~dp0"
title DriftMatrix table test
if exist "%USERPROFILE%\anaconda3\python.exe" (
  "%USERPROFILE%\anaconda3\python.exe" -I table_test.py %*
  goto end
)
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -I table_test.py %*
  goto end
)
where python >nul 2>nul
if not errorlevel 1 (
  python -I table_test.py %*
  goto end
)
echo This needs Python. Get it from https://www.python.org/downloads/windows/ and start this again.
set errorlevel=1
:end
set code=%errorlevel%
if "%~1"=="" pause
exit /b %code%
