import QtQuick
import QtQuick.Window
import QtWebEngine

// Janela unica em tela cheia com o painel. Muito mais leve que um navegador completo.
// Os atalhos do painel abrem aqui mesmo, so em enderecos da propria placa, com uma barra para voltar.
Window {
    id: j
    visible: true
    visibility: Window.FullScreen
    color: "#0b0b0b"
    readonly property string casa: "http://127.0.0.1:8090/?tela"
    readonly property bool fora: !v.url.toString().startsWith("http://127.0.0.1:8090/")
    function voltar() { v.url = j.casa }
    Rectangle {
        id: barra
        width: parent.width; height: j.fora ? 52 : 0; visible: j.fora
        color: "#1a1a1a"
        Rectangle {
            x: 10; anchors.verticalCenter: parent.verticalCenter
            width: t.width + 36; height: 38; radius: 8; color: m.containsMouse ? "#4a4a4a" : "#333333"
            Text { id: t; anchors.centerIn: parent; text: "\u2190  Voltar ao monitor"; color: "#f2f2f2"; font.pixelSize: 18 }
            MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; onClicked: j.voltar() }
        }
    }
    WebEngineView {
        id: v
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; top: barra.bottom }
        backgroundColor: "#0b0b0b"
        url: j.casa
        // guarda so a escolha do tema
        profile: WebEngineProfile { storageName: "tela"; offTheRecord: false; httpCacheType: WebEngineProfile.NoCache; persistentCookiesPolicy: WebEngineProfile.NoPersistentCookies }
        onContextMenuRequested: function(r) { r.accepted = true }
        onNavigationRequested: function(r) { if (!/^(http:\/\/127\.0\.0\.1:\d+\/|blob:http:\/\/127\.0\.0\.1:\d+\/)/.test(r.url.toString())) r.reject() }
        onLoadingChanged: function(r) {
            if (r.status === WebEngineView.LoadFailedStatus) volta.start()
            // marca o ultimo toque ou tecla, para fechar um programa esquecido aberto
            if (r.status === WebEngineView.LoadSucceededStatus && j.fora) v.runJavaScript("window.__uso=Date.now();['pointerdown','pointermove','keydown','wheel'].forEach(function(e){addEventListener(e,function(){window.__uso=Date.now()},{passive:true,capture:true})})")
        }
        onRenderProcessTerminated: volta.start()
        // se o programa do atalho nao abrir, volta para o painel
        Timer { id: volta; interval: 5000; onTriggered: j.fora ? j.voltar() : v.reload() }
        Timer { interval: 20000; repeat: true; running: j.fora; onTriggered: v.runJavaScript("Date.now()-(window.__uso||0)", function(ms) { if (j.fora && ms > 300000) j.voltar() }) }
    }
}
