import SwiftUI

@main
struct UkensTilbudApp: App {
    @StateObject private var store = OfferStore()
    @Environment(\.scenePhase) private var scenePhase

    var body: some Scene {
        WindowGroup {
            WebContainer(store: store)
                .ignoresSafeArea()
                .background(Color(red: 0.976, green: 0.753, blue: 0.012)) // gul topp, samme som appen
                .task { await store.refresh() }
        }
        .onChange(of: scenePhase) { phase in
            // hent nye tilbud hver gang appen åpnes igjen
            if phase == .active { Task { await store.refresh() } }
        }
    }
}
