# BC-250 Monitor

Painel web ao vivo para a AMD/ASRock BC-250 no Linux. Mostra a temperatura das **8 memórias GDDR6 na posição real da placa**, GPU, processador, reguladores, NVMe, consumo do chip, rede, discos, serviços e programas, e permite controlar a ventoinha. Funciona no celular, no computador e em tela cheia num monitor ligado à placa.

*[English below](#english)*

![BC-250 Monitor em tela cheia, com dados de exemplo](docs/tela.png)

## Leia antes de instalar

- **Use por sua conta e risco.** Foi testado em **uma única placa**: BIOS P3.00, CachyOS, kernel 7.3.9, GPU de 1000 a 1500 MHz.
- **Leitura das memórias:** instala um pequeno código temporário no SMU, que some ao desligar. É trabalho da comunidade, não da AMD. Se uma leitura for interrompida, o leitor só volta depois de reiniciar a placa.
- **Não use junto com outro programa que leia as memórias pelo SMU** (Cockpit Pro, módulos DKMS etc.).
- **Consumo do chip** é o que a APU informa. Não inclui fonte, ventoinhas nem discos.

## Instalar

Você precisa do governor `cyan-skillfish-governor-smu`, de Python 3, do Git e do que o seu sistema usa para compilar módulos: compilador e cabeçalhos do kernel em uso.

```sh
git clone https://github.com/dafsonic/bc-250-monitor
cd bc-250-monitor
memorias/preparar.sh      # opcional: baixa o leitor das memórias
ventoinha/compilar.sh     # opcional: compila o driver da ventoinha
sudo ./instalar.sh
```

Abra `http://IP-DA-PLACA:8090`. Sem as etapas opcionais, o painel funciona sem as memórias ou sem o controle da ventoinha.

- **Tela cheia no monitor da placa**, só para quem não usa interface gráfica: instale `cage`, `qt6-declarative` e `qt6-webengine` e rode `sudo ./instalar.sh tela`.
- **Depois de atualizar o kernel:** rode `ventoinha/compilar.sh` e `sudo ./instalar.sh` de novo. Até lá a ventoinha segue no automático.
- **Remover:** `sudo ./instalar.sh desfazer`.

## Quem acessa

- **Rede local:** qualquer aparelho vê o painel **e pode mexer na ventoinha**. Para deixar só olhando, use `PAINEL_CASA_CONTROLA=nao` em `/etc/bc250-painel.conf` e reinicie o serviço `bc250-painel`. Se você usa `ufw`, o instalador abre a porta 8090 só para a sua rede.
- **De fora:** `tailscale serve --bg --https=443 8090`. Em `PAINEL_DONOS`, liste as contas que podem controlar a ventoinha.
- **Não abra a porta 8090 para a internet.** O painel não tem senha.
- Ele mostra o nome dos programas, nunca os argumentos. Nada é enviado para fora.

## Proteções da ventoinha

Nunca abaixo de 50%. Programada para ir a 100% com GPU em 80 °C, CPU em 86 °C ou memória em 84 °C. Volta ao automático se o programa morrer e a cada partida. O retorno ao automático foi testado; a subida por temperatura ainda não.

## Como funciona

| Serviço | Usuário | Função |
|---|---|---|
| `bc250-painel` | sem privilégio | lê os sensores a cada 2 s e serve a página |
| `bc250-memorias` | root, sem rede | lê as memórias a cada 5 s |
| `bc250-ventoinha` | root, sem rede | controla a ventoinha só quando alguém pede |
| `bc250-tela` | sem privilégio | opcional: tela cheia com cage e Qt WebEngine |

Só a biblioteca padrão do Python, sem dependência de JavaScript. O cartão "Servidor de IA" lê `/health` e `/metrics` de um servidor compatível com llama.cpp em `127.0.0.1:8080`, se houver. Os serviços `bc250-nucleos` e `bc250-ia` não fazem parte deste projeto e aparecem como "não instalado".

## Créditos

- Leitura das memórias: [pan-Rijovich](https://github.com/pan-Rijovich) e bc250-collective, na versão empacotada por [Snk-B/BC250-Cockpit-Pro](https://github.com/Snk-B/BC250-Cockpit-Pro) (MIT).
- Driver da ventoinha: [Fred78290/nct6687d](https://github.com/Fred78290/nct6687d) (GPL-2.0).

Os dois são baixados na instalação, em versões fixadas, e não estão neste repositório. O código daqui é MIT. Feito com a ajuda do Claude Code.

---

## English

Live web dashboard for the AMD/ASRock BC-250 on Linux: temperatures of the **8 GDDR6 chips at their real board positions**, GPU, CPU, VRM, NVMe, chip power, network, disks, services, processes, and manual fan control. The interface is in Portuguese.

**Use at your own risk.** Tested on **one board only** (BIOS P3.00, CachyOS, kernel 7.3.9, GPU at 1000–1500 MHz). Reading memory temperatures loads a small temporary community payload into the SMU; it is gone after power-off. Do not run it alongside another SMU memory reader.

You need Python, git, a compiler, kernel headers and `cyan-skillfish-governor-smu`.

```sh
git clone https://github.com/dafsonic/bc-250-monitor
cd bc-250-monitor
memorias/preparar.sh      # optional: memory temperature reader
ventoinha/compilar.sh     # optional: fan control driver
sudo ./instalar.sh        # then open http://BOARD-IP:8090
```

- Fullscreen kiosk on the board's own monitor (headless setups only): install `cage`, `qt6-declarative`, `qt6-webengine`, then `sudo ./instalar.sh tela`.
- Uninstall: `sudo ./instalar.sh desfazer`. After a kernel update, run `ventoinha/compilar.sh` and `sudo ./instalar.sh` again.
- **There is no password.** Anyone on your LAN can view it and change the fan speed (50–100%). Set `PAINEL_CASA_CONTROLA=nao` in `/etc/bc250-painel.conf` for view-only. Never expose port 8090 to the internet; use Tailscale instead.
