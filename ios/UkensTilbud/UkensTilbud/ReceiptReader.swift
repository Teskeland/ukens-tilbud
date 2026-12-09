import UIKit
import Vision
import WebKit

/// Leser kvitteringsbilder med Apples tekstgjenkjenning (Vision) på telefonen – uten nett og uten kostnad.
/// Web-appen sender bildet som data-URL (JPEG) og får tilbake tekstrader { rows: [...] },
/// der tekst som står på samme linje (varenavn til venstre, pris til høyre) er slått sammen.
final class ReceiptReader: NSObject, WKScriptMessageHandlerWithReply {

    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage,
                               replyHandler: @escaping (Any?, String?) -> Void) {
        let inputs: [String]
        if let one = message.body as? String { inputs = [one] }
        else if let many = message.body as? [String] { inputs = many }
        else { replyHandler(nil, "Fant ikke noe bilde"); return }

        DispatchQueue.global(qos: .userInitiated).async {
            var rows: [String] = []
            for item in inputs {
                let b64 = item.components(separatedBy: ",").last ?? item
                guard let data = Data(base64Encoded: b64, options: .ignoreUnknownCharacters),
                      let image = UIImage(data: data), let cg = image.cgImage else { continue }
                rows.append(contentsOf: ReceiptReader.readRows(cg))
            }
            DispatchQueue.main.async { replyHandler(["rows": rows], nil) }
        }
    }

    static func readRows(_ image: CGImage) -> [String] {
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.usesLanguageCorrection = false // kvitteringer er fulle av forkortelser
        request.minimumTextHeight = 0.006
        if let supported = try? request.supportedRecognitionLanguages() {
            let wanted = ["nb-NO", "no-NO", "sv-SE", "da-DK", "en-US"].filter { supported.contains($0) }
            if !wanted.isEmpty { request.recognitionLanguages = wanted }
        }
        let handler = VNImageRequestHandler(cgImage: image, orientation: .up, options: [:])
        do { try handler.perform([request]) } catch { return [] }
        let found = request.results ?? []

        struct Piece { let x: CGFloat; let y: CGFloat; let h: CGFloat; let text: String }
        let pieces: [Piece] = found.compactMap { (obs: VNRecognizedTextObservation) -> Piece? in
            guard let best = obs.topCandidates(1).first else { return nil }
            let box = obs.boundingBox // 0–1, origo nede til venstre
            return Piece(x: box.minX, y: box.midY, h: box.height, text: best.string)
        }.sorted { $0.y > $1.y } // ovenfra og ned

        // samle biter som står på samme høyde til én rad
        var lines: [[Piece]] = []
        for p in pieces {
            if var last = lines.last, let ref = last.first,
               abs(ref.y - p.y) < max(ref.h, p.h) * 0.55 {
                last.append(p)
                lines[lines.count - 1] = last
            } else {
                lines.append([p])
            }
        }
        return lines.map { $0.sorted { $0.x < $1.x }.map(\.text).joined(separator: "   ") }
    }
}
