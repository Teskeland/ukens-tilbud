import SwiftUI

@main
struct UkensTilbudApp: App {
    @StateObject private var store = OfferStore()
    @Environment(\.scenePhase) private var scenePhase

    var body: some Scene {
        WindowGroup {
            WebContainer(store: store)
                .ignoresSafeArea()
                .background(Color(red: 1.0, green: 0.882, blue: 0.302)) // gul topp, samme som appen
                .task { await store.refresh() }
        }
        .onChange(of: scenePhase) { phase in
            // hent nye tilbud hver gang appen åpnes igjen
            if phase == .active { Task { await store.refresh() } }
        }
    }
}
