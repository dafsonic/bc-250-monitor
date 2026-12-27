#!/bin/bash
# Atualizador do BC-250 Monitor (root). Chamado pelo timer diario e pelos botoes do painel.
# So instala uma versao mais nova, marcada com tag vX.Y.Z e ASSINADA pela chave do arquivo "assinantes".
# Se a versao nova nao responder, volta sozinho para a anterior.
set -uo pipefail; export LC_ALL=C HOME=/nonexistent GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0
REPO=${BC250_REPO:-https://github.com/dafsonic/bc-250-monitor}
D=/usr/local/lib/bc250-painel; P=/var/lib/bc250-painel; R=/run/bc250-atualizar; F=/var/lib/bc250-atualizar
US="bc250-memorias bc250-ventoinha bc250-painel bc250-tela bc250-atualizar bc250-sistema bc250-saude"
TMP=
estado(){ # estado NOME [versao] [mensagem fixa]
 printf '{"estado":"%s","nova":"%s","texto":"%s","quando":%s}\n' "$1" "${2:-}" "${3:-}" "$(date +%s)" > $R/estado.tmp && chmod 644 $R/estado.tmp && mv $R/estado.tmp $R/estado.json; echo "$1 ${2:-} ${3:-}"; }
ultima(){ timeout 60 git ls-remote --tags --refs "$REPO" 'v*' | grep -oE 'refs/tags/v[0-9]+\.[0-9]+\.[0-9]+$' | sed 's#refs/tags/v##' | sort -V | tail -1; }
responde(){ local i; for i in {1..30}; do curl -fsS -m3 http://127.0.0.1:8090/api/agora 2>/dev/null | grep -q "\"gpu\".*\"versao\":\"$1\"" && return 0; sleep 1; done; return 1; }
volta(){
 rm -rf $D; mv $D.anterior $D; cp $D/unidades/* /etc/systemd/system/; rm -rf $D/unidades
 systemctl daemon-reload; systemctl restart bc250-ventoinha bc250-painel; }
principal(){
 local modo=$1 atual nova
 mkdir -p $R $F; atual=$(cat $D/VERSION 2>/dev/null || echo 0.0.0)
 estado procurando; nova=$(ultima); [ -n "$nova" ] || { estado erro '' 'Não consegui falar com o GitHub.'; return 1; }
 [ "$(printf '%s\n%s\n' "$atual" "$nova" | sort -V | tail -1)" = "$atual" ] && { estado em-dia "$atual"; return 0; }
 [ "$modo" = verificar ] && { estado disponivel "$nova"; return 0; }
 [ "$modo" = auto ] && [ "$(cat $F/falhou 2>/dev/null)" = "$nova" ] && { estado disponivel "$nova" 'A instalação automática desta versão já falhou uma vez.'; return 0; }
 estado instalando "$nova"
 TMP=$(mktemp -d /var/tmp/bc250-atualizar.XXXXXX); trap 'rm -rf "$TMP"' EXIT
 timeout 180 git clone -q --depth 1 --branch "v$nova" "$REPO" "$TMP/r" 2>/dev/null || { estado erro "$nova" 'O download falhou.'; return 1; }
 git -C "$TMP/r" -c gpg.format=ssh -c gpg.ssh.allowedSignersFile=$D/atualizar/assinantes verify-tag "v$nova" || { estado erro "$nova" 'Assinatura inválida: não instalei.'; return 1; }
 [ "$(cat "$TMP/r/VERSION")" = "$nova" ] || { estado erro "$nova" 'O número da versão não confere: não instalei.'; return 1; }
 rm -rf $D.anterior; cp -a $D $D.anterior; mkdir -p $D.anterior/unidades; for u in $US; do cp /etc/systemd/system/$u.* $D.anterior/unidades/ 2>/dev/null; done
 if BC250_ATUALIZANDO=1 bash "$TMP/r/instalar.sh" && responde "$nova"; then rm -rf $D.anterior $F/falhou; estado em-dia "$nova" 'Atualizado.'
 else echo "$nova" > $F/falhou; volta; responde "$atual"; estado erro "$nova" "A versão nova não funcionou. Voltei para a $atual."; return 1; fi; }
pedido=$(timeout 2 head -c 20 $P/pedido 2>/dev/null | tr -dc a-z); rm -f $P/pedido
case $pedido in verificar|instalar) principal "$pedido"; exit;; esac
# sem pedido: so faz algo (e so fala com a internet) se a atualizacao automatica estiver ligada
[ "$(timeout 2 head -c 5 $P/auto 2>/dev/null | tr -dc a-z)" = sim ] || exit 0
principal auto; exit
