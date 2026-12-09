import Foundation

/// Siste versjon av selve appsiden (index.html), lastet ned fra nett. Brukes av LocalFiles.
let cachedPageURL: URL = {
    let dir = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
    try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
    return dir.appendingPathComponent("index.html")
}()

/// Henter ukens tilbud (tilbud.json) fra nett og husker siste versjon på telefonen.
/// Uten nett brukes forrige nedlastede versjon, og første gang dataene som fulgte med appen.
@MainActor
final class OfferStore: ObservableObject {
    /// Adressen der den ukentlige oppdateringen legger ukens tilbud.
    static let remoteURL = URL(string: "https://teskeland.github.io/ukens-tilbud/tilbud.json")!
    /// Appsiden: endringer som publiseres her, vises neste gang appen åpnes – uten ny bygging i Xcode.
    static let pageURL = URL(string: "https://teskeland.github.io/ukens-tilbud/app/index.html")!

    /// Endres når en ny appside er lastet ned, slik at siden lastes på nytt.
    @Published private(set) var pageStamp: String = ""

    /// JSON-teksten som sendes inn i web-appen som window.__TB
    @Published private(set) var json: String

    private static let cacheURL: URL = {
        let dir = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir.appendingPathComponent("tilbud.json")
    }()
    private var cacheURL: URL { OfferStore.cacheURL }
    private var lastCheck: Date = .distantPast
    private var running = false

    init() {
        if let cached = try? String(contentsOf: OfferStore.cacheURL, encoding: .utf8), OfferStore.isValid(cached) {
            json = cached
        } else if let url = Bundle.main.url(forResource: "tilbud", withExtension: "json", subdirectory: "Web"),
                  let bundled = try? String(contentsOf: url, encoding: .utf8), OfferStore.isValid(bundled) {
            json = bundled
        } else {
            json = "null"
        }
    }

    func refresh(force: Bool = false) async {
        if running { return }
        if !force && Date().timeIntervalSince(lastCheck) < 20 { return }
        running = true
        defer { running = false }
        var req = URLRequest(url: OfferStore.fresh(OfferStore.remoteURL), cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
        req.setValue("no-cache", forHTTPHeaderField: "Cache-Control")
        lastCheck = Date()
        await refreshPage()
        do {
            let (data, response) = try await URLSession.shared.data(for: req)
            guard (response as? HTTPURLResponse)?.statusCode == 200,
                  let text = String(data: data, encoding: .utf8),
                  OfferStore.isValid(text) else { return }
            if text != json {
                try? text.write(to: cacheURL, atomically: true, encoding: .utf8)
                json = text
            }
        } catch {
            // ingen nett: behold forrige tilbud
        }
    }

    private func refreshPage() async {
        var req = URLRequest(url: OfferStore.fresh(OfferStore.pageURL), cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
        req.setValue("no-cache", forHTTPHeaderField: "Cache-Control")
        guard let result = try? await URLSession.shared.data(for: req) else { return }
        let (data, response) = result
        guard (response as? HTTPURLResponse)?.statusCode == 200,
              let text = String(data: data, encoding: .utf8),
              text.contains("<html"), text.contains("const RAW") else { return }
        let old = try? Data(contentsOf: cachedPageURL)
        if old != data {
            try? data.write(to: cachedPageURL, options: .atomic)
            pageStamp = "\(data.count)-\(Date().timeIntervalSince1970)"
        }
    }

    /// Legger på et tidsstempel så nettets mellomlager ikke gir en gammel versjon
    private static func fresh(_ url: URL) -> URL {
        URL(string: url.absoluteString + "?v=\(Int(Date().timeIntervalSince1970))") ?? url
    }

    private static func isValid(_ text: String) -> Bool {
        guard let data = text.data(using: .utf8),
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let raw = obj["raw"] as? String else { return false }
        return raw.count > 100
    }
}
