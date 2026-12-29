@echo off
setlocal
title Amato Consulting Dispatch - start at sign-in
cd /d "%~dp0"
echo.
echo   Amato Consulting Dispatch
echo   From Amato Consulting, free for noncommercial use ^| amatoconsulting.ai
echo.
echo This adds a shortcut to your Startup folder, so the dispatch starts (minimized) whenever you sign in to Windows.
echo It changes nothing else. To undo it, delete "Amato Consulting Dispatch" from the folder that Win+R, shell:startup opens.
echo.
powershell -NoProfile -NonInteractive -Command "$s = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup') + '\Amato Consulting Dispatch.lnk'); $s.TargetPath = '%~dp0Start Amato Consulting Dispatch.cmd'; $s.WorkingDirectory = '%~dp0'; $s.WindowStyle = 7; $s.Save(); Write-Host 'Added: Amato Consulting Dispatch now starts at sign-in.'"
echo.
echo Wakes only reach threads whose apps are running. Put the Codex app (and the Claude app, if a Claude session is your coordinator) in the same Startup folder too; README.md says how.
pause
exit /b 0
