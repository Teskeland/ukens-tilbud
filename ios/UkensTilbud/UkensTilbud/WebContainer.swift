import SwiftUI
import WebKit

/// Viser web-appen (Web/index.html) i et WKWebView.
/// Filene serveres fra appen via adressen tilbud://app/ slik at lagring (handleliste, budsjett) virker som i nettleseren.
struct WebContainer: UIViewRepresentable {
    @ObservedObject var store: OfferStore

    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.setURLSchemeHandler(LocalFiles(), forURLScheme: "tilbud")
        config.websiteDataStore = .default()
        config.allowsInlineMediaPlayback = true
        let ucc = config.userContentController
        ucc.addScriptMessageHandler(ReceiptReader(), contentWorld: .page, name: "ocr")
        ucc.addScriptMessageHandler(ShareBridge(), contentWorld: .page, name: "share") // delt handleliste (iCloud)
        ucc.addUserScript(Coordinator.dataScript(store.json))

        let web = WKWebView(frame: .zero, configuration: config)
        web.isOpaque = false
        web.backgroundColor = .clear
        web.scrollView.contentInsetAdjustmentBehavior = .never // siden håndterer safe area selv
        web.allowsBackForwardNavigationGestures = false
        web.navigationDelegate = context.coordinator
        if #available(iOS 16.4, *) { web.isInspectable = true } // Safari > Utvikle for feilsøking
        context.coordinator.loadedJSON = store.json
        context.coordinator.loadedPage = store.pageStamp
        web.load(URLRequest(url: URL(string: "tilbud://app/index.html")!))
        ShareSync.shared.web = web
        return web
    }

    func updateUIView(_ web: WKWebView, context: Context) {
        // nye tilbud lastet ned: bytt data og last siden på nytt
        guard context.coordinator.loadedJSON != store.json || context.coordinator.loadedPage != store.pageStamp else { return }
        context.coordinator.loadedJSON = store.json
        context.coordinator.loadedPage = store.pageStamp
        let ucc = web.configuration.userContentController
        ucc.removeAllUserScripts()
        ucc.addUserScript(Coordinator.dataScript(store.json))
        web.reload()
    }

    final class Coordinator: NSObject, WKNavigationDelegate {
        var loadedJSON = ""
        var loadedPage = ""

        static func dataScript(_ json: String) -> WKUserScript {
            WKUserScript(source: "window.__TB = \(json);", injectionTime: .atDocumentStart, forMainFrameOnly: true)
        }

        // lenker til butikkenes nettsider åpnes i Safari
        func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                     decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
            if let url = action.request.url, let scheme = url.scheme?.lowercased(),
               (scheme == "http" || scheme == "https"), action.targetFrame?.isMainFrame ?? true,
               action.navigationType == .linkActivated || action.targetFrame == nil {
                UIApplication.shared.open(url)
                decisionHandler(.cancel)
                return
            }
            decisionHandler(.allow)
        }
    }
}

/// Serverer filene i Web-mappen til web-appen.
final class LocalFiles: NSObject, WKURLSchemeHandler {
    private let root: URL = Bundle.main.resourceURL!.appendingPathComponent("Web", isDirectory: true)

    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url else { return }
        var path = url.path.removingPercentEncoding ?? url.path
        if path.isEmpty || path == "/" { path = "/index.html" }
        var file = root.appendingPathComponent(String(path.dropFirst())).standardizedFileURL
        // nyeste appside fra nett, hvis den er lastet ned
        if path == "/index.html", FileManager.default.fileExists(atPath: cachedPageURL.path) { file = cachedPageURL }
        guard file == cachedPageURL || file.path.hasPrefix(root.standardizedFileURL.path),
              let data = try? Data(contentsOf: file) else {
            let resp = HTTPURLResponse(url: url, statusCode: 404, httpVersion: "HTTP/1.1", headerFields: nil)!
            task.didReceive(resp)
            task.didFinish()
            return
        }
        let resp = HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1",
                                   headerFields: ["Content-Type": LocalFiles.mime(file.pathExtension),
                                                  "Content-Length": "\(data.count)",
                                                  "Cache-Control": "no-cache"])!
        task.didReceive(resp)
        task.didReceive(data)
        task.didFinish()
    }

    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {}

    static func mime(_ ext: String) -> String {
        switch ext.lowercased() {
        case "html": return "text/html; charset=utf-8"
        case "js": return "text/javascript; charset=utf-8"
        case "css": return "text/css; charset=utf-8"
        case "json", "webmanifest": return "application/json; charset=utf-8"
        case "webp": return "image/webp"
        case "png": return "image/png"
        case "jpg", "jpeg": return "image/jpeg"
        case "svg": return "image/svg+xml"
        default: return "application/octet-stream"
        }
    }
}
