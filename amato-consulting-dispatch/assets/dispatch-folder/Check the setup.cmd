@echo off
setlocal
title Amato Consulting Dispatch - check
cd /d "%~dp0"
echo.
echo   Amato Consulting Dispatch
echo   From Amato Consulting, free for noncommercial use ^| amatoconsulting.ai
echo.
call :findpython
if not defined PY goto nopython
echo Running the self-test (fake threads in a temporary folder; nothing real is woken)...
%PY% -B "%~dp0dispatch\selftest.py"
echo.
echo Checking the setup...
%PY% -B "%~dp0dispatch\dispatch.py" check
echo.
pause
exit /b 0

:findpython
set "PY="
set "PYPATH="
if exist "%~dp0dispatch\python.txt" set /p PYPATH=<"%~dp0dispatch\python.txt"
if defined PYPATH if exist "%PYPATH%" call :try "%PYPATH%"
if not defined PY call :try py -3
if not defined PY call :try python
goto :eof

:try
%* -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul
if not errorlevel 1 set PY=%*
goto :eof

:nopython
echo Python 3.8 or later was not found on this PC.
echo Install it from https://www.python.org/downloads/windows/ and tick "Add python.exe to PATH",
echo or run this in PowerShell:  winget install -e --id Python.Python.3.12
echo Then double-click this file again.
pause
exit /b 1
