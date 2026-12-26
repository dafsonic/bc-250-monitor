import QtQuick
import QtQuick.Window
import QtWebEngine

// Janela unica em tela cheia com o painel. Muito mais leve que um navegador completo.
Window {
    visible: true
    visibility: Window.FullScreen
    color: "#0b0b0b"
    WebEngineView {
        id: v
        anchors.fill: parent
        backgroundColor: "#0b0b0b"
        url: "http://127.0.0.1:8090/?tela"
        // guarda so a escolha do tema
        profile: WebEngineProfile { storageName: "tela"; offTheRecord: false; httpCacheType: WebEngineProfile.NoCache; persistentCookiesPolicy: WebEngineProfile.NoPersistentCookies }
        onContextMenuRequested: function(r) { r.accepted = true }
        onNavigationRequested: function(r) { if (!r.url.toString().startsWith("http://127.0.0.1:8090/")) r.reject() }
        onLoadingChanged: function(r) { if (r.status === WebEngineView.LoadFailedStatus) volta.start() }
        onRenderProcessTerminated: volta.start()
        Timer { id: volta; interval: 5000; onTriggered: v.reload() }
    }
}
