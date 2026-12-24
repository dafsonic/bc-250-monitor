#!/bin/bash
# Baixa o leitor de temperatura das memorias do BC250-Cockpit-Pro (Snk-B, pasta memory/), em versao fixada.
set -euo pipefail; cd "$(dirname "$0")"
COMMIT=18a6cd26fa690702649c7d0cacf69c6dcb240df9
[ -d leitor ] && { echo 'leitor ja existe'; exit 0; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
git clone -q https://github.com/Snk-B/BC250-Cockpit-Pro "$T/r"; git -C "$T/r" checkout -q "$COMMIT"
cp -r "$T/r/memory" leitor; echo "leitor $COMMIT"
