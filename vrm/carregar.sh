#!/bin/bash
# Carrega o driver dos reguladores depois da partida. Se a placa travou na ultima tentativa, nao tenta de novo sozinho.
set -u; F=/var/lib/bc250-vrm/tentando
if [ -e $F ]; then echo "a ultima carga nao terminou bem; nao carreguei. Para tentar de novo: rm $F e reinicie o servico"; exit 1; fi
date > $F; sync
modprobe bc250_vrm || { rm -f $F; exit 1; }
sleep 8
for h in /sys/class/hwmon/hwmon*; do
 [ "$(cat $h/name 2>/dev/null)" = bc250_vrm ] || continue
 a=$(cat $h/temp1_input) && b=$(cat $h/temp2_input) && [ "$a" -gt 0 ] && [ "$b" -gt 0 ] && { rm -f $F; sync; echo "ok: processador $((a/1000)) C, GPU $((b/1000)) C"; exit 0; }
done
echo 'o driver carregou, mas nao leu os reguladores'; modprobe -r bc250_vrm; rm -f $F; exit 1
