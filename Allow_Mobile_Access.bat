@echo off
title Jarvis - Allow Mobile Access (Firewall)
echo.
echo Adding Windows Firewall rule for Jarvis on port 8000...
echo (Run as Administrator if this fails)
echo.
netsh advfirewall firewall add rule name="Jarvis Assistant Port 8000" dir=in action=allow protocol=TCP localport=8000
if %errorlevel% equ 0 (
    echo.
    echo SUCCESS: Phone can now connect on same WiFi.
    echo Start Jarvis and open the Mobile URL shown in the console.
) else (
    echo.
    echo FAILED: Right-click this file and "Run as administrator"
)
echo.
pause
