// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Finestra Cockpit: la pulsantiera sul Mac, anche sul secondo monitor. Si clicca senza che passi davanti,
// come la tastiera su schermo: il programma in uso resta attivo e riceve i tasti.
import AppKit
import WebKit

/// Prende la tastiera solo mentre si scrive in un campo (testo, configurazione, terminale), mai per un tasto.
final class CockpitPanel: NSPanel {
    var typing = false
    override var canBecomeKey: Bool { typing }
    override var canBecomeMain: Bool { false }
}

final class CockpitView: WKWebView {
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }  // il primo clic e' gia' un tasto
    override var needsPanelToBecomeKey: Bool { false }
}

final class PinButton: NSButton {
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
}

final class Cockpit: NSObject, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler, WKDownloadDelegate, NSWindowDelegate {
    let receiver: Receiver
    var panel: CockpitPanel?, view: CockpitView?
    var onOpen: (Bool) -> Void = { _ in }  // aperta o chiusa: lo si ricorda
    var onPin: (Bool) -> Void = { _ in }
    var pinned = false { didSet { applyPin() } }  // sempre davanti a tutto; di partenza e' una finestra normale
    var link: (() -> URL?)?  // per i test
    var choices: () -> NSMenu = { NSMenu() }  // elenco dei Cockpit
    private let pin = PinButton(), chooser = PinButton()
    private var host = "", lost: Date?
    private var home: String?  // indirizzo del Cockpit: fuori di li' la finestra non va
    private var last: NSRunningApplication?, retry: Timer?

    init(_ receiver: Receiver) {
        self.receiver = receiver
        super.init()
        if let front = NSWorkspace.shared.frontmostApplication, front != .current, front.activationPolicy == .regular { last = front }
        NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: .main) { [weak self] note in
            let app = note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication
            if let app, app != .current, app.activationPolicy == .regular { self?.last = app }
        }
    }

    // La pagina dice quando serve la tastiera: toccando un campo, e quando un campo riceve il cursore da solo.
    static let script = """
    window.COCKPIT = true;
    (() => {
      const say = (on) => webkit.messageHandlers.cockpit.postMessage(on);
      const field = (e) => !!e?.closest?.("textarea, .xterm, input:not([type=checkbox]):not([type=color]):not([type=range]):not([type=file])") && e.getClientRects().length > 0;
      addEventListener("pointerdown", (e) => say(field(e.target)), true);
      addEventListener("click", () => setTimeout(() => field(document.activeElement) && say(true), 120), true);
    })();
    """

    func show() {
        if panel == nil { build() }
        if panel!.isMiniaturized { panel!.deminiaturize(nil) }
        panel!.orderFrontRegardless()
        onOpen(true)
        giveBack()
    }

    /// Aperta dal Dock, BeCockpit sarebbe il programma davanti: si torna a quello di prima. Vero se c'era da farlo.
    @discardableResult func giveBack() -> Bool {
        guard panel != nil, NSApp.isActive, !NSApp.windows.contains(where: { $0.isVisible && $0 != panel && $0.canBecomeMain }),
              let last, !last.isTerminated else { return false }
        if #available(macOS 14, *) { NSApp.yieldActivation(to: last) }
        last.activate(options: [])
        return true
    }

    func build(frame: NSRect? = nil) {
        let setup = WKWebViewConfiguration()
        setup.websiteDataStore = .nonPersistent()
        setup.userContentController.add(self, name: "cockpit")
        setup.userContentController.addUserScript(WKUserScript(source: Self.script, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        let size = NSRect(x: 0, y: 0, width: 800, height: 480)
        let view = CockpitView(frame: size, configuration: setup)
        view.navigationDelegate = self
        view.uiDelegate = self
        view.setValue(false, forKey: "drawsBackground")
        let panel = CockpitPanel(contentRect: size, styleMask: [.titled, .closable, .miniaturizable, .resizable, .nonactivatingPanel], backing: .buffered, defer: false)
        panel.title = "BeCockpit"
        panel.titlebarAppearsTransparent = true
        panel.appearance = NSAppearance(named: .darkAqua)
        panel.backgroundColor = NSColor(red: 0.06, green: 0.067, blue: 0.09, alpha: 1)
        panel.hidesOnDeactivate = false
        panel.isReleasedWhenClosed = false
        panel.contentMinSize = NSSize(width: 400, height: 240)
        panel.contentView = view
        panel.delegate = self
        pin.isBordered = false
        pin.target = self
        pin.action = #selector(togglePin)
        chooser.isBordered = false
        chooser.target = self
        chooser.action = #selector(choose)
        chooser.font = .systemFont(ofSize: 12)
        chooser.contentTintColor = .secondaryLabelColor
        chooser.toolTip = "Scegli quale Cockpit mostrare"
        let corner = NSTitlebarAccessoryViewController()
        corner.view = NSView(frame: NSRect(x: 0, y: 0, width: 34, height: 28))
        corner.view.addSubview(chooser)
        corner.view.addSubview(pin)
        corner.layoutAttribute = .right
        panel.addTitlebarAccessoryViewController(corner)
        if let frame { panel.setFrame(frame, display: false) } else {
            panel.center()
            panel.setFrameAutosaveName("Cockpit")  // ricorda misura e monitor
        }
        self.panel = panel
        self.view = view
        applyPin()
        fit()
        load()
        showName()
    }

    @objc private func choose() { choices().popUp(positioning: nil, at: NSPoint(x: 0, y: chooser.isFlipped ? chooser.bounds.maxY + 4 : -4), in: chooser) }

    /// Nella barra del titolo basta la prima parola, "Raspberry ▾", se non ce n'e' un altro uguale.
    private func showName() {
        let parts = receiver.name(receiver.shown).components(separatedBy: " · ")
        let same = (receiver.config.nomi ?? [:]).values.filter { $0.hasPrefix(parts[0] + " · ") }.count > 1
        let title = (same ? parts.last! : parts[0]) + " ▾"
        guard let corner = chooser.superview, chooser.title != title || corner.frame.width < 40 else { return }
        chooser.title = title
        chooser.sizeToFit()
        let width = min(chooser.frame.width, 190)
        chooser.frame = NSRect(x: 0, y: 0, width: width, height: 28)
        pin.frame = NSRect(x: width, y: 0, width: 34, height: 28)
        corner.setFrameSize(NSSize(width: width + 34, height: 28))
    }

    /// Ogni secondo. Se non si e' scelto un Cockpit e quello mostrato si spegne, dopo 10 s si passa a quello acceso.
    func check() {
        guard panel != nil, link == nil else { return }
        showName()
        let here = receiver.cockpits
        guard receiver.config.cockpit == nil, !here.isEmpty, !here.contains(host) else { return lost = nil }
        lost = lost ?? Date()
        if lost!.timeIntervalSinceNow < -10 { lost = nil; load() }
    }

    /// Sotto 800x480 (o 480x800) la pagina si rimpicciolisce in proporzione. Sopra non si ingrandisce:
    /// lo spazio in piu' serve a barra ed elenco per mostrare piu' tasti, e i tasti grandi crescono da soli.
    private func fit() {
        guard let view else { return }
        let w = view.frame.width, h = view.frame.height
        let scale = w >= h ? min(w / 800, h / 480) : min(w / 480, h / 800)
        view.pageZoom = max(0.5, min(1, scale))
    }

    func windowDidResize(_ notification: Notification) { fit() }

    @objc func togglePin() {
        pinned.toggle()
        onPin(pinned)
    }

    private func applyPin() {
        pin.image = NSImage(systemSymbolName: pinned ? "pin.fill" : "pin", accessibilityDescription: "Sempre in primo piano")
        pin.contentTintColor = pinned ? .systemOrange : .secondaryLabelColor
        pin.toolTip = pinned ? "Sempre in primo piano: tocca per lasciarla andare dietro" : "Tieni sempre in primo piano"
        panel?.level = pinned ? .floating : .normal
        panel?.collectionBehavior = pinned ? [.canJoinAllSpaces, .fullScreenAuxiliary] : [.managed, .participatesInCycle]
    }

    func load() {
        retry?.invalidate()
        host = receiver.shown
        let open = { [weak self] (url: URL?) in
            guard let self else { return }
            self.home = url?.host
            if let url { self.view?.load(URLRequest(url: url)) } else { self.wait("Prima imposta il token, dal menu di BeCockpit.") }
        }
        if let link { open(link()) } else { receiver.cockpitURL(then: open) }
    }

    private func wait(_ text: String) {
        view?.loadHTMLString("<meta charset=utf-8><body style='background:#0f1117;color:#8b93a7;font:18px system-ui;display:grid;place-items:center;height:90vh;text-align:center'><div>\(text)</div>", baseURL: nil)
        retry?.invalidate()
        retry = Timer.scheduledTimer(withTimeInterval: 4, repeats: false) { [weak self] _ in self?.load() }
    }

    func windowWillClose(_ notification: Notification) {
        retry?.invalidate()
        panel?.contentView = nil
        view?.configuration.userContentController.removeAllScriptMessageHandlers()
        panel = nil
        view = nil  // pagina chiusa: la pulsantiera non la conta piu'
        onOpen(false)
    }

    // MARK: Tastiera

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        if message.body as? Bool == true { take() } else { release(); giveBack() }
    }

    private func take() {
        guard let panel, !panel.isKeyWindow else { return }
        panel.typing = true
        panel.makeKeyAndOrderFront(nil)
        panel.makeFirstResponder(view)
    }

    /// Ridà la tastiera al programma davanti. Vero se l'aveva la finestra.
    @discardableResult func release() -> Bool {
        guard let panel, panel.typing else { return false }
        panel.typing = false
        guard panel.isKeyWindow else { return false }
        panel.orderOut(nil)
        panel.orderFrontRegardless()
        return true
    }

    // MARK: Pagina

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let target = action.request.url else { return decisionHandler(.cancel) }
        if action.shouldPerformDownload { return decisionHandler(.download) }
        if target.scheme == "about" || (target.scheme?.hasPrefix("http") == true && target.host == home) { return decisionHandler(.allow) }
        decisionHandler(.cancel)
        if action.navigationType == .linkActivated, target.scheme == "https" { NSWorkspace.shared.open(target) }
    }
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let target = action.request.url, target.scheme?.hasPrefix("http") == true { NSWorkspace.shared.open(target) }
        return nil
    }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        if (error as NSError).code != NSURLErrorCancelled { wait("Questo Cockpit non risponde. Riprovo…<br><br><small>Per usarne un altro, tocca il nome in alto a destra.</small>") }
    }
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { load() }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let alert = NSAlert()
        alert.messageText = message
        alert.addButton(withTitle: "OK")
        alert.addButton(withTitle: "Annulla")
        NSApp.activate(ignoringOtherApps: true)
        completionHandler(alert.runModal() == .alertFirstButtonReturn)
        giveBack()
    }
    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let choose = NSOpenPanel()
        choose.allowedContentTypes = [.json, .png]
        choose.allowsMultipleSelection = parameters.allowsMultipleSelection
        NSApp.activate(ignoringOtherApps: true)
        completionHandler(choose.runModal() == .OK ? choose.urls : nil)
    }
    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) { download.delegate = self }
    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename: String, completionHandler: @escaping (URL?) -> Void) {
        let save = NSSavePanel()
        save.nameFieldStringValue = suggestedFilename
        NSApp.activate(ignoringOtherApps: true)
        guard save.runModal() == .OK, let target = save.url else { return completionHandler(nil) }
        try? FileManager.default.removeItem(at: target)  // la sostituzione l'ha gia' confermata il pannello
        completionHandler(target)
    }
}
