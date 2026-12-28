#!/usr/bin/env python3
"""Painel da BC-250: coleta sensores e serve a pagina. So biblioteca padrao do Python.

Um unico coletor le tudo a cada PASSO segundos, nao importa quantas telas estejam abertas.
Aceita a rede de casa (enderecos privados) e, de fora, so o `tailscale serve`, que chega por 127.0.0.1.
"""
import collections
import glob
import ipaddress
import json
import os
import re
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORTA = int(os.environ.get('PAINEL_PORTA', 8090))
PASSO = 2.0
SALVA = float(os.environ.get('PAINEL_SALVA', 300))   # segundos entre gravacoes do historico no disco
WEB = Path(os.environ.get('PAINEL_WEB', Path(__file__).resolve().parent.parent / 'web'))
ESTADO = Path(os.environ.get('STATE_DIRECTORY', '/tmp')) / 'historico.json'
VENT = '/run/bc250-ventoinha/ctl'
ATUALIZADOR = '/run/bc250-atualizar/estado.json'
SISTEMA = '/run/bc250-sistema/estado.json'
BILHETE = Path(os.environ.get('RUNTIME_DIRECTORY', '/tmp')) / 'pedido-sistema'
SAUDE = '/run/bc250-saude/discos.json'
MEMORIAS = '/run/bc250-memory/telemetry'
IA = os.environ.get('PAINEL_IA', 'http://127.0.0.1:8080')
# Quem pode mexer na ventoinha pelo Tailscale: contas separadas por virgula. Vazio = qualquer pessoa da sua rede Tailscale.
DONOS = {x.strip().lower() for x in os.environ.get('PAINEL_DONOS', '').split(',') if x.strip()}
# 'nao' = a rede de casa so olha, sem controlar a ventoinha
CASA_CONTROLA = os.environ.get('PAINEL_CASA_CONTROLA', 'sim').lower() == 'sim'
# 'sim' = a rede de casa tambem pode atualizar o Linux, reiniciar e desligar. O padrao e nao, porque nela nao ha senha.
CASA_SISTEMA = os.environ.get('PAINEL_CASA_SISTEMA', 'nao').lower() == 'sim'
# 'nao' = quem esta no teclado e mouse da propria placa so olha
TELA_CONTROLA = os.environ.get('PAINEL_TELA_CONTROLA', 'sim').lower() == 'sim'
REDES = [ipaddress.ip_network(x) for x in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')]
# Atalhos para outros programas da placa: lista em JSON (veja o README). Sem o arquivo, nada aparece.
ATALHOS = os.environ.get('PAINEL_ATALHOS', '/etc/bc250-painel-atalhos.json')
def _numero(nome, maximo):
    try:
        v = float(os.environ.get(nome, '').strip().replace(',', '.'))
        return v if 0 < v <= maximo else None
    except ValueError:
        return None


# Custo da energia (veja o README). Sem PAINEL_KWH, o painel nao mostra custo.
KWH = _numero('PAINEL_KWH', 100)                    # preco de 1 kWh, com impostos
EXTRA_W = _numero('PAINEL_EXTRA_W', 300) or 0.0     # watts na tomada alem do chip: fonte, ventoinha, memorias, discos
CHIPS = ['U27', 'U29', 'U31', 'U33', 'U43', 'U41', 'U39', 'U37']
SERVICOS = [
    ('bc250-nucleos.service', 'Núcleos da GPU', 'libera 40 no boot e confere'),
    ('cyan-skillfish-governor-smu.service', 'Governor da GPU', '1000 a 1500 MHz'),
    ('bc250-memorias.service', 'Leitor das memórias', '8 chips GDDR6'),
    ('bc250-vrm.service', 'Leitor dos VRMs', 'reguladores de tensão'),
    ('bc250-ventoinha.service', 'Controle da ventoinha', 'automático ou manual'),
    ('bc250-ia.service', 'Servidor de IA', 'Qwen, só dentro da placa'),
    ('bc250-painel.service', 'Este painel', ''),
    ('bc250-tela.service', 'Tela do monitor', ''),
    ('tailscaled.service', 'Tailscale', 'acesso de fora'),
    ('sshd.service', 'SSH', 'terminal remoto'),
    ('ufw.service', 'Firewall', ''),
    ('NetworkManager.service', 'Rede', ''),
]


def ler(caminho, padrao=None):
    try:
        with open(caminho) as f:
            return f.read().strip()
    except (OSError, UnicodeDecodeError):
        return padrao


VERSAO = ler(Path(__file__).resolve().parent.parent / 'VERSION', '?')


def atalhos(tela):
    """[{'nome','url','icone'}]: 'local' (só no monitor da placa) ou 'url' (nos outros aparelhos). Entrada estranha é ignorada."""
    try:
        with open(ATALHOS) as f:
            itens = json.load(f)
        r = []
        for x in itens[:6]:
            url = x.get('local' if tela else 'url') or ''
            if isinstance(url, str) and re.match(r'http://127\.0\.0\.1:\d+(/|$)' if tela else r'https?://', url):
                ic = str(x.get('icone') or '')
                r.append({'nome': str(x.get('nome') or 'Atalho')[:24], 'url': url,
                          'icone': ic if ic.startswith('data:image/') and len(ic) < 60000 else ''})
        return r
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        return []


def atualizacao():
    try:
        d = json.loads(ler(ATUALIZADOR) or '{}')
    except ValueError:
        d = {}
    return {**d, 'auto': ler(ESTADO.with_name('auto')) == 'sim', 'pedido': ESTADO.with_name('pedido').exists(),
            'instalado': os.path.exists('/etc/systemd/system/bc250-atualizar.path')}


def sistema(lista=False):
    try:
        d = json.loads(ler(SISTEMA) or '{}')
    except ValueError:
        d = {}
    p = d.pop('pacotes', None) or []
    if lista:
        return {'pacotes': p}
    pedido = BILHETE.exists()
    return {**d, 'n': len(p), 'delicados': sum(1 for x in p if x[3]), 'pedido': pedido,
            'ocupado': pedido or d.get('estado') in ('procurando', 'atualizando', 'reiniciando', 'desligando'),
            'instalado': os.path.exists('/etc/systemd/system/bc250-sistema.path'), 'pacman': os.path.exists('/usr/bin/pacman')}


def num(caminho, div=1, casas=1):
    try:
        return round(int(ler(caminho)) / div, casas)
    except (TypeError, ValueError):
        return None


def hwmon(prefixo):
    for d in glob.glob('/sys/class/hwmon/hwmon*'):
        if (ler(d + '/name') or '').startswith(prefixo):
            return d
    return None


def gpu_metrics(placa):
    """Tabela v2.2 do driver. A potencia dela estoura acima de 65,5 W, por isso nao e usada."""
    try:
        with open(placa + '/gpu_metrics', 'rb') as f:
            b = f.read()
        tam, fmt, rev = struct.unpack_from('<HBB', b, 0)
        if (fmt, rev) != (2, 2):
            return {}
        gfx, soc, *nucleos = struct.unpack_from('<10H', b, 4)
        l3 = [v for v in struct.unpack_from('<2H', b, 24) if v not in (0, 0xffff)]
        uso, = struct.unpack_from('<H', b, 28)
        clk, _soc, mem = struct.unpack_from('<3H', b, 64)
        bom = lambda v, d: round(v / d, 1) if v != 0xffff else None
        return {'temp': bom(gfx, 100), 'soc': bom(soc, 100), 'l3': bom(max(l3), 100) if l3 else None, 'uso': bom(uso, 100), 'freio': struct.unpack_from('<I', b, 108)[0] not in (0, 0xffffffff), 'mhz': clk, 'mem_mhz': mem,
                'nucleos_c': [bom(v, 100) for v in nucleos if v != 0xffff]}
    except (OSError, struct.error):
        return {}


def memorias():
    vazio = {'ok': False, 'motivo': 'leitor desligado', 'chips': None}
    t = ler(MEMORIAS)
    if not t:
        return vazio
    l = t.split('\n') + [''] * 5
    if l[0] != 'BC250_MEMORY_V1':
        return vazio
    try:
        idade = time.clock_gettime(time.CLOCK_BOOTTIME) - float(l[1])
        if l[2] != 'ok':
            return {**vazio, 'motivo': {'starting': 'iniciando', 'stopped': 'leitor desligado'}.get(l[2], 'falha: ' + l[4][:120])}
        if idade > 20:
            return {**vazio, 'motivo': 'leitura parada'}
        v = [(int(x) & 255) * 2 - 40 for x in l[3].split()]
        if len(v) != 8:
            return vazio
        return {'ok': True, 'chips': v, 'max': max(v), 'media': round(sum(v) / 8, 1), 'quente': CHIPS[v.index(max(v))]}
    except ValueError:
        return vazio


class Vrm:
    """Reguladores de tensao, pelo driver bc250_vrm (opcional). So leitura; volts x amperes da a potencia."""
    CAMPOS = (('gpu', 'c', 'temp2'), ('gpu', 'v', 'in2'), ('gpu', 'a', 'curr2'), ('cpu', 'c', 'temp1'), ('cpu', 'v', 'in1'), ('cpu', 'a', 'curr1'))

    def __init__(self):
        self.bom, self.quando, self.falhas, self.pausa = None, 0, 0, 0

    def ler(self):
        agora, d = time.monotonic(), hwmon('bc250_vrm')
        if not d:
            self.bom = None
            return None
        if agora >= self.pausa:
            r = {'ok': True, 'gpu': {}, 'cpu': {}, 'vin': num(d + '/in0_input', 1000, 2)}
            certo = r['vin'] is not None
            for quem, o, arq in self.CAMPOS:
                v = num(f'{d}/{arq}_input', 1000, 3) if certo else None
                if v is None:                         # para na primeira falha, para nao insistir com o chip
                    certo = False
                    break
                r[quem][o] = max(0.0, v)
            if certo and 5 < r['vin'] < 20 and all(0 < r[q]['c'] < 150 for q in ('gpu', 'cpu')):
                for q in ('gpu', 'cpu'):
                    r[q]['w'] = round(r[q]['v'] * r[q]['a'], 1)
                self.bom, self.quando, self.falhas = r, agora, 0
                return r
            self.falhas += 1
            if self.falhas >= 3:
                self.pausa, self.falhas = agora + 60, 0
        # uma leitura perdida nao faz o numero piscar: vale a ultima por ate 6 s
        return self.bom if self.bom and agora - self.quando < 6 else {'ok': False}


VRM = Vrm()


def rodar(*cmd, t=4):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=t, env={**os.environ, 'LC_ALL': 'C'}).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ''


def servicos():
    campos = 'Id,LoadState,ActiveState,SubState,MemoryCurrent,ActiveEnterTimestampMonotonic,UnitFileState,NRestarts'
    por = {}
    for bloco in rodar('systemctl', 'show', '-p', campos, *[s[0] for s in SERVICOS]).split('\n\n'):
        d = dict(x.split('=', 1) for x in bloco.strip().splitlines() if '=' in x)
        por[d.get('Id')] = d
    agora = time.clock_gettime(time.CLOCK_MONOTONIC)
    out = []
    for uid, nome, nota in SERVICOS:
        d = por.get(uid, {})
        ativo = d.get('ActiveState')
        if d.get('LoadState') != 'loaded':
            est = 'ausente'
        elif ativo == 'active':
            est = 'ok'
        elif ativo == 'failed':
            est = 'falha'
        elif ativo in ('activating', 'reloading', 'deactivating'):
            est = 'mudando'
        else:
            est = 'parado'
        mem = d.get('MemoryCurrent', '')
        ini = d.get('ActiveEnterTimestampMonotonic', '0')
        out.append({'id': uid, 'nome': nome, 'nota': nota, 'estado': est,
                    'mem': int(mem) if mem.isdigit() and int(mem) < 1 << 60 and est == 'ok' and uid != 'bc250-tela.service' else None,   # a tela roda em outra sessao; o numero daria errado
                    'ha': int(agora - int(ini) / 1e6) if est == 'ok' and ini.isdigit() else None,
                    'reinicios': int(d.get('NRestarts') or 0) if (d.get('NRestarts') or '0').isdigit() else 0})
    falhas = [x.split()[0] for x in rodar('systemctl', '--failed', '--no-legend', '--plain').splitlines() if x.split()]
    return out, falhas


def alertas_kernel():
    """Conta so problemas de GPU/disco/memoria deste boot. Os avisos de video do arranque sao normais nesta placa."""
    n, ult = 0, None
    padrao = re.compile(r'ring .*timeout|gpu reset|page fault|gpu hang|Failed to export SMU|I/O error|Out of memory|btrfs.*(error|corrupt)|nvme.*(timeout|abort)', re.I)
    for l in rodar('journalctl', '-k', '-b', '-o', 'short-iso', '--no-pager', '-q', t=10).splitlines():
        if padrao.search(l) and 'RDSEED' not in l:
            n += 1
            ult = l[:16].replace('T', ' ') + ' ' + l.split('kernel:', 1)[-1].strip()[:140]
    return {'n': n, 'ultimo': ult}


def partidas():
    out = []
    for l in (ler('/var/lib/bc250-nucleos/partidas.log') or '').splitlines()[-40:]:
        m = re.match(r'(\S+ \S+) boot=(\S+) (.*)', l)
        if m:
            t = m[3]
            k = re.match(r'OK: (\d+)', t)
            out.append({'quando': m[1], 'ok': bool(k), 'nucleos': int(k[1]) if k else None, 'texto': re.sub(r', assinatura \w+', '', t)[:160]})
    return out[-6:][::-1]


BATERIA = {'v': None}


def tensoes(nct):
    """3,3 V e bateria da BIOS. So com o nct6683: no nct6687 (ventoinha manual) os nomes das entradas sao os de outras placas."""
    r = {'v33': None, 'bateria': BATERIA['v']}
    if nct and os.path.basename(os.path.realpath(nct + '/device/driver')) == 'nct6683':
        for f in glob.glob(nct + '/in*_label'):
            q = {'VSB': 'v33', 'VBAT': 'bateria'}.get(ler(f))
            if q:
                r[q] = num(f.replace('_label', '_input'), 1000, 2)
        BATERIA['v'] = r['bateria']
    return r


def discos():
    try:
        saude = json.loads(ler(SAUDE) or '{}')
        saude = saude['discos'] if time.time() - saude['quando'] < 3 * 3600 else {}
    except (ValueError, KeyError, TypeError):
        saude = {}
    montados = collections.defaultdict(list)
    for l in (ler('/proc/mounts') or '').splitlines():
        dev, ponto, tipo = l.split()[:3]
        if dev.startswith('/dev/'):
            montados[os.path.basename(os.path.realpath(dev))].append((ponto.replace('\\040', ' '), tipo))
    out = []
    for d in sorted(glob.glob('/sys/block/*')):
        n = os.path.basename(d)
        if n.startswith(('loop', 'ram', 'zram', 'dm-')) or not int(ler(d + '/size') or 0):
            continue
        partes = []
        for p in sorted(glob.glob(f'{d}/{n}*')):
            pn = os.path.basename(p)
            tam = int(ler(p + '/size') or 0) * 512
            if tam < 1 << 30:
                continue
            item = {'nome': pn, 'tam': tam, 'ponto': None, 'usado': None, 'livre': None}
            if montados.get(pn):
                pontos = [x[0] for x in montados[pn]]
                item['ponto'] = '/' if '/' in pontos else min(pontos, key=len)
                try:
                    s = os.statvfs(item['ponto'])
                    item.update(tam=s.f_blocks * s.f_frsize, livre=s.f_bavail * s.f_frsize,
                                usado=(s.f_blocks - s.f_bfree) * s.f_frsize)
                except OSError:
                    pass
            partes.append(item)
        hw = glob.glob(d + '/device/hwmon*/temp1_input') + glob.glob(d + '/device/device/hwmon*/temp1_input')
        out.append({'nome': n, 'modelo': (ler(d + '/device/model') or n).strip(), 'usb': '/usb' in os.path.realpath(d),
                    'tam': int(ler(d + '/size')) * 512, 'partes': partes, 'saude': saude.get(n), 'temp': num(hw[0], 1000) if hw else None})
    return out


def ia_estado(ant):
    """/health e /metrics do servidor de IA. So numeros; nunca le conversas."""
    try:
        with urllib.request.urlopen(IA + '/health', timeout=1) as r:
            r.read(2000)
    except Exception:
        return {'ligado': False}
    d = {'ligado': True, 'metricas': False, '_t': time.monotonic()}
    try:
        with urllib.request.urlopen(IA + '/metrics', timeout=1) as r:
            t = r.read(400000).decode()
    except Exception:
        return d
    m = {k.split(':', 1)[1]: float(v) for k, v in re.findall(r'^(llamacpp:\w+) ([\d.eE+-]+)$', t, re.M)}
    d.update(metricas=True, ativos=m.get('requests_processing'), gerados=m.get('tokens_predicted_total'), lidos=m.get('prompt_tokens_total'))
    # Os contadores so andam quando uma resposta termina: a velocidade e a da ultima resposta, guardada ate a proxima.
    d['_seg'] = m.get('tokens_predicted_seconds_total')
    d['ger_s'] = (ant or {}).get('ger_s')
    if ant and ant.get('_seg') is not None and d['_seg'] is not None and d['gerados'] is not None:
        dg, ds = d['gerados'] - (ant.get('gerados') or 0), d['_seg'] - ant['_seg']
        if dg > 0 and ds > 0:
            d['ger_s'] = round(dg / ds, 1)
    return d


def ventoinha(pedido=None):
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(25 if pedido else 2)
            s.connect(VENT)
            s.sendall((json.dumps(pedido or {}) + '\n').encode())
            return json.loads(s.makefile().readline() or '{}')
    except (OSError, ValueError):
        return {'disponivel': False, 'motivo': 'serviço da ventoinha desligado'}


class Coletor:
    CURVAS = ('gpu_c', 'cpu_c', 'mem_c', 'nvme_c', 'mobo_c', 'watts', 'gpu_uso', 'cpu_uso', 'ram', 'rpm', 'desce', 'sobe', 'le', 'grava', 'vrm_c')

    def __init__(self):
        self.atual = {}
        self.cond = threading.Condition()
        self.curto = collections.deque(maxlen=1800)   # 1 h, a cada 2 s
        self.longo = collections.deque(maxlen=1440)   # 24 h, a cada 1 min
        self.minuto = []
        self.lento = {}
        self.wh = 0.0
        self.trava = threading.Lock()
        self.dias = {}                                # 'AAAA-MM-DD': [Wh do chip, segundos ligada]
        self.boot = ler('/proc/sys/kernel/random/boot_id')
        try:
            h = json.loads(ESTADO.read_text())
            limite = time.time() - 86400
            n = len(self.CURVAS) + 1                      # versao anterior: faltam as curvas novas, no fim da linha
            self.longo.extend([x + [None] * (n - len(x)) for x in h['longo'] if x[0] > limite and 15 <= len(x) <= n])
            if isinstance(h.get('dias'), dict):
                self.dias = {k: [float(v[0]), float(v[1])] for k, v in h['dias'].items()}
            else:                                         # versao anterior: aproveita as ultimas 24 h
                antes = 0
                for x in self.longo:                      # uma linha por minuto, mais ou menos: vale o tempo real entre elas
                    self.soma_dia(x[0], x[6] or 0, x[0] - antes if 0 < x[0] - antes < 180 else 60)
                    antes = x[0]
            if h.get('boot') == self.boot:
                self.wh = h.get('wh', 0.0)
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def soma_dia(self, t, watts, dt):
        d = self.dias.setdefault(time.strftime('%Y-%m-%d', time.localtime(t)), [0.0, 0.0])
        d[0] += watts * dt / 3600
        d[1] += dt
        while len(self.dias) > 400:
            del self.dias[min(self.dias)]

    def custo(self):
        """energia na tomada (kWh): a do chip mais EXTRA_W pelo tempo ligada"""
        if not KWH:
            return None
        hoje = time.strftime('%Y-%m-%d')
        kwh = lambda q: round(sum(self.dias[k][0] + EXTRA_W * self.dias[k][1] / 3600 for k in q) / 1000, 4)
        mes = sorted(k for k in self.dias if k[:7] == hoje[:7])
        w = [x[6] for x in list(self.longo) if x[6] is not None]
        return {'kwh': KWH, 'extra_w': EXTRA_W, 'hoje': kwh([k for k in mes if k == hoje]), 'mes': kwh(mes), 'desde': mes[0] if mes else hoje,
                'media_w': round(sum(w) / len(w) + EXTRA_W, 1) if w else None}

    def salvar(self):
        try:
            with self.trava:                          # o laco lento e o fim do programa podem salvar ao mesmo tempo
                tmp = ESTADO.with_suffix('.tmp')
                with open(tmp, 'w') as f:
                    f.write(json.dumps({'boot': self.boot, 'wh': self.wh, 'dias': dict(self.dias), 'longo': list(self.longo)}))
                    f.flush()
                    os.fsync(f.fileno())              # se faltar luz, fica o arquivo velho ou o novo, nunca um pela metade
                os.replace(tmp, ESTADO)
        except (OSError, RuntimeError) as e:
            print('nao salvei o historico:', e, file=sys.stderr)

    # ---- partes lentas, em outra linha de execucao, para nunca atrasar os sensores
    def laco_lento(self):
        n, salvo = 0, time.monotonic()
        while True:
            novo = {}
            try:
                novo['servicos'], novo['falhas'] = servicos()
                novo['ia'] = ia_estado(self.lento.get('ia'))
                novo['vent'] = ventoinha()
                if n % 6 == 0:
                    novo['discos'] = discos()
                    novo['partidas'] = partidas()
                    novo['ts'] = self.tailscale()
                if n % 12 == 0:
                    novo['kernel'] = alertas_kernel()
            except Exception as e:  # um sensor com defeito nao pode derrubar o painel
                print('laco lento:', repr(e), file=sys.stderr)
            self.lento = {**self.lento, **novo}
            n += 1
            if time.monotonic() - salvo >= SALVA:         # nao depender so do desligamento: pode faltar luz
                self.salvar()
                salvo = time.monotonic()
            time.sleep(5)

    @staticmethod
    def tailscale():
        try:
            d = json.loads(rodar('tailscale', 'status', '--json') or '{}')
            pares = (d.get('Peer') or {}).values()
            return {'estado': d.get('BackendState'), 'nome': (d.get('Self') or {}).get('HostName'),
                    'ip': ((d.get('Self') or {}).get('TailscaleIPs') or [None])[0],
                    'online': sum(1 for p in pares if p.get('Online')), 'total': len(pares)}
        except ValueError:
            return {}

    # ---- contadores
    @staticmethod
    def cont_cpu():
        return [list(map(int, l.split()[1:9])) for l in ler('/proc/stat').splitlines() if l.startswith('cpu')]

    @staticmethod
    def cont_rede():
        r = {}
        for l in ler('/proc/net/dev').splitlines()[2:]:
            n, v = l.split(':', 1)
            n, v = n.strip(), v.split()
            if n != 'lo' and not n.startswith(('veth', 'br-', 'docker')):
                r[n] = (int(v[0]), int(v[8]))
        return r

    @staticmethod
    def cont_disco():
        r = {}
        for l in ler('/proc/diskstats').splitlines():
            v = l.split()
            if re.fullmatch(r'nvme\d+n\d+|sd[a-z]+', v[2]):
                r[v[2]] = (int(v[5]) * 512, int(v[9]) * 512, int(v[12]))
        return r

    @staticmethod
    def cont_proc():
        r, pag = {}, os.sysconf('SC_PAGE_SIZE')
        for p in glob.glob('/proc/[0-9]*/stat'):
            t = ler(p)
            if not t:
                continue
            a, b = t.index('('), t.rindex(')')
            v = t[b + 2:].split()
            rss = int(v[21]) * pag
            if rss:
                r[int(t[:a])] = (t[a + 1:b], int(v[11]) + int(v[12]), rss)
        return r

    def laco(self):
        placa = next((d for d in glob.glob('/sys/class/drm/card[0-9]/device') if ler(d + '/device') == '0x13fe'), '/sys/class/drm/card1/device')
        cpu0, rede0, disco0, proc0, t0 = self.cont_cpu(), self.cont_rede(), self.cont_disco(), self.cont_proc(), time.monotonic()
        hz, volta = os.sysconf('SC_CLK_TCK'), 0
        prox = time.monotonic() + PASSO
        topo = []
        while True:
            time.sleep(max(0.05, prox - time.monotonic()))
            prox = max(prox + PASSO, time.monotonic() + 0.5)
            try:
                t1 = time.monotonic()
                dt = t1 - t0
                cpu1, rede1, disco1 = self.cont_cpu(), self.cont_rede(), self.cont_disco()

                def uso(a, b):
                    tot = sum(b) - sum(a)
                    return round(100 * (1 - (b[3] + b[4] - a[3] - a[4]) / tot), 1) if tot > 0 else 0.0
                usos = [max(0.0, uso(a, b)) for a, b in zip(cpu0, cpu1)]
                taxa = lambda a, b: max(0, round((b - a) / dt))
                rede = {n: {'desce': taxa(rede0.get(n, v)[0], v[0]), 'sobe': taxa(rede0.get(n, v)[1], v[1]), 'rx': v[0], 'tx': v[1]} for n, v in rede1.items()}
                disco = {n: {'le': taxa(disco0.get(n, v)[0], v[0]), 'grava': taxa(disco0.get(n, v)[1], v[1]),
                             'ocupado': min(100, round((v[2] - disco0.get(n, v)[2]) / dt / 10)), 'lido': v[0], 'gravado': v[1]} for n, v in disco1.items()}
                if volta % 2 == 0:
                    proc1, dtp = self.cont_proc(), PASSO * 2 if volta else dt
                    soma = collections.defaultdict(lambda: [0, 0, 0])
                    for pid, (n, c, rss) in proc1.items():
                        a = proc0.get(pid)
                        s = soma[n]
                        s[0] += (c - a[1]) if a and a[0] == n else 0
                        s[1] += rss
                        s[2] += 1
                    topo = sorted(({'nome': n, 'cpu': round(100 * s[0] / hz / dtp, 1), 'mem': s[1], 'n': s[2]} for n, s in soma.items()),
                                  key=lambda x: (-round(x['cpu']), -x['mem']))[:8]
                    proc0 = proc1
                cpu0, rede0, disco0, t0 = cpu1, rede1, disco1, t1
                volta += 1

                nct, k10, amd, nv = hwmon('nct66'), hwmon('k10temp'), hwmon('amdgpu'), hwmon('nvme')
                gm = gpu_metrics(placa)
                watts = num(f'{amd}/power1_input', 1e6) if amd else None
                self.wh += (watts or 0) * dt / 3600
                self.soma_dia(time.time(), watts or 0, dt)
                m = {l.split(':')[0]: int(l.split()[1]) * 1024 for l in ler('/proc/meminfo').splitlines()}
                placa_t = self.temps_placa(nct)
                mobo = [t['c'] for t in placa_t]
                mem, vrm = memorias(), VRM.ler()
                fans = [r for r in (num(f, 1, 0) for f in sorted(glob.glob(f'{nct}/fan*_input'))) if r] if nct else []
                pw = [num(f, 1, 0) for f in sorted(glob.glob(f'{nct}/pwm[0-9]'))] if nct else []
                wifi = re.search(r'^\s*\w+: \d+\s+\S+\s+(-?\d+)', ler('/proc/net/wireless') or '', re.M)
                fisicas = [v for n, v in rede.items() if not n.startswith(('tailscale', 'tun', 'wg'))]
                nucleos = ler('/run/bc250-nucleos/nucleos')
                agora = {
                    't': round(time.time(), 1), 'ligada': int(float(ler('/proc/uptime').split()[0])), 'nome': socket.gethostname(),
                    'gpu': {**gm, 'mv': num(f'{amd}/in0_input', 1, 0) if amd else None,
                            'nucleos': int(nucleos) if (nucleos or '').isdigit() else None,
                            'gtt': num(placa + '/mem_info_gtt_used', 1, 0), 'gtt_total': num(placa + '/mem_info_gtt_total', 1, 0),
                            'vram': num(placa + '/mem_info_vram_used', 1, 0), 'vram_total': num(placa + '/mem_info_vram_total', 1, 0)},
                    'cpu': {'temp': num(f'{k10}/temp1_input', 1000) if k10 else None, 'uso': usos[0], 'fios': usos[1:],
                            'mhz': [round(int(ler(f) or 0) / 1000) for f in sorted(glob.glob('/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq'), key=lambda x: int(re.search(r'cpu(\d+)/', x)[1]))],
                            'nucleos_c': gm.get('nucleos_c'), 'carga': [float(x) for x in ler('/proc/loadavg').split()[:3]]},
                    'mem': {**mem, 'nomes': CHIPS}, 'vrm': vrm,
                    'ram': {'total': m['MemTotal'], 'livre': m['MemAvailable'], 'cache': m['Cached'], 'swap': m['SwapTotal'] - m['SwapFree'], 'swap_total': m['SwapTotal']},
                    'placa': placa_t, 'tensoes': tensoes(nct), 'nvme_c': num(f'{nv}/temp1_input', 1000) if nv else None,
                    'nvme2_c': (num(f'{nv}/temp3_input', 1000) or num(f'{nv}/temp2_input', 1000)) if nv else None,
                    'fan': {'rpm': fans, 'pwm': pw[1] if len(pw) > 1 else None},
                    'watts': watts, 'wh': round(self.wh, 1), 'custo': self.custo(), 'rede': rede, 'wifi': int(wifi[1]) if wifi else None, 'disco': disco, 'topo': topo,
                    **{k: v for k, v in self.lento.items()},
                    'versao': VERSAO, 'atualizacao': atualizacao(), 'sistema': sistema(),
                }
                if agora.get('ia'):
                    agora['ia'] = {k: v for k, v in agora['ia'].items() if k[0] != '_'}
                linha = [agora['t'], gm.get('temp'), agora['cpu']['temp'], mem.get('max'), agora['nvme_c'], max(mobo) if mobo else None, watts,
                         gm.get('uso'), usos[0], round(100 * (1 - m['MemAvailable'] / m['MemTotal']), 1), fans[0] if fans else None,
                         sum(v['desce'] for v in fisicas), sum(v['sobe'] for v in fisicas), sum(v['le'] for v in disco.values()), sum(v['grava'] for v in disco.values()),
                         max(vrm['gpu']['c'], vrm['cpu']['c']) if vrm and vrm['ok'] else None]
                self.curto.append(linha)
                self.minuto.append(linha)
                if linha[0] - self.minuto[0][0] >= 60:
                    med = lambda i: (lambda v: round(sum(v) / len(v), 1) if v else None)([x[i] for x in self.minuto if x[i] is not None])
                    self.longo.append([linha[0]] + [med(i) for i in range(1, len(linha))])
                    self.minuto = []
                agora['linha'] = linha
                with self.cond:
                    self.atual = agora
                    self.cond.notify_all()
            except Exception as e:
                print('coleta:', repr(e), file=sys.stderr)

    @staticmethod
    def temps_placa(nct):
        """Termistores soldados na placa. Os dois drivers (nct6683 e nct6687) dao nomes diferentes as mesmas entradas.
        No desenho da comunidade ficam lado a lado, perto do chip de sensores: nenhum mede os reguladores (VRM)."""
        if not nct:
            return []
        out = []
        for f in sorted(glob.glob(nct + '/temp*_input')):
            v, r = num(f, 1000), ler(f.replace('_input', '_label')) or ''
            i = re.search(r'temp(\d+)_', f)[1]
            if v and 5 < v < 125 and 'TSI' not in r and not r.upper().startswith('CPU'):
                nome = {'Thermistor 14': 'Placa 1', 'Thermistor 15': 'Placa 2', 'System': 'Placa 1', 'VRM MOS': 'Placa 2'}.get(r, r or 'Sensor ' + i)
                out.append({'nome': nome, 'c': v})
        return out[:4]


C = Coletor()
VISTAS = threading.BoundedSemaphore(24)
TIPOS = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
         '.svg': 'image/svg+xml', '.webmanifest': 'application/manifest+json', '.png': 'image/png', '.jpg': 'image/jpeg'}


class Pagina(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    server_version = 'painel'
    sys_version = ''
    timeout = 60

    def log_message(self, *a):
        pass

    def responde(self, cod, corpo, tipo='application/json', extra=()):
        self.send_response(cod)
        self.send_header('Content-Type', tipo)
        self.send_header('Content-Length', str(len(corpo)))
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(corpo)

    def json(self, d, cod=200):
        self.responde(cod, json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode())

    def origem(self):
        """'local' (127.0.0.1: monitor ou tailscale serve), 'casa' (rede privada) ou None (recusar)."""
        ip = ipaddress.ip_address(self.client_address[0])
        return 'local' if ip.is_loopback else 'casa' if any(ip in r for r in REDES) else None

    def aceita(self):
        # So nomes conhecidos no Host: impede que um site de fora aponte o proprio nome para a placa e leia o painel.
        h = re.sub(r':\d+$', '', self.headers.get('Host') or '').lower()
        nome = socket.gethostname().lower()
        bom = h in ('localhost', nome, nome + '.local', nome + '.lan', nome + '.home') or h.endswith('.ts.net') or re.fullmatch(r'\d{1,3}(\.\d{1,3}){3}', h)
        if bom and self.origem():
            return True
        self.close_connection = True
        self.responde(403, b'recusado', 'text/plain')
        return False

    def pode_controlar(self):
        # O `tailscale serve` apaga esse cabecalho se vier de fora e o preenche com a conta de quem acessa; por isso
        # ele so vale quando chega por 127.0.0.1.
        if self.origem() == 'casa':
            return CASA_CONTROLA
        # Monitor da propria placa: chega direto, com o endereco local e sem nenhuma marca de intermediario (o tailscale serve sempre deixa).
        if self.origem() == 'local' and not any(k.lower().startswith(('x-forwarded', 'tailscale-', 'forwarded', 'via')) for k in self.headers.keys()):
            return TELA_CONTROLA and self.headers.get('Host') in (f'127.0.0.1:{PORTA}', f'localhost:{PORTA}')
        quem = (self.headers.get('Tailscale-User-Login') or '').lower()
        return self.origem() == 'local' and bool(quem) and (not DONOS or quem in DONOS)

    def na_tela(self):
        return self.origem() == 'local' and self.headers.get('Host') in (f'127.0.0.1:{PORTA}', f'localhost:{PORTA}') and not any(
            k.lower().startswith(('x-forwarded', 'tailscale-', 'forwarded', 'via')) for k in self.headers.keys())

    def pode_sistema(self):
        # Atualizar, reiniciar e desligar: monitor da placa ou conta do Tailscale escrita em PAINEL_DONOS.
        if not self.pode_controlar():
            return False
        if self.origem() == 'casa':
            return CASA_SISTEMA
        return bool(DONOS) or not self.headers.get('Tailscale-User-Login')

    def do_GET(self):
        if not self.aceita():
            return None
        p = self.path.split('?')[0]
        if p == '/api/agora':
            return self.json({**C.atual, 'controle': self.pode_controlar(), 'manda': self.pode_sistema()})
        if p == '/api/historico':
            longo = 'longo' in self.path
            dados = list(C.longo if longo else C.curto)
            return self.json({'campos': ('t',) + C.CURVAS, 'linhas': dados})
        if p == '/api/atalhos':
            return self.json(atalhos(self.na_tela()) if self.pode_controlar() else [])
        if p == '/api/sistema':
            return self.json(sistema(True)) if self.pode_sistema() else self.json({'erro': 'Este aparelho só pode olhar.'}, 403)
        if p == '/api/fluxo':
            return self.fluxo()
        nome = 'index.html' if p == '/' else p.lstrip('/')
        arq = WEB / nome
        if '/' in nome or nome.startswith('.') or arq.suffix not in TIPOS or not arq.is_file():
            return self.responde(404, b'nao existe', 'text/plain')
        self.responde(200, arq.read_bytes(), TIPOS[arq.suffix])

    do_HEAD = do_GET

    def fluxo(self):
        if not VISTAS.acquire(blocking=False):
            return self.responde(503, b'telas demais abertas', 'text/plain')
        try:
            self.close_connection = True
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Accel-Buffering', 'no')
            self.end_headers()
            ctl, manda, ult = self.pode_controlar(), self.pode_sistema(), None
            while True:
                with C.cond:
                    C.cond.wait_for(lambda: C.atual.get('t') != ult, timeout=15)
                    d = C.atual
                if d.get('t') == ult:
                    self.wfile.write(b': vivo\n\n')
                else:
                    ult = d.get('t')
                    self.wfile.write(b'data: ' + json.dumps({**d, 'controle': ctl, 'manda': manda}, ensure_ascii=False, separators=(',', ':')).encode() + b'\n\n')
                self.wfile.flush()
        except (OSError, ValueError):
            pass
        finally:
            VISTAS.release()

    def atualizar(self, d):
        # O painel nao tem privilegio: so deixa um bilhete, e o servico bc250-atualizar (root) decide e confere a assinatura.
        nome, texto = {'verificar': ('pedido', 'verificar'), 'instalar': ('pedido', 'instalar'),
                       'ligar': ('auto', 'sim'), 'desligar': ('auto', 'nao')}[d['acao']]
        try:
            tmp = ESTADO.with_name(nome + '.tmp')
            tmp.write_text(texto)
            os.replace(tmp, ESTADO.with_name(nome))
        except OSError:
            return self.json({'erro': 'Não consegui gravar o pedido.'}, 500)
        self.json(atualizacao())

    def sistema(self, d):
        # Como em atualizar(): so um bilhete com uma de quatro palavras; quem age e o servico bc250-sistema (root).
        acao = {k: k for k in ('verificar', 'atualizar', 'reiniciar', 'desligar')}[d['acao']]
        s = sistema()
        if not s['instalado']:
            return self.json({'erro': 'Serviço não instalado.'}, 409)
        if s['ocupado'] or atualizacao().get('estado') == 'instalando':
            return self.json({'erro': 'A placa está ocupada com outro pedido. Espere terminar.'}, 409)
        if acao in ('reiniciar', 'desligar') and s.get('risco') and d.get('mesmo_assim') is not True:
            return self.json({'erro': 'A última atualização deu erro. Confira antes de reiniciar ou desligar.'}, 409)
        try:
            tmp = BILHETE.with_suffix('.tmp')
            tmp.write_text(json.dumps({'acao': acao, 'quando': time.clock_gettime(time.CLOCK_BOOTTIME)}))
            os.replace(tmp, BILHETE)
        except OSError:
            return self.json({'erro': 'Não consegui gravar o pedido.'}, 500)
        print('pedido ao sistema:', acao, flush=True)
        self.json(sistema())

    def do_POST(self):
        self.close_connection = True
        if not self.aceita():
            return None
        if self.path not in ('/api/ventoinha', '/api/atualizacao', '/api/sistema'):
            return self.json({'erro': 'nao existe'}, 404)
        if not (self.pode_sistema() if self.path == '/api/sistema' else self.pode_controlar()):
            return self.json({'erro': 'Este aparelho só pode olhar.'}, 403)
        # contra pagina de terceiros: cabecalho proprio (exige permissao CORS, que nunca damos) e mesma origem
        orig = self.headers.get('Origin', '')
        if self.headers.get('X-Painel') != '1' or orig.split('://')[-1] != self.headers.get('Host', '-'):
            return self.json({'erro': 'pedido recusado'}, 403)
        try:
            n = int(self.headers.get('Content-Length') or 0)
            d = json.loads(self.rfile.read(n)) if 0 < n < 200 else {}
            if self.path == '/api/atualizacao':
                return self.atualizar(d)
            if self.path == '/api/sistema':
                return self.sistema(d)
            pct = d['pct']
            if pct is not None and (type(pct) is not int or not 0 <= pct <= 100):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            return self.json({'erro': 'valor inválido'}, 400)
        r = ventoinha({'pct': pct})
        C.lento = {**C.lento, 'vent': r}
        self.json(r, 200 if r.get('disponivel') and not r.get('erro') else 409)


def main():
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(SystemExit(0)))
    for alvo in (C.laco, C.laco_lento):
        threading.Thread(target=alvo, daemon=True).start()
    s = ThreadingHTTPServer(('0.0.0.0', PORTA), Pagina)
    s.daemon_threads = True
    print(f'painel na porta {PORTA}', flush=True)
    try:
        s.serve_forever()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        C.salvar()


if __name__ == '__main__':
    main()
