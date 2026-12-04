@echo off
rem Double-click to verify every file in the package.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Tools\Verify-Package.ps1"
pause
