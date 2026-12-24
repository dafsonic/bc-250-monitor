#!/usr/bin/env python3
"""BC-250 Monitor para o computador: icone na bandeja e widget na area de trabalho (Windows e Linux).

So le o painel da placa (http://IP-DA-PLACA:8090); nao controla nada. Precisa do PySide6.
"""
import json
import os
import re
import sys
import threading
import urllib.request
from pathlib import Path

if sys.platform not in ('win32', 'darwin') and os.environ.get('DISPLAY') and 'QT_QPA_PLATFORM' not in os.environ:
    os.environ['QT_QPA_PLATFORM'] = 'xcb'   # no Wayland puro um programa nao pode escolher onde a janela fica

from PySide6.QtCore import QLockFile, QObject, QPointF, QRectF, QSettings, QStandardPaths, Qt, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QDesktopServices, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QInputDialog, QMenu, QMessageBox, QSystemTrayIcon, QWidget

NOME = 'BC-250 Monitor'
OK, AVISO, CRITICO, OFF = '#0aac23', '#fbb315', '#dc3c3d', '#8a8a8a'
TEXTO, TEXTO2, FUNDO, CAIXA, LINHA = '#efefef', '#a8a8a8', '#191919', '#242424', '#474747'
# posicao dos chips na placa, vista de tras (a mesma do painel)
POS = {'U43': (0, .22), 'U41': (.33, 0), 'U39': (.67, 0), 'U37': (1, .22), 'U33': (0, .78), 'U31': (.33, 1), 'U29': (.67, 1), 'U27': (1, .78)}


def num(v, casas=0):
    if v is None:
        return '–'
    return f'{v:,.{casas}f}'.replace(',', ' ').replace('.', ',').replace(' ', '.')


def nivel(v, av, cr):
    return OFF if v is None else CRITICO if v >= cr else AVISO if v >= av else OK


def endereco(txt):
    """Aceita '192.168.0.10', 'bc250.local:8090' ou um endereco https completo. Devolve None se nao servir."""
    t = txt.strip().rstrip('/')
    m = re.fullmatch(r'(?:(https?)://)?([A-Za-z0-9.-]+)(?::(\d{1,5}))?', t)
    if not m:
        return None
    esquema, host, porta = m[1] or 'http', m[2], m[3]
    return f'{esquema}://{host}' + (f':{porta}' if porta else '' if m[1] == 'https' else ':8090')


def problemas(d):
    """Mesmos limites do painel. Devolve [(cor, frase)], o pior primeiro."""
    g, m, out = d['gpu'], d['mem'], []
    for nome, v, av, cr in (('GPU', g.get('temp'), 75, 85), ('Processador', d['cpu'].get('temp'), 80, 90),
                            (f"Memória {m.get('quente')}", m.get('max'), 80, 88), ('NVMe', d.get('nvme_c'), 65, 75)):
        c = nivel(v, av, cr)
        if c in (AVISO, CRITICO):
            out.append((c, f'{nome} a {num(v)} °C'))
    if not (d.get('fan') or {}).get('rpm'):
        out.append((CRITICO, 'Ventoinha parada'))
    if (d.get('kernel') or {}).get('n'):
        out.append((CRITICO, 'Erro no kernel'))
    out += [(CRITICO, f'Serviço {f} falhou') for f in d.get('falhas') or []]
    return sorted(out, key=lambda x: x[0] != CRITICO)


class Leitor(QObject):
    chegou = Signal(object)

    def __init__(self, url):
        super().__init__()
        self.url, self.mudou = url, threading.Event()
        threading.Thread(target=self.laco, daemon=True).start()

    def troca(self, url):
        self.url = url
        self.mudou.set()

    def laco(self):
        while True:
            url, d = self.url, None
            try:
                with urllib.request.urlopen(url + '/api/agora', timeout=5) as r:
                    d = json.loads(r.read(2_000_000))
                if not isinstance(d, dict) or not {'gpu', 'mem', 'cpu'} <= d.keys():
                    d = None
            except Exception:   # rede, placa desligada, resposta estranha: tudo vira "sem contato"
                d = None
            if url == self.url:
                self.chegou.emit(d)
            self.mudou.wait(3)
            self.mudou.clear()


class Widget(QWidget):
    L, A = 340, 176

    def __init__(self, cfg, menu):
        super().__init__()
        self.cfg, self.menu, self.d, self.pega = cfg, menu, None, None
        self.setWindowTitle(NOME)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.aplica()
        pos = cfg.value('pos')
        if pos is not None and any(s.availableGeometry().contains(pos) for s in QApplication.screens()):
            self.move(pos)
        else:
            t = QApplication.primaryScreen().availableGeometry()
            self.move(t.right() - self.width() - 24, t.top() + 24)

    def aplica(self):
        visivel = self.isVisible()
        self.e = {'pequeno': .8, 'medio': 1.0, 'grande': 1.4}.get(self.cfg.value('tamanho', 'medio'), 1.0)
        frente = self.cfg.value('camada', 'fundo') == 'frente'
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
                            | (Qt.WindowStaysOnTopHint if frente else Qt.WindowStaysOnBottomHint))
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(round(self.L * self.e), round(self.A * self.e))
        if visivel:
            self.show()

    def mostra(self, d):
        self.d = d
        self.update()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.pega = ev.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, ev):
        if self.pega is not None:
            self.move(ev.globalPosition().toPoint() - self.pega)

    def mouseReleaseEvent(self, _):
        self.pega = None
        self.cfg.setValue('pos', self.pos())

    def mouseDoubleClickEvent(self, _):
        abre(self.cfg)

    def contextMenuEvent(self, ev):
        self.menu.popup(ev.globalPos())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.e, self.e)

        def texto(x, y, w, h, t, tam, cor=TEXTO, negrito=False, alinha=Qt.AlignLeft):
            f = QFont(self.font())
            f.setPixelSize(tam)
            f.setWeight(QFont.DemiBold if negrito else QFont.Normal)
            p.setFont(f)
            p.setPen(QColor(cor))
            p.drawText(QRectF(x, y, w, h), int(alinha | Qt.AlignVCenter), p.fontMetrics().elidedText(t, Qt.ElideRight, w))

        fundo = QColor(FUNDO)
        fundo.setAlpha(238)
        p.setPen(Qt.NoPen)
        p.setBrush(fundo)
        p.drawRoundedRect(QRectF(0, 0, self.L, self.A), 14, 14)
        d = self.d
        pr = problemas(d) if d else []
        cor = OFF if not d else pr[0][0] if pr else OK
        p.setBrush(QColor(cor))
        p.drawEllipse(QPointF(20, 21), 5, 5)
        texto(33, 10, 66, 22, 'BC-250', 15, negrito=True)
        texto(100, 10, 226, 22, 'Sem contato com a placa' if not d else pr[0][1] if pr else 'Tudo certo', 13, TEXTO2, alinha=Qt.AlignRight)
        if not d:
            texto(16, 60, 308, 30, 'Procurando o painel…', 16, TEXTO2, alinha=Qt.AlignHCenter)
            return
        g, m, x0, y0, lado = d['gpu'], d['mem'], 16, 42, 30
        w, h = 112, 88
        p.setPen(QPen(QColor(LINHA), 1))
        p.setBrush(QColor('#111111'))
        p.drawRoundedRect(QRectF(x0 + 38, y0 + 38, w - 46, h - 46), 5, 5)
        texto(x0 + 38, y0 + 38, w - 46, h - 46, f"{num(g.get('temp'))}°", 19, negrito=True, alinha=Qt.AlignHCenter)
        for i, k in enumerate(m.get('nomes') or []):
            if k not in POS:
                continue
            v = m['chips'][i] if m.get('chips') else None
            c = QColor(nivel(v, 70, 80))
            cx, cy = x0 + POS[k][0] * w, y0 + POS[k][1] * h
            p.setPen(QPen(c, 1.5))
            p.setBrush(QColor(FUNDO))
            p.drawRoundedRect(QRectF(cx, cy, lado, lado), 5, 5)
            c.setAlpha(75)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(cx, cy, lado, lado), 5, 5)
            texto(cx, cy, lado, lado, '–' if v is None else str(v), 14, negrito=True, alinha=Qt.AlignHCenter)
        rpm = (d.get('fan') or {}).get('rpm') or [None]
        linhas = [('GPU', f"{num(g.get('uso'))}%", (g.get('uso') or 0) / 100, '#338ced'),
                  ('Processador', f"{num(d['cpu'].get('uso'))}%", (d['cpu'].get('uso') or 0) / 100, '#00a888'),
                  ('Consumo', f"{num(d.get('watts'))} W", (d.get('watts') or 0) / 150, '#338ced'),
                  ('Ventoinha', f'{num(rpm[0])} RPM', (rpm[0] or 0) / 3100, '#338ced')]
        for i, (nome, val, f, c) in enumerate(linhas):
            y = 40 + i * 32
            texto(178, y, 84, 20, nome, 13, TEXTO2)
            texto(244, y, 82, 20, val, 14, negrito=True, alinha=Qt.AlignRight)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(CAIXA).lighter(130))
            p.drawRoundedRect(QRectF(178, y + 21, 148, 4), 2, 2)
            p.setBrush(QColor(c))
            p.drawRoundedRect(QRectF(178, y + 21, 148 * max(0.0, min(1.0, f)), 4), 2, 2)


def icone(txt, cor, lado=64):
    """Quadrado com a maior temperatura; a cor mostra o estado."""
    px = QPixmap(lado, lado)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(cor))
    p.drawRoundedRect(QRectF(0, 0, lado, lado), lado * .2, lado * .2)
    f = QFont()
    f.setPixelSize(round(lado * (.68 if len(txt) < 3 else .5)))
    f.setWeight(QFont.Bold)
    p.setFont(f)
    p.setPen(QColor('#ffffff' if cor == CRITICO else '#0b0b0b'))
    p.drawText(QRectF(0, 0, lado, lado), int(Qt.AlignCenter), txt)
    p.end()
    return QIcon(px)


def abre(cfg):
    QDesktopServices.openUrl(QUrl(cfg.value('url')))


def pergunta(cfg):
    txt = cfg.value('url', '') or 'http://bc250.local:8090'
    while True:
        txt, ok = QInputDialog.getText(None, NOME, 'Endereço do painel da BC-250 (o mesmo que você abre no navegador):', text=txt)
        if not ok:
            return False
        if endereco(txt):
            cfg.setValue('url', endereco(txt))
            return True
        QMessageBox.warning(None, NOME, 'Não entendi esse endereço. Exemplo: 192.168.0.10:8090')


# ---------- iniciar com o computador
def comando():
    exe = Path(sys.executable)
    if sys.platform == 'win32' and exe.with_name('pythonw.exe').exists():
        exe = exe.with_name('pythonw.exe')
    return f'"{exe}" "{Path(__file__).resolve()}"'


def partida(ligar=None):
    """Sem argumento, diz se esta ligada. Com True ou False, liga ou desliga."""
    if sys.platform == 'win32':
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run') as k:
            if ligar:
                winreg.SetValueEx(k, 'BC250Monitor', 0, winreg.REG_SZ, comando())
            try:
                winreg.QueryValueEx(k, 'BC250Monitor')
                if ligar is False:
                    winreg.DeleteValue(k, 'BC250Monitor')
                    return False
                return True
            except FileNotFoundError:
                return False
    arq = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'autostart' / 'bc250-monitor.desktop'
    if ligar:
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(f'[Desktop Entry]\nType=Application\nName={NOME}\nExec={comando()}\nTerminal=false\n')
    elif ligar is False:
        arq.unlink(missing_ok=True)
    return arq.exists()


class App:
    def __init__(self, qt, cfg):
        self.qt, self.cfg, self.alerta, self.falhas = qt, cfg, None, 0
        self.menu = QMenu()
        self.resumo = self.menu.addAction('Conectando…')
        self.resumo.setEnabled(False)
        self.menu.addSeparator()
        self.menu.addAction('Abrir o painel', lambda: abre(cfg))
        self.ver = self.liga_desliga(self.menu, 'Mostrar widget', cfg.value('widget', 'sim') == 'sim', self.mostra_widget)
        s = self.menu.addMenu('Widget')
        self.escolha(s, 'camada', 'fundo', (('fundo', 'Atrás das janelas'), ('frente', 'Sempre na frente')))
        s.addSeparator()
        self.escolha(s, 'tamanho', 'medio', (('pequeno', 'Pequeno'), ('medio', 'Médio'), ('grande', 'Grande')))
        self.liga_desliga(self.menu, 'Avisar quando esquentar', cfg.value('avisos', 'sim') == 'sim', lambda v: cfg.setValue('avisos', 'sim' if v else 'nao'))
        self.liga_desliga(self.menu, 'Iniciar com o computador', partida(), partida)
        self.menu.addAction('Endereço da placa…', self.endereco)
        self.menu.addSeparator()
        self.menu.addAction('Sair', qt.quit)
        self.widget = Widget(cfg, self.menu)
        self.bandeja = QSystemTrayIcon(icone('–', OFF))
        self.bandeja.setContextMenu(self.menu)
        self.bandeja.activated.connect(lambda r: abre(cfg) if r == QSystemTrayIcon.DoubleClick else self.ver.toggle() if r == QSystemTrayIcon.Trigger else None)
        self.bandeja.show()
        # sem bandeja (GNOME sem extensao), o widget e o unico jeito de chegar ao menu
        if cfg.value('widget', 'sim') == 'sim' or not QSystemTrayIcon.isSystemTrayAvailable():
            self.widget.show()
        self.leitor = Leitor(cfg.value('url'))
        self.leitor.chegou.connect(self.chegou)

    @staticmethod
    def liga_desliga(menu, nome, valor, faz):
        a = QAction(nome, menu, checkable=True, checked=bool(valor))
        a.toggled.connect(faz)
        menu.addAction(a)
        return a

    def escolha(self, menu, chave, padrao, opcoes):
        grupo = QActionGroup(menu)
        for v, nome in opcoes:
            a = QAction(nome, menu, checkable=True, checked=self.cfg.value(chave, padrao) == v)
            a.triggered.connect(lambda _=False, v=v: (self.cfg.setValue(chave, v), self.widget.aplica()))
            grupo.addAction(a)
            menu.addAction(a)

    def mostra_widget(self, v):
        self.cfg.setValue('widget', 'sim' if v else 'nao')
        self.widget.setVisible(v)

    def endereco(self):
        if pergunta(self.cfg):
            self.leitor.troca(self.cfg.value('url'))

    def chegou(self, d):
        self.falhas = 0 if d else self.falhas + 1
        if not d and self.falhas < 3 and self.widget.d:
            return   # um tropeco da rede nao apaga a tela
        self.widget.mostra(d)
        if not d:
            self.bandeja.setIcon(icone('–', OFF))
            self.bandeja.setToolTip(f'{NOME}: sem contato com a placa')
            self.resumo.setText('Sem contato com a placa')
            return
        g, m, pr = d['gpu'], d['mem'], problemas(d)
        pior = max((v for v in (g.get('temp'), d['cpu'].get('temp'), m.get('max')) if v is not None), default=None)
        self.bandeja.setIcon(icone(num(pior), pr[0][0] if pr else OK))
        frase = pr[0][1] if pr else 'Tudo certo'
        self.resumo.setText(frase)
        self.bandeja.setToolTip(f"BC-250: {frase}\nGPU {num(g.get('temp'))} °C, {num(g.get('uso'))}%\nMemória {num(m.get('max'))} °C\nConsumo {num(d.get('watts'))} W")
        grave = next((t for c, t in pr if c == CRITICO), None)
        chave = re.sub(r'\d+', '', grave) if grave else None
        if grave and chave != self.alerta and self.cfg.value('avisos', 'sim') == 'sim':
            self.bandeja.showMessage(NOME, grave, QSystemTrayIcon.Critical)
        self.alerta = chave


def main():
    qt = QApplication(sys.argv)
    qt.setApplicationName(NOME)
    qt.setQuitOnLastWindowClosed(False)
    pasta = Path(QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation))
    pasta.mkdir(parents=True, exist_ok=True)
    trava = QLockFile(str(pasta / 'aberto.lock'))
    if not trava.tryLock(100):
        return 0   # ja esta aberto
    cfg = QSettings(str(pasta / 'widget.ini'), QSettings.IniFormat)
    if len(sys.argv) > 1 and endereco(sys.argv[1]):
        cfg.setValue('url', endereco(sys.argv[1]))
    if not cfg.value('url') and not pergunta(cfg):
        return 0
    app = App(qt, cfg)   # noqa: F841 (precisa continuar vivo)
    return qt.exec()


if __name__ == '__main__':
    sys.exit(main())
