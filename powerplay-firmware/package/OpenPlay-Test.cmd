@echo off
rem OpenPlay hardware test (no flashing). Run it every time the card is in the PC.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Tools\OpenPlay-Test.ps1" %*
echo.
pause
