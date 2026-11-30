@echo off
chcp 65001 >nul
setlocal
python "%~dp0tools\publish.py" %*
if errorlevel 1 (
    echo.
    pause
)
