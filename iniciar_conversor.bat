@echo off
cd /d "%~dp0"
title Conversor DJI D-RTK 2 - RINEX e IBGE-PPP

python server.py
if errorlevel 1 (
    echo.
    echo  [ERRO] O servidor encerrou inesperadamente ou o Python nao foi encontrado no PATH.
    echo  Verifique se o Python 3.10+ esta instalado com a opcao "Add Python to PATH".
    echo.
    pause
)
