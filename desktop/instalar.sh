#!/bin/bash
# Icone na bandeja e widget, no Linux com interface grafica. Rode SEM sudo. Uso: ./instalar.sh [desfazer]
set -euo pipefail; [ "$(id -u)" != 0 ] || { echo 'rode sem sudo'; exit 1; }
O=$(cd "$(dirname "$0")" && pwd); D=${XDG_DATA_HOME:-$HOME/.local/share}; P=$D/bc250-widget; M=$D/applications/bc250-monitor.desktop
if [ "${1:-}" = desfazer ]; then rm -rf "$P" "$M" "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/bc250-monitor.desktop"; echo 'Removido. Feche o programa pelo menu Sair.'; exit; fi
mkdir -p "$P" "$D/applications"
if python3 -c 'import PySide6.QtWidgets' 2>/dev/null; then PY=$(command -v python3); else
 echo 'Baixando o PySide6 (umas centenas de MB, so na primeira vez)...'
 python3 -m venv "$P/venv" || { echo 'Falta o modulo venv do Python. No Debian/Ubuntu: sudo apt install python3-venv'; exit 1; }
 "$P/venv/bin/pip" install -q PySide6-Essentials; PY=$P/venv/bin/python
fi
install -m644 "$O/bc250_widget.py" "$P/"; install -m644 "$O/../web/icone.svg" "$P/"
printf '[Desktop Entry]\nType=Application\nName=BC-250 Monitor\nComment=Temperaturas da BC-250 na bandeja e na area de trabalho\nExec="%s" "%s"\nIcon=%s\nTerminal=false\nCategories=System;Monitor;\n' "$PY" "$P/bc250_widget.py" "$P/icone.svg" > "$M"
echo 'Pronto. Abra "BC-250 Monitor" no menu de programas.'
