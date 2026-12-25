#!/usr/bin/env python3
"""Controle manual da ventoinha da BC-250 (root). Conversa so por um soquete local; a pagina nunca toca no hardware.

Automatico = driver nct6683 do kernel (so leitura) e a placa manda na ventoinha.
Manual     = troca para o nct6687 (Fred78290, commit fixado em compilar.sh), que permite escrever.

Protecoes: nunca abaixo de 50% (o que a propria placa usa); 100% se algo esquentar; volta ao automatico se a ventoinha
parar, se este programa morrer (temporizador de 15 s no driver), ao ser desligado e a cada partida.
"""
import glob
import grp
import json
import os
import re
import select
import signal
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

KERNEL = os.uname().release
_P = Path(__file__).resolve().parent
# o painel deixa um driver pronto por kernel; sem ele, vale o do compilar.sh
MODULO = next((f for f in (_P / f'nct6687-{KERNEL}.ko', _P / 'nct6687.ko') if f.exists()), _P / 'nct6687.ko')
CTL = Path('/run/bc250-ventoinha/ctl')
MIN, MAX = 50, 100
LIGA = {'gpu': 80, 'cpu': 86, 'mem': 84}     # a partir daqui, 100%
SOLTA = {'gpu': 70, 'cpu': 76, 'mem': 76}    # so volta ao pedido quando todas estiverem abaixo


def ler(p):
    try:
        return Path(p).read_text().strip()
    except (OSError, UnicodeDecodeError):
        return ''


def chip(prefixo):
    return next((d for d in glob.glob('/sys/class/hwmon/hwmon*') if ler(d + '/name').startswith(prefixo)), None)


def carregado(nome):
    return os.path.isdir('/sys/module/' + nome)


def cmd(*a):
    r = subprocess.run(a, capture_output=True, text=True, timeout=15)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[:160] or f'{a[0]} falhou')


def temps():
    t = {}
    k = chip('k10temp')
    if k and ler(k + '/temp1_input').isdigit():
        t['cpu'] = int(ler(k + '/temp1_input')) / 1000
    for f in glob.glob('/sys/class/drm/card*/device/gpu_metrics'):
        try:
            b = open(f, 'rb').read()
            if struct.unpack_from('<BB', b, 2) == (2, 2):
                v, = struct.unpack_from('<H', b, 4)
                if v != 0xffff:
                    t['gpu'] = v / 100
        except (OSError, struct.error):
            pass
    l = ler('/run/bc250-memory/telemetry').split('\n')
    try:
        if l[2] == 'ok' and time.clock_gettime(time.CLOCK_BOOTTIME) - float(l[1]) < 20:
            t['mem'] = max((int(x) & 255) * 2 - 40 for x in l[3].split())
    except (IndexError, ValueError):
        pass
    return t


class Ventoinha:
    def __init__(self):
        self.pct = None
        self.protecao = False
        self.erro = None
        self.parada = 0
        self.h = self.canal = None

    def disponivel(self):
        if not MODULO.exists():
            return 'driver não compilado'
        if not os.path.isdir('/usr/lib/modules/' + KERNEL):   # sem isso nao daria para voltar ao automatico
            return 'reinicie para concluir a atualização do Linux'
        v = subprocess.run(['modinfo', '-F', 'vermagic', str(MODULO)], capture_output=True, text=True).stdout.split()
        if not v or v[0] != KERNEL:
            return 'o kernel foi atualizado; rode ventoinha/compilar.sh de novo'
        return None

    def rpm(self):
        h = chip('nct66')
        for f in sorted(glob.glob(f'{h}/fan*_input')) if h else []:
            v = ler(f)
            if v.isdigit() and int(v):
                return int(v)
        return 0

    def estado(self):
        m = self.disponivel()
        return {'disponivel': m is None, 'motivo': m, 'pct': self.pct, 'protecao': self.protecao, 'erro': self.erro, 'rpm': self.rpm(), 'min': MIN, 'max': MAX}

    def escreve(self, pct):
        Path(self.h, 'fan_control_watchdog').write_text('15')
        Path(self.h, f'pwm{self.canal}').write_text(str(round(pct * 255 / 100)))

    def manual(self, pct):
        if type(pct) is not int or not MIN <= pct <= MAX:
            raise ValueError(f'use de {MIN}% a {MAX}%')
        m = self.disponivel()
        if m:
            raise RuntimeError(m)
        if not carregado('nct6687'):
            if self.rpm() < 500:
                raise RuntimeError('ventoinha sem rotação; não mexi')
            if carregado('nct6683'):
                cmd('rmmod', 'nct6683')
            try:
                cmd('insmod', str(MODULO))
            except Exception:
                cmd('modprobe', 'nct6683')
                raise
            time.sleep(1.5)
        self.h = next((d for d in glob.glob('/sys/class/hwmon/hwmon*') if os.path.exists(d + '/fan_control_watchdog')), None)
        self.canal = next((i for i in range(1, 9) if self.h and ler(f'{self.h}/fan{i}_input') not in ('', '0') and os.path.exists(f'{self.h}/pwm{i}')), None)
        if not self.canal:
            self.auto()
            raise RuntimeError('não achei a ventoinha no driver; voltei ao automático')
        self.escreve(100 if self.protecao else pct)
        self.pct, self.erro, self.parada = pct, None, 0
        print(f'manual {pct}%', flush=True)

    def auto(self):
        if carregado('nct6687'):
            if self.h and self.canal:
                try:
                    Path(self.h, f'pwm{self.canal}_enable').write_text('2')
                    time.sleep(.5)
                except OSError as e:
                    print('pwm_enable:', e, file=sys.stderr)
            cmd('rmmod', 'nct6687')   # descarregar tambem devolve o controle a placa
        if not carregado('nct6683'):
            cmd('modprobe', 'nct6683')
        if self.pct is not None:
            print('automatico', flush=True)
        self.pct = self.h = self.canal = None
        self.protecao = False

    def cuida(self):
        if self.pct is None:
            return
        t = temps()
        if any(t.get(k, 0) >= v for k, v in LIGA.items()) or not ('gpu' in t and 'cpu' in t):
            self.protecao = True
        elif all(t.get(k, 0) < v for k, v in SOLTA.items()):
            self.protecao = False
        self.escreve(100 if self.protecao else self.pct)
        self.parada = self.parada + 1 if self.rpm() < 800 else 0
        if self.parada >= 3:
            self.auto()
            self.erro = 'A ventoinha perdeu rotação; voltei ao automático.'


def main():
    v = Ventoinha()
    fim = []
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: fim.append(1))
    if carregado('nct6687'):   # sobra de uma parada brusca
        v.auto()
    CTL.unlink(missing_ok=True)
    s = socket.socket(socket.AF_UNIX)
    s.bind(str(CTL))
    os.chown(CTL, 0, grp.getgrnam('bc250-painel').gr_gid)
    os.chmod(CTL, 0o660)
    s.listen(8)
    try:
        while not fim:
            try:
                if select.select([s], [], [], 4)[0]:
                    c, _ = s.accept()
                    with c:
                        c.settimeout(2)
                        r = {}
                        try:
                            d = json.loads(c.makefile().readline(200) or '{}')
                            if 'pct' in d:
                                v.erro = None
                                v.auto() if d['pct'] is None else v.manual(d['pct'])
                        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as e:
                            print('pedido:', e, file=sys.stderr)
                            r = {'erro': str(e)}
                        try:
                            c.sendall((json.dumps({**v.estado(), **r}) + '\n').encode())
                        except OSError:
                            pass
                v.cuida()
            except Exception as e:
                print('erro:', repr(e), file=sys.stderr)
                try:
                    v.auto()
                    v.erro = 'Falha no controle; voltei ao automático.'
                except Exception as e2:
                    print('nao consegui voltar:', repr(e2), file=sys.stderr)
                time.sleep(2)
    finally:
        v.auto()
        CTL.unlink(missing_ok=True)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'soltar':   # ExecStopPost: garante o automatico mesmo depois de um kill -9
        Ventoinha().auto()
    else:
        main()
