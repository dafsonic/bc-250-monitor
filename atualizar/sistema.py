#!/usr/bin/env python3
"""Sistema da placa (root): procurar e instalar atualizacoes do Linux, reiniciar e desligar. So age com um pedido do painel.

O pedido e um bilhete em /run (memoria): some ao desligar, entao nunca causa um ciclo de reinicios. So valem as quatro
acoes de ACOES; nada do bilhete vira comando. Atualizacao so com pacman (Arch, CachyOS), sempre completa.
"""
import glob
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PEDIDO = Path('/run/bc250-painel/pedido-sistema')
RUN = Path('/run/bc250-sistema')
LOG = Path('/var/lib/bc250-sistema/ultima.log')
VENT = Path(__file__).resolve().parent.parent / 'ventoinha'
MODULOS = Path('/usr/lib/modules')
# mexem na partida ou na GPU: pedem reinicio, e e bom ter alguem perto da placa
DELICADOS = re.compile(r'^(.*-firmware.*|systemd.*|limine.*|grub|mkinitcpio.*|dracut|glibc|mesa.*|vulkan-radeon|amd-ucode|cryptsetup|btrfs-progs)$')
E = {}


def estado(nome, texto='', **k):
    global E
    E = {**E, **k, 'estado': nome, 'texto': texto, 'quando': int(time.time())}
    tmp = RUN / 'estado.tmp'
    tmp.write_text(json.dumps(E, ensure_ascii=False))
    tmp.chmod(0o644)
    tmp.replace(RUN / 'estado.json')
    print(nome, texto, flush=True)


def delicado(pacote):
    kernels = {f.read_text().strip() for f in MODULOS.glob('*/pkgbase')}   # nome do pacote de cada kernel instalado
    return pacote.removesuffix('-headers') in kernels or bool(DELICADOS.match(pacote))


def lista():
    """Pacotes a atualizar, sem tocar no sistema (checkupdates usa uma copia da base). None = nao consegui."""
    with tempfile.TemporaryDirectory(prefix='bc250-sistema.') as d:
        os.chmod(d, 0o755)
        r = subprocess.run(['checkupdates', '--nocolor'], capture_output=True, text=True, timeout=300, env={**os.environ, 'CHECKUPDATES_DB': d + '/db'})
    if r.returncode not in (0, 2):
        print(r.stderr[-500:], file=sys.stderr)
        return None
    return [[m[1], m[2], m[3], delicado(m[1])] for m in re.finditer(r'^(\S+) (\S+) -> (\S+)$', r.stdout, re.M)]


def verificar():
    estado('procurando', 'Procurando atualizações do Linux…')
    p = lista()
    if p is None:
        return estado('erro', 'Não consegui consultar os servidores. Tente de novo mais tarde.')
    estado('disponivel' if p else 'em-dia', '', pacotes=p)


def compilar():
    """Prepara o driver da ventoinha para cada kernel instalado. Devolve os kernels que falharam."""
    fonte, ruins = VENT / 'fonte', []
    if not fonte.is_dir():
        return ['sem fonte'] if (VENT / 'nct6687.ko').exists() else []
    vm = lambda f: (subprocess.run(['modinfo', '-F', 'vermagic', str(f)], capture_output=True, text=True).stdout.split() or [''])[0]
    ks = [k.name for k in MODULOS.iterdir() if (k / 'vmlinuz').exists()]
    for k in ks:
        if not (MODULOS / k / 'build/Makefile').exists() or any(vm(f) == k for f in VENT.glob('nct6687*.ko')):
            continue
        with tempfile.TemporaryDirectory(prefix='bc250-driver.') as d:
            shutil.copytree(fonte, d + '/f', symlinks=True, ignore=shutil.ignore_patterns('.git'))
            b = MODULOS / k / 'build'
            clang = 'CONFIG_CC_IS_CLANG=y' in ((b / '.config').read_text() if (b / '.config').exists() else '')
            r = subprocess.run(['make', '-s', '-C', str(b), f'M={d}/f', *(['LLVM=1'] if clang else []), 'clean', 'modules'], capture_output=True, text=True, timeout=600)
            if r.returncode or vm(d + '/f/nct6687.ko') != k:
                print(r.stderr[-800:], file=sys.stderr)
                ruins.append(k)
                continue
            tmp = VENT / 'nct6687.novo'
            shutil.copyfile(d + '/f/nct6687.ko', tmp)
            tmp.chmod(0o644)
            tmp.replace(VENT / f'nct6687-{k}.ko')
    for f in VENT.glob('nct6687-*.ko'):   # kernels que ja sairam
        if f.name[8:-3] not in ks + [os.uname().release]:
            f.unlink()
    return ruins


def ventoinha_automatica():
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(25)
            s.connect('/run/bc250-ventoinha/ctl')
            s.sendall(b'{"pct":null}\n')
            s.makefile().readline()
    except OSError:
        pass


def atualizar():
    if Path('/var/lib/pacman/db.lck').exists():
        return estado('erro', 'O pacman já está em uso, ou parou no meio de outra instalação. Não mexi em nada.')
    for ponto, minimo in (('/', 5e9), ('/boot', 2e8)):
        if shutil.disk_usage(ponto).free < minimo:
            return estado('erro', f'Pouco espaço em {ponto}. Não mexi em nada.')
    total, feitos = len(E.get('pacotes') or []), 0
    estado('atualizando', 'Baixando os pacotes. Não desligue a placa.')
    ventoinha_automatica()   # sem os modulos do kernel antigo, a troca de driver nao funcionaria ate reiniciar
    antes = set(glob.glob('/etc/**/*.pacnew', recursive=True))
    cauda = []
    with open(LOG, 'w') as log:
        LOG.chmod(0o600)
        p = subprocess.Popen(['systemd-inhibit', '--what=shutdown:sleep', '--who=BC-250 Monitor', '--why=Atualizando o Linux', 'pacman', '-Syu', '--noconfirm', '--noprogressbar', '--color', 'never'],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
        for l in p.stdout:
            log.write(l)
            log.flush()
            cauda = (cauda + [l.strip()])[-400:]
            m = re.match(r'(?:upgrading|installing|reinstalling) (\S+?)\.\.\.', l)
            if m:
                feitos += 1
                total = max(total, feitos)
                estado('atualizando', f'Instalando {feitos} de {total}: {m[1]}. Não desligue a placa.')
            elif l.startswith(':: Running post-transaction hooks'):
                estado('atualizando', 'Preparando a próxima partida. Não desligue a placa.')
        cod = p.wait()
    erros = [l for l in cauda if re.match(r'(error|==> ERROR|erro):?', l, re.I)]
    if cod and not feitos:
        return estado('erro', 'Nada foi instalado. Motivo: ' + (erros[0][:200] if erros else 'o pacman recusou.'))
    if cod or erros:
        return estado('erro', 'A atualização terminou com erro. Não reinicie nem desligue antes de alguém conferir. Detalhe: ' + (erros[0][:200] if erros else f'pacman saiu com {cod}'), risco=True)
    if not feitos:
        return estado('em-dia', '', pacotes=[])
    estado('atualizando', 'Preparando o driver da ventoinha. Não desligue a placa.')
    try:
        ruins = compilar()
    except Exception as e:
        print('driver:', repr(e), file=sys.stderr)
        ruins = ['?']
    reinicio = any(x[3] for x in E.get('pacotes') or []) or not (MODULOS / os.uname().release).is_dir()
    novos = len(set(glob.glob('/etc/**/*.pacnew', recursive=True)) - antes)
    t = ('1 pacote instalado.' if feitos == 1 else f'{feitos} pacotes instalados.') + (' Reinicie para concluir.' if reinicio else '')
    if ruins:
        t += ' O driver da ventoinha não compilou: depois de reiniciar ela fica só no automático.'
    if novos:
        t += f' {novos} arquivo(s) de configuração .pacnew para conferir em /etc.'
    estado('pronto', t, pacotes=[], reiniciar=bool(reinicio or E.get('reiniciar')), risco=False)


def energia(acao):
    estado(acao, 'Reiniciando…' if acao == 'reiniciando' else 'Desligando…')
    time.sleep(3)   # tempo de as telas abertas receberem o aviso
    r = subprocess.run(['systemctl', 'reboot' if acao == 'reiniciando' else 'poweroff'], capture_output=True, text=True)
    if r.returncode:
        estado('erro', 'O sistema recusou: ' + r.stderr.strip()[:200])


ACOES = {'verificar': verificar, 'atualizar': atualizar, 'reiniciar': lambda: energia('reiniciando'), 'desligar': lambda: energia('desligando')}


def main():
    global E
    try:
        with open(os.open(PEDIDO, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)) as f:
            d = json.loads(f.read(200))
        acao, idade = d['acao'], time.clock_gettime(time.CLOCK_BOOTTIME) - float(d['quando'])
    except (OSError, ValueError, KeyError, TypeError):
        acao, idade = None, 0
    PEDIDO.unlink(missing_ok=True)
    try:
        E = json.loads((RUN / 'estado.json').read_text())
    except (OSError, ValueError):
        E = {}
    if acao not in ACOES or not 0 <= idade < 30:
        print('pedido recusado', file=sys.stderr)
        return
    if acao in ('verificar', 'atualizar') and not (shutil.which('pacman') and shutil.which('checkupdates')):
        return estado('erro', 'Falta o pacote pacman-contrib, ou este Linux não usa pacman.')
    try:
        ACOES[acao]()
    except Exception as e:
        print(repr(e), file=sys.stderr)
        estado('erro', 'Falha inesperada. Veja: journalctl -u bc250-sistema', **({'risco': True} if acao == 'atualizar' else {}))
    PEDIDO.unlink(missing_ok=True)   # um toque dado durante o trabalho nao pode valer depois


if __name__ == '__main__':
    main()
