import CloudKit
import UIKit
import WebKit

/// Delt handleliste via iCloud (CloudKit).
/// Eieren lager en egen sone «Handleliste» i sin private iCloud-database og deler hele sonen (CKShare).
/// De som blir med, leser og skriver samme sone gjennom sin delte database.
/// Hver vare er én post (Vare): id, done (avhuket) og item (varen som JSON, så den kan vises hos alle).
/// Lagringen skjer på eierens iCloud-konto – det koster ingenting for utvikleren.
@MainActor
final class ShareSync: NSObject {
    static let shared = ShareSync()
    static let containerID = "iCloud.no.teskeland.ukenstilbud"
    static let zoneName = "Handleliste"

    let container = CKContainer(identifier: ShareSync.containerID)
    weak var web: WKWebView?

    private var timer: Timer?
    private var pulling = false
    private var gen = 0            // økes ved hver lokal endring; eldre hentinger forkastes
    private var justJoined = false // satt når man har godtatt en invitasjon før siden var klar
    private var activeShare: CKShare?

    // MARK: lagret tilstand
    private let ud = UserDefaults.standard
    private var role: String? {   // "owner" eller "member"
        get { ud.string(forKey: "share.role") }
        set { ud.set(newValue, forKey: "share.role") }
    }
    private var zoneOwner: String? {
        get { ud.string(forKey: "share.owner") }
        set { ud.set(newValue, forKey: "share.owner") }
    }
    private var zoneID: CKRecordZone.ID? {
        guard role != nil else { return nil }
        return CKRecordZone.ID(zoneName: ShareSync.zoneName, ownerName: zoneOwner ?? CKCurrentUserDefaultName)
    }
    private var db: CKDatabase {
        role == "member" ? container.sharedCloudDatabase : container.privateCloudDatabase
    }

    // MARK: polling mens appen er åpen
    func resume() {
        timer?.invalidate()
        guard role != nil else { return }
        timer = Timer.scheduledTimer(withTimeInterval: 6, repeats: true) { _ in
            Task { @MainActor in await ShareSync.shared.pullToWeb() }
        }
        Task { await pullToWeb() }
    }

    func pause() { timer?.invalidate(); timer = nil }

    // MARK: meldinger fra web-appen
    func handle(_ body: [String: Any]) async -> (Any?, String?) {
        let op = body["op"] as? String ?? ""
        do {
            switch op {
            case "status":
                let joined = justJoined
                justJoined = false
                return (["active": role != nil, "role": role ?? "", "joined": joined], nil)
            case "start":
                try await start()
                return (["active": true, "role": "owner"], nil)
            case "manage":
                try await manage()
                return (["active": role != nil, "role": role ?? ""], nil)
            case "push":
                let ch = body["ch"] as? [[String: Any]] ?? []
                try await push(ch)
                return (["ok": true], nil)
            case "pull":
                let items = try await fetchAll()
                return (["items": items], nil)
            default:
                return (nil, "Ukjent handling")
            }
        } catch {
            if isGone(error) { end(); return (nil, "Den delte lista finnes ikke lenger.") }
            return (nil, message(for: error))
        }
    }

    // MARK: eier starter deling
    private func start() async throws {
        try await requireAccount()
        if role == "member" { try await manage(); return }
        let zone = CKRecordZone(zoneName: ShareSync.zoneName)
        _ = try await container.privateCloudDatabase.modifyRecordZones(saving: [zone], deleting: [])
        role = "owner"
        zoneOwner = CKCurrentUserDefaultName
        let shareID = CKRecord.ID(recordName: CKRecordNameZoneWideShare, zoneID: zone.zoneID)
        var share = try? await container.privateCloudDatabase.record(for: shareID) as? CKShare
        if share == nil {
            // ny deling: tøm gamle varer i sonen, web-appen sender så hele lista
            let old = try await fetchAllIDs()
            if !old.isEmpty {
                _ = try await container.privateCloudDatabase.modifyRecords(saving: [], deleting: old, savePolicy: .changedKeys, atomically: false)
            }
            let s = CKShare(recordZoneID: zone.zoneID)
            s[CKShare.SystemFieldKey.title] = "Handleliste" as CKRecordValue
            if let logo = ShareSync.logoPNG() { s[CKShare.SystemFieldKey.thumbnailImageData] = logo as CKRecordValue }
            s.publicPermission = .none
            let res = try await container.privateCloudDatabase.modifyRecords(saving: [s], deleting: [])
            if case .success(let rec)? = res.saveResults[s.recordID], let saved = rec as? CKShare { share = saved } else { share = s }
        }
        resume()
        if let share { present(share) }
    }

    /// Viser Apples deleark: inviter flere, se hvem som er med, slutt å dele / forlat lista.
    private func manage() async throws {
        guard let zoneID else { return }
        let id = CKRecord.ID(recordName: CKRecordNameZoneWideShare, zoneID: zoneID)
        guard let share = try await db.record(for: id) as? CKShare else { return }
        present(share)
    }

    private func present(_ share: CKShare) {
        activeShare = share
        let vc = UICloudSharingController(share: share, container: container)
        vc.availablePermissions = [.allowReadWrite, .allowPrivate, .allowPublic]
        vc.delegate = self
        guard let top = ShareSync.topController() else { return }
        vc.popoverPresentationController?.sourceView = top.view
        top.present(vc, animated: true)
    }

    // MARK: godta invitasjon
    func accept(_ metadata: CKShare.Metadata) async {
        let zone = metadata.share.recordID.zoneID
        if metadata.participantRole == .owner {
            role = "owner"; zoneOwner = CKCurrentUserDefaultName
        } else {
            do { _ = try await container.accept(metadata) } catch {
                await say("Kunne ikke bli med i lista: \(message(for: error))"); return
            }
            role = "member"; zoneOwner = zone.ownerName
        }
        resume()
        justJoined = true
        web?.evaluateJavaScript("window.__shareJoined&&window.__shareJoined();0", completionHandler: nil)
    }

    // MARK: skriv og les
    private func push(_ changes: [[String: Any]]) async throws {
        guard let zoneID else { return }
        gen += 1
        var save: [CKRecord] = []
        var delete: [CKRecord.ID] = []
        for c in changes {
            guard let id = c["id"] as? String else { continue }
            let rid = CKRecord.ID(recordName: ShareSync.recordName(id), zoneID: zoneID)
            if (c["del"] as? Int ?? 0) == 1 { delete.append(rid); continue }
            let r = CKRecord(recordType: "Vare", recordID: rid)
            r["id"] = id as CKRecordValue
            r["done"] = (c["done"] as? Int ?? 0) as CKRecordValue
            if let item = c["item"] as? String, !item.isEmpty { r["item"] = item as CKRecordValue }
            save.append(r)
        }
        guard !save.isEmpty || !delete.isEmpty else { return }
        // changedKeys: overskriv feltene uten å hente posten først
        _ = try await db.modifyRecords(saving: save, deleting: delete, savePolicy: .changedKeys, atomically: false)
        gen += 1
    }

    private func changes() async throws -> [CKRecord] {
        guard let zoneID else { return [] }
        var out: [CKRecord] = []
        var token: CKServerChangeToken? = nil
        var more = true
        while more {
            let r = try await db.recordZoneChanges(inZoneWith: zoneID, since: token)
            for (_, res) in r.modificationResultsByID {
                if let m = try? res.get(), m.record.recordType == "Vare" { out.append(m.record) }
            }
            token = r.changeToken
            more = r.moreComing
        }
        return out
    }

    private func fetchAll() async throws -> [[String: Any]] {
        try await changes().map { r in
            ["id": r["id"] as? String ?? "", "done": r["done"] as? Int ?? 0, "item": r["item"] as? String ?? ""]
        }.filter { !(($0["id"] as? String) ?? "").isEmpty }
    }

    private func fetchAllIDs() async throws -> [CKRecord.ID] {
        try await changes().map(\.recordID)
    }

    private func pullToWeb() async {
        guard role != nil, !pulling, let web else { return }
        pulling = true
        defer { pulling = false }
        let g = gen
        do {
            let items = try await fetchAll()
            guard g == gen else { return } // lokal endring underveis – vent på neste runde
            let data = try JSONSerialization.data(withJSONObject: items)
            let json = String(data: data, encoding: .utf8) ?? "[]"
            web.evaluateJavaScript("window.__shareIn&&window.__shareIn(\(json));0", completionHandler: nil)
        } catch {
            if isGone(error) { end() }
        }
    }

    private func end() {
        role = nil; zoneOwner = nil; activeShare = nil
        pause()
        web?.evaluateJavaScript("window.__shareEnded&&window.__shareEnded();0", completionHandler: nil)
    }

    // MARK: hjelpere
    private func requireAccount() async throws {
        let status = try await container.accountStatus()
        guard status == .available else {
            throw NSError(domain: "share", code: 1, userInfo: [NSLocalizedDescriptionKey:
                "Logg inn på iCloud i Innstillinger på iPhone for å dele lista."])
        }
    }

    private func isGone(_ error: Error) -> Bool {
        guard let ck = error as? CKError else { return false }
        if ck.code == .zoneNotFound || ck.code == .userDeletedZone { return true }
        if ck.code == .unknownItem { return role == "member" }
        if ck.code == .partialFailure, let parts = ck.partialErrorsByItemID?.values {
            return parts.contains { ($0 as? CKError)?.code == .zoneNotFound }
        }
        return false
    }

    private func message(for error: Error) -> String {
        if let ck = error as? CKError {
            switch ck.code {
            case .notAuthenticated: return "Logg inn på iCloud i Innstillinger på iPhone."
            case .networkUnavailable, .networkFailure: return "Ingen nettforbindelse."
            case .quotaExceeded: return "iCloud-lagringen er full."
            default: break
            }
        }
        return error.localizedDescription
    }

    private func say(_ text: String) async {
        let js = "window.__shareMsg&&window.__shareMsg(\(ShareSync.jsString(text)))"
        web?.evaluateJavaScript(js + ";0", completionHandler: nil)
    }

    static func jsString(_ s: String) -> String {
        let d = (try? JSONSerialization.data(withJSONObject: [s])) ?? Data("[\"\"]".utf8)
        let a = String(data: d, encoding: .utf8) ?? "[\"\"]"
        return String(a.dropFirst().dropLast())
    }

    /// Appens logo som miniatyr i invitasjonen (Meldinger viser den på lenkekortet).
    static func logoPNG() -> Data? {
        let web = Bundle.main.resourceURL?.appendingPathComponent("Web", isDirectory: true)
        for name in ["icon-180.png", "logo.webp", "icon-192.png"] {
            if let url = web?.appendingPathComponent(name), let d = try? Data(contentsOf: url),
               let img = UIImage(data: d), let png = img.pngData() { return png }
        }
        return nil
    }

    /// Post-navn må være ASCII; vare-id-er kan inneholde hva som helst.
    static func recordName(_ id: String) -> String {
        "v" + String(Data(id.utf8).map { String(format: "%02x", $0) }.joined().prefix(240))
    }

    static func topController() -> UIViewController? {
        let scene = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
            .first { $0.activationState == .foregroundActive } ?? UIApplication.shared.connectedScenes.first as? UIWindowScene
        var top = scene?.windows.first { $0.isKeyWindow }?.rootViewController ?? scene?.windows.first?.rootViewController
        while let next = top?.presentedViewController { top = next }
        return top
    }
}

extension ShareSync: UICloudSharingControllerDelegate {
    nonisolated func itemTitle(for csc: UICloudSharingController) -> String? { "Handleliste" }

    nonisolated func cloudSharingController(_ csc: UICloudSharingController, failedToSaveShareWithError error: Error) {}

    nonisolated func cloudSharingControllerDidStopSharing(_ csc: UICloudSharingController) {
        // eier sluttet å dele, eller medlem forlot lista
        Task { @MainActor in ShareSync.shared.end() }
    }
}

/// Broen web-appen bruker: window.webkit.messageHandlers.share.postMessage({op: ...})
final class ShareBridge: NSObject, WKScriptMessageHandlerWithReply {
    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage,
                               replyHandler: @escaping (Any?, String?) -> Void) {
        let body = message.body as? [String: Any] ?? [:]
        Task { @MainActor in
            let (res, err) = await ShareSync.shared.handle(body)
            replyHandler(res, err)
        }
    }
}

/// Tar imot invitasjoner (lenke fra Meldinger) både når appen kjører og når den startes av lenken.
final class AppDelegate: NSObject, UIApplicationDelegate {
    func application(_ application: UIApplication,
                     configurationForConnecting session: UISceneSession,
                     options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let c = UISceneConfiguration(name: nil, sessionRole: session.role)
        c.delegateClass = SceneDelegate.self
        return c
    }
}

final class SceneDelegate: NSObject, UIWindowSceneDelegate {

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
        if let m = options.cloudKitShareMetadata {
            Task { @MainActor in await ShareSync.shared.accept(m) }
        }
    }

    func windowScene(_ windowScene: UIWindowScene, userDidAcceptCloudKitShareWith metadata: CKShare.Metadata) {
        Task { @MainActor in await ShareSync.shared.accept(metadata) }
    }
}
