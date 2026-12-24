#!/bin/bash
# espera.sh antes|pronto|depois : apoio do servico bc250-memorias
A=/proc/sys/vm/compact_unevictable_allowed; G=/run/bc250-memory/compact-antes
case $1 in
 antes) [ -e $G ] || cat $A > $G; echo 0 > $A ;;   # o leitor usa paginas fixas; o kernel nao pode move-las
 pronto) # o governor so parte depois da 1a leitura, para os dois nao falarem com o SMU durante a preparacao
  for _ in {1..60}; do case "$(sed -n 3p /run/bc250-memory/telemetry 2>/dev/null)" in ok|error) exit 0;; esac; sleep .5; done ;;
 depois) [ -e $G ] && cat $G > $A && rm -f $G ;;
esac; exit 0
