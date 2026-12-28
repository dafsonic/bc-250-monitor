# Versões

## 1.9.1 (28/12/2026)

- **Correção:** o histórico dos gráficos e o custo da energia só eram gravados quando a placa desligava direito, e uma queda de energia apagava tudo desde o último desligamento. Agora são gravados a cada 5 minutos.

## 1.9.0 (27/12/2026)

- **Saúde do NVMe:** desgaste, horas de uso, erros e desligamentos sem aviso, lidos de hora em hora. O painel avisa se o disco começar a falhar. Precisa do pacote `smartmontools`; sem ele, nada muda.
- **Tensões:** linha de 3,3 V e bateria da BIOS, com aviso se saírem do normal.
- **Aviso de freio:** aparece no alto quando a própria placa informa que está reduzindo a velocidade para se proteger. Não foi visto em uso real: a placa testada não chegou a frear.
- **Entradas de tensão do chip de sensores, identificadas por teste em uma placa** (veja o README).

## 1.8.0 (27/12/2026)

- **Reguladores de tensão (VRM):** temperatura, tensão, corrente e potência dos reguladores da GPU e do processador, e a entrada de 12 V. Aparecem numa tabela, no desenho da placa, no gráfico e em cima da foto da frente. Sem fio e sem solda.
- É opcional e usa o driver [Hexxeh/bc250-vrm-dkms](https://github.com/Hexxeh/bc250-vrm-dkms). **Quem atualiza pelo botão do painel precisa rodar uma vez, no terminal:** instale o pacote `dkms`, baixe esta versão, rode `vrm/preparar.sh` e `sudo ./instalar.sh vrm`. Leia antes a parte "Reguladores de tensão" do README.
- Avisos no alto do painel quando um regulador esquentar ou a entrada de 12 V sair do normal.
- **Correção:** o README dizia que não dava para medir os VRMs. Dá, desde a versão 1.1.0 desse driver.

## 1.7.0 (27/12/2026)

- **Custo da energia:** o painel mostra o consumo estimado na tomada, quanto já foi gasto hoje e no mês, e quanto daria em 30 dias no ritmo das últimas 24 horas. É opcional: só aparece depois de informar o preço do kWh em `/etc/bc250-painel.conf` (veja o README).
- O sensor da placa mede só o chip. Com uma tomada medidora, dá para informar quantos watts o resto da placa gasta e chegar perto do valor real.
- **Barras do processador:** em telas largas, elas agora crescem junto com o cartão da GPU, sem o espaço vazio embaixo.

## 1.6.0 (26/12/2026)

- **Atalhos:** botões no alto do painel para abrir outros programas que rodam na placa, com nome e ícone seus. São escolhidos em `/etc/bc250-painel-atalhos.json` (veja o README). Sem esse arquivo, nada muda.
- No monitor da placa, o programa abre na mesma tela, com o botão **Voltar ao monitor**. Depois de 5 minutos sem uso, a tela volta sozinha ao painel. Só abrem endereços da própria placa.

## 1.5.0 (26/12/2026)

- **Uso da GPU visível no desenho da placa:** os quadradinhos dos núcleos agora acendem como um medidor, com a porcentagem escrita embaixo. É o uso total: o driver não informa o uso de cada núcleo, então os acesos não apontam núcleos específicos.
- A temperatura no meio do chip agora aparece com °C, para não ser confundida com porcentagem.

## 1.4.0 (26/12/2026)

- **Temas:** Escuro, Claro e **Foto da placa**, com cada temperatura em cima do chip real e um brilho laranja que cresce com o calor. A escolha fica guardada em cada aparelho.
- **Sensores novos:** SoC, cache L3 e o segundo sensor do NVMe.
- **Correção:** o sensor chamado de "Reguladores" agora é "Placa 2". Pelo desenho da placa, os dois sensores ficam lado a lado e nenhum mede os reguladores de tensão (VRM).

## 1.3.0 (25/12/2026)

- **Atualizar o Linux pelo painel** (Arch, CachyOS e outros com `pacman`): procurar, ver a lista e instalar, com o andamento na tela. Pacotes que mexem na partida ou na GPU vêm marcados. A placa nunca reinicia sozinha.
- **Botões Reiniciar e Desligar**, com confirmação.
- Esses botões só funcionam no monitor da placa e nas contas do Tailscale escritas em `PAINEL_DONOS`. Para liberar também a rede de casa: `PAINEL_CASA_SISTEMA=sim` em `/etc/bc250-painel.conf`.
- **Driver da ventoinha:** recompilado sozinho quando o kernel muda pelo painel. Para isso, rode uma vez `ventoinha/compilar.sh` e `sudo ./instalar.sh` desta versão.

## 1.2.0 (24/12/2026)

- **Monitor da placa:** o ponteiro do mouse aparece quando você mexe e some depois de 5 segundos parado. Antes ficava sempre escondido.
- **Botão Controles no monitor:** ventoinha, período dos gráficos e atualização, como no celular. Para deixar o monitor só olhando: `PAINEL_TELA_CONTROLA=nao` em `/etc/bc250-painel.conf`.

## 1.1.0 (24/12/2026)

- **Aplicativo para o computador** (Windows e Linux): ícone na bandeja e widget na área de trabalho.
- **Atualização pelo painel:** botão para procurar e instalar, e chave para atualizar sozinho. Vem desligada. Só aceita versões assinadas e volta à anterior se a nova não funcionar.
- O painel mostra o número da versão.
- Serviços que não existem na placa e o bloco de IA, quando não usado, ficam escondidos.
- Instruções para instalar com ajuda de uma IA ou à mão.

## 1.0.0 (24/12/2026)

- Primeira versão pública.
