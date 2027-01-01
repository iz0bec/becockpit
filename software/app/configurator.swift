// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Configuratore dei profili nell'app: le pagine del Raspberry, incluse nell'app, funzionano anche a Raspberry spento.
// La logica sta in server/web/offline.js; qui ci sono solo file, richieste firmate al Raspberry e finestre di sistema.
import AppKit
import CryptoKit
import WebKit

/// File dei profili sul Mac: stato.json, profili.json, base.json e le copie in copie/.
final class ProfileFolder {
    let url: URL
    static let keep = 30
    init(_ url: URL) { self.url = url }

    private func file(_ name: String) -> URL? {
        guard name.range(of: #"^(copie/)?[A-Za-z0-9-]{1,40}\.json$"#, options: .regularExpression) != nil else { return nil }
        return url.appendingPathComponent(name)
    }
    func read(_ name: String) -> String? { file(name).flatMap { try? String(contentsOf: $0, encoding: .utf8) } }
    func write(_ name: String, _ text: String) throws {
        guard let target = file(name) else { throw CocoaError(.fileWriteInvalidFileName) }
        try FileManager.default.createDirectory(at: target.deletingLastPathComponent(), withIntermediateDirectories: true,
                                                attributes: [.posixPermissions: 0o700])
        try Data(text.utf8).write(to: target, options: .atomic)
        try FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: target.path)
    }
    func copies() -> [String] {
        let found = (try? FileManager.default.contentsOfDirectory(atPath: url.appendingPathComponent("copie").path)) ?? []
        return found.filter { $0.hasSuffix(".json") }.map { String($0.dropLast(5)) }.sorted(by: >)
    }
    /// Il profilo attivo cambia di continuo: non conta.
    private static func content(_ text: String) -> NSDictionary? {
        guard var doc = (try? JSONSerialization.jsonObject(with: Data(text.utf8))) as? [String: Any], doc["profiles"] is [String: Any] else { return nil }
        for key in ["active", "format", "version", "icons"] { doc[key] = nil }
        return doc as NSDictionary
    }
    /// Nuova copia, se diversa dall'ultima. Restano le ultime 30.
    @discardableResult func backup(_ text: String) -> Bool {
        guard let new = Self.content(text) else { return false }
        if let last = copies().first, let old = read("copie/\(last).json"), Self.content(old) == new { return false }
        let format = DateFormatter()
        format.locale = Locale(identifier: "en_US_POSIX")
        format.dateFormat = "yyyyMMdd-HHmmss"
        var name = format.string(from: Date())
        while copies().contains(name) { name += "b" }
        guard (try? write("copie/\(name).json", text)) != nil else { return false }
        for old in copies().dropFirst(Self.keep) { try? FileManager.default.removeItem(at: url.appendingPathComponent("copie/\(old).json")) }
        return true
    }
}

final class Configurator: NSObject, WKScriptMessageHandlerWithReply, WKURLSchemeHandler, WKUIDelegate, WKNavigationDelegate, NSWindowDelegate {
    let receiver: Receiver, files: ProfileFolder, web: URL
    var window: NSWindow?, view: WKWebView?
    var port = 8080
    private var lastCopy = Date.distantPast

    init(_ receiver: Receiver) {
        self.receiver = receiver
        files = ProfileFolder(receiver.folder.appendingPathComponent("Profili"))
        let sources = Bundle.main.executableURL!.deletingLastPathComponent()
        web = Bundle.main.resourceURL.map { $0.appendingPathComponent("web") }.flatMap { FileManager.default.fileExists(atPath: $0.path) ? $0 : nil }
            ?? sources.appendingPathComponent("web")
    }

    // MARK: Raspberry

    /// Richiesta firmata con il token: niente PIN e nessun accesso da ricordare.
    func request(_ method: String, _ path: String, _ body: String?, done: @escaping (Int, String) -> Void) {
        guard !receiver.config.token.isEmpty, path.hasPrefix("/api/"), let url = URL(string: "http://\(receiver.raspberry):\(port)\(path)") else { return done(0, "") }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 5)
        let data = Data((body ?? "").utf8), now = Int(Date().timeIntervalSince1970), once = UUID().uuidString
        let digest = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
        let sign = HMAC<SHA256>.authenticationCode(for: Data("api \(now) \(once) \(method) \(path) \(digest)".utf8),
                                                   using: SymmetricKey(data: Data(receiver.config.token.utf8)))
        request.httpMethod = method
        if body != nil { request.httpBody = data; request.setValue("application/json", forHTTPHeaderField: "Content-Type") }
        request.setValue("\(now) \(once) \(sign.map { String(format: "%02x", $0) }.joined())", forHTTPHeaderField: "X-BeCockpit")
        URLSession.shared.dataTask(with: request) { data, response, _ in
            let code = (response as? HTTPURLResponse)?.statusCode ?? 0
            DispatchQueue.main.async { done(code, data.map { String(decoding: $0, as: UTF8.self) } ?? "") }
        }.resume()
    }

    /// Copia automatica dei profili del Raspberry, al massimo ogni 10 minuti e solo se cambiati.
    func copyFromRaspberry() {
        guard receiver.online, -lastCopy.timeIntervalSinceNow > 600 else { return }
        lastCopy = Date()
        request("GET", "/api/export", nil) { [weak self] code, text in if code == 200 { self?.files.backup(text) } }
    }

    // MARK: Finestra

    func load() {
        let setup = WKWebViewConfiguration()
        setup.setURLSchemeHandler(self, forURLScheme: "becockpit")
        setup.userContentController.addScriptMessageHandler(self, contentWorld: .page, name: "mac")
        setup.websiteDataStore = .nonPersistent()
        let view = WKWebView(frame: NSRect(x: 0, y: 0, width: 1000, height: 760), configuration: setup)
        view.uiDelegate = self
        view.navigationDelegate = self
        view.load(URLRequest(url: URL(string: "becockpit://app/index.html")!))
        self.view = view
    }

    func show() {
        if window == nil {
            load()
            let created = NSWindow(contentRect: view!.frame, styleMask: [.titled, .closable, .resizable, .miniaturizable], backing: .buffered, defer: false)
            created.title = "BeCockpit – Profili"
            created.isReleasedWhenClosed = false
            created.contentView = view
            created.minSize = NSSize(width: 700, height: 500)
            created.delegate = self
            created.center()
            window = created
        }
        NSApp.activate(ignoringOtherApps: true)
        window!.makeKeyAndOrderFront(nil)
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        view?.evaluateJavaScript("dirty") { [weak self] value, _ in
            guard let self else { return }
            if value as? Bool == true, !self.ask("Chiudere senza salvare le modifiche?") { return }
            self.window?.orderOut(nil)
            self.window = nil
            self.view = nil
        }
        return false
    }

    private func ask(_ text: String) -> Bool {
        let alert = NSAlert()
        alert.messageText = text
        alert.addButton(withTitle: "OK")
        alert.addButton(withTitle: "Annulla")
        return alert.runModal() == .alertFirstButtonReturn
    }

    // MARK: Pagine incluse nell'app

    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        let name = task.request.url!.lastPathComponent
        let types = ["html": "text/html", "js": "text/javascript", "css": "text/css"]
        guard let type = types[(name as NSString).pathExtension], let data = try? Data(contentsOf: web.appendingPathComponent(name)) else {
            return task.didFailWithError(CocoaError(.fileNoSuchFile))
        }
        task.didReceive(HTTPURLResponse(url: task.request.url!, statusCode: 200, httpVersion: nil, headerFields: ["Content-Type": type + "; charset=utf-8"])!)
        task.didReceive(data)
        task.didFinish()
    }
    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {}

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        decisionHandler(action.request.url?.scheme == "becockpit" ? .allow : .cancel)
    }
    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        completionHandler(receiver.dryRun || ask(message))
    }
    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.json, .png]
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        completionHandler(panel.runModal() == .OK ? panel.urls : nil)
    }

    // MARK: Richieste della pagina

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage, replyHandler: @escaping (Any?, String?) -> Void) {
        guard message.frameInfo.request.url?.scheme == "becockpit", let body = message.body as? [String: Any], let action = body["action"] as? String
        else { return replyHandler(nil, "richiesta non valida") }
        let name = body["name"] as? String ?? "", text = body["text"] as? String
        switch action {
        case "read": replyHandler(files.read(name), nil)
        case "write":
            do { try files.write(name, text ?? ""); replyHandler(true, nil) } catch { replyHandler(nil, "Non salvato: \(error.localizedDescription)") }
        case "copies": replyHandler(files.copies(), nil)
        case "backup": replyHandler(files.backup(text ?? ""), nil)
        case "http":
            request(body["method"] as? String ?? "GET", body["path"] as? String ?? "", text) { replyHandler(["status": $0, "text": $1], nil) }
        case "save":
            let panel = NSSavePanel()
            panel.nameFieldStringValue = name
            guard panel.runModal() == .OK, let target = panel.url else { return replyHandler(false, nil) }
            do { try Data((text ?? "").utf8).write(to: target, options: .atomic); replyHandler(true, nil) } catch { replyHandler(nil, error.localizedDescription) }
        default: replyHandler(nil, "azione sconosciuta")
        }
    }
}
