#!/bin/bash
# sudo ./instalar.sh [instalar|tela|vrm|desfazer]    Antes, sem sudo: memorias/preparar.sh, ventoinha/compilar.sh e vrm/preparar.sh
set -euo pipefail; export LC_ALL=C; [ "$(id -u)" = 0 ] || { echo 'use sudo'; exit 1; }
O=$(cd "$(dirname "$0")" && pwd); D=/usr/local/lib/bc250-painel; G=cyan-skillfish-governor-smu
U="bc250-memorias bc250-ventoinha bc250-painel bc250-tela"; A="bc250-saude.timer bc250-atualizar.timer bc250-atualizar.path bc250-sistema.path"
case ${1:-instalar} in
desfazer)
 systemctl disable --now bc250-vrm 2>/dev/null || true; rm -f /etc/systemd/system/bc250-vrm.service /etc/modprobe.d/bc250-vrm.conf; rm -rf /var/lib/bc250-vrm
 if [ -d /usr/src/bc250-vrm-1.1.0 ]; then dkms remove bc250-vrm/1.1.0 --all || true; rm -rf /usr/src/bc250-vrm-1.1.0; fi
 systemctl disable --now $U $A 2>/dev/null || true; rm -f /etc/systemd/system/bc250-atualizar.* /etc/systemd/system/bc250-saude.* /etc/systemd/system/bc250-sistema.*
 for u in $U; do rm -f /etc/systemd/system/$u.service; done; systemctl daemon-reload
 while n=$(ufw status numbered | sed -n 's/^\[ *\([0-9]*\)\].*Painel BC-250.*/\1/p' | tail -1); [ -n "$n" ]; do ufw --force delete "$n"; done
 systemctl start getty@tty1 || true; echo "Removido. Se usou o tailscale serve: tailscale serve --https=443 off. Se quiser apagar o resto: rm -r $D /var/lib/bc250-painel /var/lib/bc250-tela /var/lib/bc250-atualizar /var/lib/bc250-sistema /etc/bc250-painel.conf; userdel bc250-painel; userdel bc250-tela" ;;
instalar)
 [ "$(cat /sys/class/dmi/id/board_name)" = 'AMD BC-250' ] || { echo 'esta placa nao e uma BC-250'; exit 1; }
 id bc250-painel &>/dev/null || useradd -r -M -d /nonexistent -s /usr/bin/nologin bc250-painel
 id bc250-tela &>/dev/null || useradd -r -m -d /var/lib/bc250-tela -s /usr/bin/nologin bc250-tela
 install -d -m755 $D $D/{servidor,web,ventoinha,memorias,tela,atualizar}; install -m644 $O/VERSION $D/; install -m644 $O/atualizar/assinantes $D/atualizar/; install -m755 $O/atualizar/atualizar.sh $D/atualizar/; install -m644 $O/atualizar/sistema.py $D/atualizar/
 install -m644 $O/servidor/*.py $D/servidor/; install -m644 $O/web/* $D/web/
 install -m644 $O/ventoinha/ventoinha.py $D/ventoinha/; [ -e $O/ventoinha/nct6687.ko ] && install -m644 $O/ventoinha/nct6687.ko $D/ventoinha/
 # o codigo do driver fica guardado para recompilar sozinho quando o kernel mudar pelo painel
 if [ -d $O/ventoinha/fonte ]; then rm -rf $D/ventoinha/fonte; cp -r --no-preserve=ownership,mode $O/ventoinha/fonte $D/ventoinha/fonte; rm -rf $D/ventoinha/fonte/.git; fi
 install -m755 $O/memorias/espera.sh $D/memorias/
 if [ -d $O/memorias/leitor ]; then rm -rf $D/memorias/leitor.novo; cp -r --no-preserve=ownership,mode $O/memorias/leitor $D/memorias/leitor.novo; rm -rf $D/memorias/leitor; mv $D/memorias/leitor.novo $D/memorias/leitor; fi
 chown -R root:root $D; chmod -R go-w $D
 install -m644 $O/tela/tela.qml $D/tela/
 [ -e /etc/bc250-painel.conf ] || printf '# Contas do Tailscale que podem mexer na ventoinha, separadas por virgula. Vazio = qualquer pessoa da sua rede Tailscale.\nPAINEL_DONOS=\n# nao = aparelhos da rede de casa so olham\nPAINEL_CASA_CONTROLA=sim\n# sim = aparelhos da rede de casa tambem podem atualizar o Linux, reiniciar e desligar (nao ha senha!)\nPAINEL_CASA_SISTEMA=nao\n# nao = o monitor ligado na placa so olha\nPAINEL_TELA_CONTROLA=sim\n# Custo da energia: preco de 1 kWh com impostos (ex.: 0.95). Vazio = nao mostra\nPAINEL_KWH=\n# Watts na tomada alem do chip (fonte, ventoinha, memorias). Vazio = conta so o chip\nPAINEL_EXTRA_W=\n' > /etc/bc250-painel.conf
 for u in $U; do install -m644 $O/sistema/$u.service /etc/systemd/system/; done; install -m644 $O/sistema/bc250-atualizar.* $O/sistema/bc250-sistema.* $O/sistema/bc250-saude.* /etc/systemd/system/; systemctl daemon-reload
 if [ -d $D/memorias/leitor ] && [ -z "${BC250_ATUALIZANDO:-}" ]; then
  python3 -B $D/memorias/leitor/collector.py --check
  if ! systemctl is-active -q bc250-memorias; then   # 1a leitura com o governor parado: so um fala com o SMU
   systemctl stop $G 2>/dev/null || true; sleep 2; systemctl enable --now bc250-memorias || true; systemctl start $G 2>/dev/null || true; sleep 2
  fi
 fi
 # rede de casa: libera a porta so para a rede onde a placa esta agora
 R=$(ip -4 route show scope link | awk '!/tailscale|docker|veth/{print $1; exit}'); [ -z "${BC250_ATUALIZANDO:-}" ] && systemctl is-active -q ufw && [ -n "$R" ] && ufw allow from "$R" to any port 8090 proto tcp comment 'Painel BC-250' && echo "painel liberado para $R"
 systemctl enable --now $A; systemctl enable bc250-ventoinha bc250-painel; systemctl restart bc250-ventoinha bc250-painel
 systemctl try-restart bc250-tela || true
 for u in $G bc250-memorias bc250-ventoinha bc250-painel; do echo "$u: $(systemctl is-active $u || true)"; done
 echo 'Pronto: http://IP-DA-PLACA:8090    Tela cheia no monitor (opcional): sudo ./instalar.sh tela' ;;
vrm)
 O=$O/vrm; [ -d $O/fonte ] || { echo 'rode antes, sem sudo: vrm/preparar.sh'; exit 1; }
 [ "$(cat /sys/class/dmi/id/board_name)" = 'AMD BC-250' ] || { echo 'esta placa nao e uma BC-250'; exit 1; }
 [ -d $D ] || { echo 'rode antes: sudo ./instalar.sh'; exit 1; }
 command -v dkms >/dev/null || { echo 'falta o pacote dkms'; exit 1; }
 # so o nosso servico carrega o driver, e so depois da partida: se der errado, a placa liga normalmente
 echo 'blacklist bc250_vrm' > /etc/modprobe.d/bc250-vrm.conf
 S=/usr/src/bc250-vrm-1.1.0; if dkms status bc250-vrm/1.1.0 | grep -q .; then dkms remove bc250-vrm/1.1.0 --all; fi; rm -rf $S; install -d -m755 $S; install -m644 $O/fonte/* $S/
 dkms add bc250-vrm/1.1.0; dkms install bc250-vrm/1.1.0 -k "$(uname -r)"
 install -d -m755 $D/vrm; install -m755 $O/carregar.sh $D/vrm/; install -m644 $O/../sistema/bc250-vrm.service /etc/systemd/system/; systemctl daemon-reload
 systemctl enable bc250-vrm; systemctl restart bc250-vrm; journalctl -u bc250-vrm -n 2 -o cat --no-pager ;;
tela)
 for x in /usr/bin/cage /usr/lib/qt6/bin/qml; do [ -x $x ] || { echo "falta $x (pacotes cage, qt6-declarative e qt6-webengine)"; exit 1; }; done
 [ -e /etc/systemd/system/bc250-tela.service ] || { echo 'rode antes: sudo ./instalar.sh'; exit 1; }
 systemctl is-active -q display-manager && { echo 'ha uma interface grafica ligada; a tela cheia e para placas sem interface grafica'; exit 1; }
 systemctl enable --now bc250-tela ;;
*) sed -n 2p "$0" ;;
esac
