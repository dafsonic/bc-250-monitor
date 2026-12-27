# BC-250 Monitor

Painel web ao vivo para a AMD/ASRock BC-250 no Linux. Mostra a temperatura das **8 memórias GDDR6 na posição real da placa**, GPU, processador, **reguladores de tensão (VRM)**, SoC, NVMe, consumo do chip, rede, discos, serviços e programas, e permite controlar a ventoinha. Funciona no celular, no computador e em tela cheia num monitor ligado à placa.

*[English below](#english)*

![BC-250 Monitor em tela cheia, com as temperaturas sobre a foto da placa](docs/tela-foto.png)

<img src="docs/celular.png" width="300" alt="O painel no celular">

## Leia antes de instalar

- **Use por sua conta e risco.** Foi testado em **uma única placa**: BIOS P3.00, CachyOS, kernel 7.3.9 e 7.4.0, GPU de 1000 a 1500 MHz.
- **Leitura das memórias:** instala um pequeno código temporário no SMU, que some ao desligar. É trabalho da comunidade, não da AMD. Se uma leitura for interrompida, o leitor só volta depois de reiniciar a placa.
- **Leitura dos reguladores (VRM), opcional:** usa um driver da comunidade que conversa com o chip que controla a tensão. Pelo código, ele só escolhe o que ler e não muda tensão nem limites, mas é novo: na primeira vez, tenha alguém perto da placa.
- **Não use junto com outro programa que leia as memórias pelo SMU** (Cockpit Pro, módulos DKMS etc.).
- **Consumo do chip** é o que a APU informa. Não inclui fonte, ventoinhas nem discos.

## Instalar com ajuda de uma IA

Para quem usa Claude Code, Codex ou outro assistente **com acesso ao terminal da placa**. Cole isto:

```text
Quero instalar o BC-250 Monitor nesta placa: https://github.com/dafsonic/bc-250-monitor
Baixe o repositório e leia o AGENTS.md, o README.md e o instalar.sh antes de fazer qualquer coisa.
Me explique em linguagem simples o que vai ser instalado e quais são os riscos.
Peça minha autorização antes de cada comando com sudo. No fim, confira se funcionou e me passe o endereço do painel.
```

Leia o que a IA propõe antes de aprovar e nunca escreva sua senha na conversa.

## Instalar à mão

Para quem não usa IA. Você precisa do governor `cyan-skillfish-governor-smu`, de Python 3, do Git, do `curl` e do que o seu sistema usa para compilar módulos: compilador e cabeçalhos do kernel em uso.

1. Baixe o projeto:
   ```sh
   git clone https://github.com/dafsonic/bc-250-monitor
   cd bc-250-monitor
   ```
2. Opcional, para ver a temperatura das memórias: `memorias/preparar.sh`
3. Opcional, para controlar a ventoinha: `ventoinha/compilar.sh`
4. Instale: `sudo ./instalar.sh`
5. Opcional, para ver os reguladores de tensão: instale o pacote `dkms`, rode `vrm/preparar.sh` e depois `sudo ./instalar.sh vrm`
6. Descubra o IP da placa com `ip -4 addr` e abra `http://IP-DA-PLACA:8090` no celular ou no computador.

**Tela cheia no monitor da placa**, só para quem não usa interface gráfica: instale `cage`, `qt6-declarative` e `qt6-webengine` e rode `sudo ./instalar.sh tela`.

**Depois de atualizar o kernel pelo terminal:** rode `ventoinha/compilar.sh` e `sudo ./instalar.sh` de novo. Até lá a ventoinha segue no automático. O driver dos VRMs é refeito sozinho pelo `dkms`, se os cabeçalhos do kernel novo estiverem instalados.

**Remover:** `sudo ./instalar.sh desfazer`.

## Temas

Escolha em **Aparência**, no fim da página ou no botão **Controles** do monitor: **Escuro**, **Claro** ou **Foto da placa**.

Nos temas Escuro e Claro, os quadradinhos no meio da placa são um medidor do **uso total da GPU**. O driver não informa o uso de cada núcleo.

<img src="docs/tela.png" width="49%" alt="Tema escuro"> <img src="docs/tela-claro.png" width="49%" alt="Tema claro">

O projeto traz a foto do verso, com as 8 memórias. Para ver também a frente, coloque uma foto sua, de cima e sem dissipador, em `web/frente.jpg` e rode `sudo ./instalar.sh`. As posições foram marcadas numa imagem de 1900 × 878 pixels: ajuste os números em `fotos()`, no `web/painel.js`.

## Reguladores de tensão (VRM)

Temperatura, tensão, corrente e potência dos reguladores da GPU e do processador, e a entrada de 12 V. **Sem fio e sem solda**: o driver [Hexxeh/bc250-vrm-dkms](https://github.com/Hexxeh/bc250-vrm-dkms) lê o próprio controlador de tensão, pelo chip de sensores da placa.

- Sem o driver, nada disso aparece e o resto do painel funciona igual.
- O painel avisa em amarelo a 90 °C e em vermelho a 105 °C. São limites escolhidos por mim, com folga: na placa testada, o controlador informa 125 °C como máximo e 140 °C como crítico. Também avisa se a entrada sair de 11,4 a 12,6 V.
- "Placa 1" e "Placa 2" são outros sensores, longe dos reguladores.
- O driver é carregado só depois da partida, pelo serviço `bc250-vrm`. Se a placa travar nessa hora, na partida seguinte ele não tenta de novo.
- O driver cria uma porta I2C ligada ao controlador de tensão. **Não use `i2cset` nem outros programas que escrevam nela.**
- Tirar só essa parte: `sudo systemctl disable --now bc250-vrm`.

## Saúde do NVMe e outras tensões

- **Saúde do disco:** instale o pacote `smartmontools`. O serviço `bc250-saude` lê o SMART de hora em hora, sem guardar o número de série.
- **Bateria da BIOS:** o valor vem do chip de sensores. Com a placa ligada, ele pode sofrer influência da linha de 3,3 V e esconder uma bateria fraca. Aviso abaixo de 2,7 V.
- **Com a ventoinha no manual**, a linha de 3,3 V some e a bateria mostra o último valor, porque o outro driver dá nomes diferentes às entradas.

O `nct6683` mostra entradas sem dizer o que são. Comparando com os reguladores, em repouso, com o processador e com a GPU em carga, em **uma** placa:

| Entrada | O que é | Certeza |
|---|---|---|
| `VIN0` | tensão do processador | alta: acompanha o regulador |
| `VIN7` | tensão da GPU | alta: acompanha o regulador |
| `VIN2` | 12 V, dividida por 12 | provável: cai junto com a carga |
| `VIN1` | 5 V, dividida por 5 | palpite: 1,008 V fixo |
| `VIN6` | alimentação das memórias | palpite: 1,39 V, cai um pouco só com a GPU em carga |
| `VIN16`, `VTT`, `VREF` | desconhecidas | não mudam |

O `vddnb` do driver `amdgpu`, apesar do nome, também acompanha a tensão do processador. As duas primeiras já aparecem nos reguladores; as outras não são mostradas.

## Bandeja e widget no computador

![Widget e menu da bandeja](docs/widget.png)

O ícone mostra a maior temperatura e muda de cor. O widget fica na área de trabalho, atrás das janelas ou sempre na frente, e pode avisar quando algo esquentar. Ele só lê; não controla a placa.

Baixe o projeto **no computador** (botão verde **Code**, **Download ZIP**) e extraia:

- **Windows 10 e 11:** instale o [Python 3](https://www.python.org/downloads/) e clique duas vezes em `desktop/instalar-windows.bat`. O Windows pode avisar que o arquivo veio da internet.
- **Linux:** rode `desktop/instalar.sh`, sem `sudo`.

Na primeira vez ele pede o endereço do painel. O resto está no menu do botão direito. No GNOME, a bandeja precisa da extensão AppIndicator; o widget funciona sem ela. **O aplicativo ainda não foi testado num Windows de verdade**: conte se funcionou.

## Atualizações

No fim da página do painel há o botão **Procurar atualização** e a chave **Atualização automática**, que vem **desligada**. Ligada, a placa procura uma versão nova uma vez por dia.

- Só instala versões marcadas com a assinatura do autor, conferida na placa com a chave de `atualizar/assinantes`.
- Se a versão nova não responder, volta para a anterior.
- Não atualiza o driver da ventoinha, o leitor das memórias nem o aplicativo do computador. Se for preciso, o [CHANGELOG](CHANGELOG.md) avisa.
- Ligar a atualização automática é confiar no autor para instalar programas como administrador na sua placa. Na dúvida, deixe desligada.

## Atualizar o Linux, reiniciar e desligar

Em **Sistema Linux**, no fim da página ou no botão **Controles** do monitor.

- **Procurar atualizações** mostra a lista sem instalar nada. **Atualizar** roda `pacman -Syu` completo. Precisa do pacote `pacman-contrib`. Em outros sistemas aparecem só **Reiniciar** e **Desligar**.
- **Kernel, systemd ou Limine na lista?** Atualize com alguém perto da placa. Se ela não voltar, é preciso escolher outro kernel ou uma cópia do sistema na partida. O painel não faz cópia: no CachyOS com Btrfs, quem faz é o `snap-pac`.
- Pacotes do AUR não são atualizados.
- **Desligou, só liga no local.** O painel não consegue ligar a placa.
- **Quem pode:** o monitor da placa e as contas do Tailscale em `PAINEL_DONOS`. A rede de casa só com `PAINEL_CASA_SISTEMA=sim`, porque nela não há senha.

## Você roda IA na placa?

- **Sim:** com um servidor compatível com llama.cpp em `127.0.0.1:8080`, iniciado com `--metrics`, o painel mostra os tokens por segundo. Outro endereço: `PAINEL_IA=http://127.0.0.1:PORTA` em `/etc/bc250-painel.conf`. O painel lê só `/health` e `/metrics`, nunca as conversas.
- **Não:** não precisa fazer nada. O bloco de IA fica escondido.

## Custo da energia

Para ver o gasto em reais, coloque em `/etc/bc250-painel.conf` e reinicie com `sudo systemctl restart bc250-painel`:

```
PAINEL_KWH=0.95
PAINEL_EXTRA_W=40
```

- **`PAINEL_KWH`:** preço de 1 kWh com impostos. O jeito mais certo é dividir o total da conta de luz pelos kWh do mês.
- **`PAINEL_EXTRA_W`:** o sensor mede só o chip. Fonte, ventoinha, memórias e discos ficam de fora. Com uma tomada medidora, anote a potência dela e subtraia o "Consumo do chip" do mesmo instante. Em uma placa em repouso, a diferença foi de uns 40 W; a sua pode ser outra. Com a placa em carga a diferença pode crescer.
- Sem `PAINEL_KWH`, nada de custo aparece. Os valores são estimativas.

## Atalhos para outros programas da placa

Para ter um botão no alto do painel, crie `/etc/bc250-painel-atalhos.json`:

```json
[{"nome": "Meu programa", "local": "http://127.0.0.1:3000/", "url": "https://nome-da-placa.sua-rede.ts.net:8443/", "icone": "data:image/svg+xml;base64,..."}]
```

- `local`: endereço usado no monitor da placa. Precisa começar com `http://127.0.0.1:PORTA`.
- `url`: endereço usado nos outros aparelhos. Sem ele, o botão só aparece no monitor da placa, e vice-versa.
- `icone`: opcional, uma imagem pequena no formato `data:image/...`.

Até 6 atalhos. Basta recarregar a página. Aparelhos que só podem olhar não veem os atalhos. Quem estiver no mouse e teclado da placa abre o programa sem senha, a não ser que o próprio programa peça.

## Quem acessa

- **Rede local:** qualquer aparelho vê o painel **e pode mexer na ventoinha**. Para deixar só olhando, use `PAINEL_CASA_CONTROLA=nao` em `/etc/bc250-painel.conf` e reinicie o serviço `bc250-painel`. Se você usa `ufw`, o instalador abre a porta 8090 só para a sua rede.
- **Monitor da placa:** quem estiver no mouse e teclado pode controlar pelo botão **Controles**. Para deixar só olhando: `PAINEL_TELA_CONTROLA=nao`.
- **De fora:** `tailscale serve --bg --https=443 8090`. Em `PAINEL_DONOS`, liste as contas que podem controlar a ventoinha.
- **Não abra a porta 8090 para a internet.** O painel não tem senha.
- Ele mostra o nome dos programas, nunca os argumentos. Nenhum dado da placa é enviado para fora. As únicas conexões são com o GitHub, quando você procura atualização do painel ou liga a automática, e com os servidores do seu Linux, quando você procura atualização do sistema.

## Proteções da ventoinha

Nunca abaixo de 50%. Programada para ir a 100% com GPU em 80 °C, CPU em 86 °C ou memória em 84 °C. Volta ao automático se o programa morrer e a cada partida. O retorno ao automático foi testado; a subida por temperatura ainda não.

## Como funciona

| Serviço | Usuário | Função |
|---|---|---|
| `bc250-painel` | sem privilégio | lê os sensores a cada 2 s e serve a página |
| `bc250-memorias` | root, sem rede | lê as memórias a cada 5 s |
| `bc250-ventoinha` | root, sem rede | controla a ventoinha só quando alguém pede |
| `bc250-vrm` | root | opcional: carrega o driver dos reguladores depois da partida |
| `bc250-saude` | root, sem rede | lê a saúde do NVMe de hora em hora |
| `bc250-atualizar` | root | procura e instala versões assinadas, só quando você pede ou liga |
| `bc250-sistema` | root | atualiza o Linux, reinicia ou desliga, só quando você pede |
| `bc250-tela` | sem privilégio | opcional: tela cheia com cage e Qt WebEngine |

Só a biblioteca padrão do Python, sem dependência de JavaScript.

## Contato

Dúvidas, problemas e sugestões: abra uma [issue](https://github.com/dafsonic/bc-250-monitor/issues), assim a resposta ajuda todo mundo.

## Créditos

- Leitura das memórias: [pan-Rijovich](https://github.com/pan-Rijovich) e bc250-collective, na versão empacotada por [Snk-B/BC250-Cockpit-Pro](https://github.com/Snk-B/BC250-Cockpit-Pro) (MIT).
- Driver da ventoinha: [Fred78290/nct6687d](https://github.com/Fred78290/nct6687d) (GPL-2.0).
- Driver dos reguladores (VRM): [Hexxeh/bc250-vrm-dkms](https://github.com/Hexxeh/bc250-vrm-dkms) (GPL-2.0). A ideia de usá-lo no painel veio do BC250-Cockpit-Pro.

Os três são baixados na instalação, em versões fixadas, e não estão neste repositório. O código daqui é [MIT](LICENSE): pode usar, mudar e compartilhar, mantendo o aviso de licença. Feito com a ajuda do Claude Code.

---

## English

Live web dashboard for the AMD/ASRock BC-250 on Linux: temperatures of the **8 GDDR6 chips at their real board positions**, GPU, CPU, SoC, NVMe, chip power, network, disks, services, processes, and manual fan control. The interface is in Portuguese.

**Use at your own risk.** Tested on **one board only** (BIOS P3.00, CachyOS, kernels 7.3.9 and 7.4.0, GPU at 1000–1500 MHz). Reading memory temperatures loads a small temporary community payload into the SMU; it is gone after power-off. Do not run it alongside another SMU memory reader.

You need Python, git, a compiler, kernel headers and `cyan-skillfish-governor-smu`.

```sh
git clone https://github.com/dafsonic/bc-250-monitor
cd bc-250-monitor
memorias/preparar.sh      # optional: memory temperature reader
ventoinha/compilar.sh     # optional: fan control driver
vrm/preparar.sh           # optional: VRM telemetry driver, no wiring (needs dkms)
sudo ./instalar.sh        # then open http://BOARD-IP:8090
sudo ./instalar.sh vrm    # only if you ran vrm/preparar.sh; have someone near the board the first time
```

- Fullscreen kiosk on the board's own monitor (headless setups only): install `cage`, `qt6-declarative`, `qt6-webengine`, then `sudo ./instalar.sh tela`.
- **Tray icon and desktop widget** for your PC: run `desktop/instalar-windows.bat` (needs Python 3; not yet tested on real Windows) or `desktop/instalar.sh`.
- **Updates:** a button and an off-by-default auto-update switch at the bottom of the dashboard. Only signed releases are installed, with automatic rollback.
- **Linux updates, reboot and power off** from the dashboard (updates need `pacman` and `pacman-contrib`). Allowed only on the board's own monitor and for Tailscale accounts listed in `PAINEL_DONOS`; set `PAINEL_CASA_SISTEMA=sim` to allow your LAN. Have someone near the board for kernel updates; it cannot be powered on remotely.
- **Using an AI coding agent?** Point it at `AGENTS.md` and ask it to explain each `sudo` command before running it.
- **Shortcuts** to other apps on the board: list them in `/etc/bc250-painel-atalhos.json` (`nome`, `local`, `url`, `icone`; see the Portuguese section for an example).
- **Energy cost:** set `PAINEL_KWH` (price per kWh, shown as R$) and `PAINEL_EXTRA_W` (wall watts beyond the chip reading; about 40 W on one idle board) in `/etc/bc250-painel.conf`. Hidden when unset.
- **NVMe health:** install `smartmontools`; read hourly, no serial number stored.
- Uninstall: `sudo ./instalar.sh desfazer`. After a kernel update, run `ventoinha/compilar.sh` and `sudo ./instalar.sh` again.
- **There is no password.** Anyone on your LAN can view it and change the fan speed (50–100%). Set `PAINEL_CASA_CONTROLA=nao` in `/etc/bc250-painel.conf` for view-only. Never expose port 8090 to the internet; use Tailscale instead.
- **Contact:** open a [GitHub issue](https://github.com/dafsonic/bc-250-monitor/issues).
