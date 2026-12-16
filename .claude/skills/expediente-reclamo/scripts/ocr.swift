import Foundation
import Vision
import AppKit
// uso: swift ocr.swift img1.png img2.png ... -> JSON {archivo: [[texto, x, y, w, h], ...]} (píxeles, origen arriba-izq)
var out: [String: [[Any]]] = [:]
for path in CommandLine.arguments.dropFirst() {
    guard let img = NSImage(contentsOfFile: path),
          let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
    let W = Double(cg.width), H = Double(cg.height)
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.recognitionLanguages = ["es-MX", "es-ES"]
    req.usesLanguageCorrection = false
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    var lines: [[Any]] = []
    for o in req.results ?? [] {
        guard let t = o.topCandidates(1).first else { continue }
        let b = o.boundingBox
        lines.append([t.string, b.minX * W, (1 - b.maxY) * H, b.width * W, b.height * H])
    }
    out[(path as NSString).lastPathComponent] = lines
}
let data = try! JSONSerialization.data(withJSONObject: out, options: [])
FileHandle.standardOutput.write(data)
