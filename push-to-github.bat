@echo off
title Push BiblioPulse to GitHub Pages
cd /d "%~dp0"
echo ===============================================================
echo   Uploading BiblioPulse (2,911 Books, 54 Stores) to GitHub...
echo   If a "Sign in to GitHub" window pops up, click
echo   "Sign in with your browser" to authorize!
echo ===============================================================
echo.
git push -u origin main
echo.
if %ERRORLEVEL% EQU 0 (
    echo ===============================================================
    echo   SUCCESS! GitHub Actions is now building your public website.
    echo   Wait ~60 seconds, then open your 24/7 public URL:
    echo   https://mazam2023.github.io/bibliopulse/
    echo ===============================================================
) else (
    echo Push did not complete. Please make sure you signed into GitHub.
)
pause
