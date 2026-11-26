@echo off
chcp 65001 >nul
title Conversor DJI D-RTK 2 para RINEX / IBGE-PPP
cd /d "%~dp0"
echo ============================================================
echo   Iniciando o Conversor DJI D-RTK 2 para RINEX...
echo ============================================================
echo.
python server.py
pause
