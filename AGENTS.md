# Instruções para assistentes de IA

Você está ajudando alguém a instalar ou alterar o BC-250 Monitor. Fale no idioma da pessoa, em linguagem simples.

## Antes de instalar

1. Leia `README.md` e `instalar.sh` inteiros. Resuma para a pessoa o que será instalado e os riscos.
2. Confira, sem alterar nada:
   - `cat /sys/class/dmi/id/board_name` deve dizer `AMD BC-250`. Se não disser, pare.
   - `systemctl is-active cyan-skillfish-governor-smu`.
   - Se já existe outro leitor das memórias pelo SMU (Cockpit Pro, módulo `bc250_memory`). Se existir, **não** rode `memorias/preparar.sh`.
   - Se a porta 8090 está livre: `ss -ltn`.
3. Peça autorização antes de cada comando com `sudo`. Nunca peça a senha na conversa: a própria pessoa digita no terminal.

## Instalar

Siga a seção "Instalar à mão" do `README.md`, um passo por vez, conferindo o resultado de cada um.

## Conferir

- `systemctl is-active bc250-painel bc250-ventoinha` e, se foi preparado, `bc250-memorias`.
- `curl -s http://127.0.0.1:8090/api/agora` deve devolver JSON com `gpu`.

## Nunca

- Expor a porta 8090 à internet ou usar Tailscale Funnel.
- Mudar BIOS, tensão ou relógio.
- Usar `i2cset` ou qualquer escrita na porta I2C "nct6687 SMBus master 0": ela chega ao controlador de tensão.
- Rodar `sudo ./instalar.sh vrm` pela primeira vez sem avisar que é bom ter alguém perto da placa.
- Baixar o mínimo de 50% da ventoinha ou os limites de proteção.
- Reiniciar `bc250-memorias` à força depois de uma leitura interrompida. O certo é reiniciar a placa.
- Rodar dois programas que leem as memórias pelo SMU ao mesmo tempo.
