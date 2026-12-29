@echo off
setlocal
title Amato Consulting Dispatch
cd /d "%~dp0"
echo.
echo   Amato Consulting Dispatch
echo   From Amato Consulting, free for noncommercial use ^| amatoconsulting.ai
echo.
call :findpython
if not defined PY goto nopython
echo Checking the setup...
%PY% -B "%~dp0dispatch\dispatch.py" check
if errorlevel 1 goto missing
echo.
:run
%PY% -B "%~dp0dispatch\dispatch.py" run
set "CODE=%errorlevel%"
if "%CODE%"=="0" goto end
if "%CODE%"=="2" goto end
if "%CODE%"=="3" goto locked
echo %date% %time%: the dispatch stopped unexpectedly (exit %CODE%). Restarting in 30 seconds. Close this window to stop it.
ping -n 31 127.0.0.1 >nul
goto run
:locked
echo Another dispatch holds the lock, or one stopped less than 3 minutes ago. Trying again in 60 seconds. Close this window to give up.
ping -n 61 127.0.0.1 >nul
goto run
:missing
echo.
echo Something the dispatch needs is missing (see MISSING above). Nothing was sent.
pause
exit /b 1
:end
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
