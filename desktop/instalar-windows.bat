@echo off
rem Icone na bandeja e widget, no Windows 10 e 11. Clique duas vezes. Nao precisa de administrador.
setlocal
set "P=%LOCALAPPDATA%\bc250-widget"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY ( python -c "import sys" >nul 2>nul && set "PY=python" )
if not defined PY (
  echo Falta o Python 3. Baixe em https://www.python.org/downloads/ e rode este arquivo de novo.
  pause
  exit /b 1
)
echo Instalando. Na primeira vez baixa umas centenas de MB...
if not exist "%P%\venv\Scripts\python.exe" %PY% -m venv "%P%\venv" || goto erro
"%P%\venv\Scripts\python.exe" -m pip install -q PySide6-Essentials || goto erro
copy /y "%~dp0bc250_widget.py" "%P%\" >nul || goto erro
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Programs')+'\BC-250 Monitor.lnk');$s.TargetPath=$env:P+'\venv\Scripts\pythonw.exe';$s.Arguments='\"'+$env:P+'\bc250_widget.py\"';$s.Save()" || goto erro
start "" "%P%\venv\Scripts\pythonw.exe" "%P%\bc250_widget.py"
echo Pronto. O BC-250 Monitor tambem esta no menu Iniciar.
pause
exit /b 0
:erro
echo Nao deu certo. Copie a mensagem acima e abra uma issue no GitHub.
pause
exit /b 1
