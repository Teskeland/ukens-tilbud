# Min Handleliste – iPhone-app

## Åpne og kjøre
1. Pakk ut zip-filen og dobbeltklikk **UkensTilbud.xcodeproj** (krever Xcode 16 eller nyere).
2. Klikk på prosjektet **UkensTilbud** øverst til venstre → fanen **Signing & Capabilities** → velg din Apple-ID/ditt team under **Team**. Endre **Bundle Identifier** hvis Xcode sier at den er opptatt (f.eks. `no.teskeland.ukenstilbud2`).
3. **Simulator:** velg en iPhone øverst i Xcode og trykk ▶︎ (Cmd+R).
4. **Egen iPhone:** koble til med kabel, godta «Stol på denne datamaskinen», slå på **Utviklermodus** (Innstillinger → Personvern og sikkerhet → Utviklermodus), velg telefonen i Xcode og trykk ▶︎.
   Første gang: Innstillinger → Generelt → VPN og enhetsadministrasjon → stol på utviklerprofilen din.

## Dele med flere (TestFlight)
Krever betalt Apple Developer-konto.
1. Velg **Any iOS Device (arm64)** øverst → **Product → Archive**.
2. **Distribute App → TestFlight & App Store** → Upload.
3. I App Store Connect → appen → **TestFlight** → legg til testere (e-post). De installerer via TestFlight-appen.

## Slik virker appen
- **Tilbudene** hentes automatisk fra `https://teskeland.github.io/ukens-tilbud/tilbud.json` når appen åpnes (maks hvert 15. minutt). Uten nett vises forrige ukes nedlastede tilbud. Adressen står i `OfferStore.swift`.
- **Selve appsiden** (`index.html`) hentes fra `https://teskeland.github.io/ukens-tilbud/app/index.html` hver gang appen åpnes. Endringer som publiseres der, vises på telefonen neste gang appen åpnes – uten ny bygging i Xcode.
- **Nye produktbilder** hentes fra samme sted (`…/ukens-tilbud/img/`) hvis de ikke finnes i appen.
- **Kvitteringer** leses på telefonen med Apples tekstgjenkjenning (`ReceiptReader.swift`) – ingen server, ingen kostnad, virker uten nett.
- **Handleliste, Min butikk og budsjett** lagres på telefonen.
- Selve appen er `Web/index.html` (samme side som i Claude). Feilsøking: Safari på Mac → Utvikle → [telefonen/simulatoren] → Ukens tilbud.

## Filer
- `UkensTilbud/UkensTilbudApp.swift` – oppstart, henter nye tilbud når appen åpnes
- `UkensTilbud/WebContainer.swift` – viser web-appen og serverer filene i `Web/`
- `UkensTilbud/OfferStore.swift` – laster ned og husker ukens tilbud
- `UkensTilbud/ReceiptReader.swift` – kvitteringslesing med Vision
- `Web/` – web-appen, bilder og tilbudene som følger med appen første gang
