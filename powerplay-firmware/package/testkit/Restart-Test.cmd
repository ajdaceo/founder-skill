@echo off
rem Start the PowerPlay colour test again from the beginning.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Tools\OpenPlay-Test.ps1" -Reset
echo.
pause
