@echo off
cd /d "%~dp0"
if not exist "bin\convbin.exe" (
    echo.
    echo  [AVISO] RTKLIB convbin.exe nao encontrado em bin\.
    echo  O programa abrira, mas voce precisa configurar o caminho do RTKLIB.
    echo  Instrucoes: bin\README.md  |  Download: http://www.rtklib.com/
    echo.
    timeout /t 6
)
python server.py
