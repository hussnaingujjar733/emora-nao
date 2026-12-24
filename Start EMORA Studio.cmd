@echo off
setlocal
powershell.exe -NoLogo -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Start-EmoraStudio.ps1" %*
set "EMORA_LAUNCH_EXIT=%ERRORLEVEL%"
if not "%EMORA_LAUNCH_EXIT%"=="0" pause
exit /b %EMORA_LAUNCH_EXIT%
