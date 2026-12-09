#!/usr/bin/env swift
// Offline macOS CoreAudio studio BGM renderer using built-in gs_instruments.dls.
// Styles:
//   - comedy_erhu : Playful Chinese market pizzicato/koto -> dramatic crying Erhu solo -> cheerful snap-back
//   - funky_promo : 130 BPM high-energy Funk-Pop food marketing beat (kick/clap/slap bass/funk guitar/brass)
//   - pop_fresh   : 126 BPM trendy D-Major Kalimba dance-pop beat (fresh audio fingerprint for multi-episode runs)

import Foundation
import AVFoundation

var style = "funky_promo"
var duration: Double = 20.5
var breakStart: Double = -1.0
var breakEnd: Double = -1.0
var outPath = "bgm.wav"

let args = CommandLine.arguments
var i = 1
while i < args.count {
    switch args[i] {
    case "--style":       if i + 1 < args.count { style = args[i + 1]; i += 1 }
    case "--duration":    if i + 1 < args.count { duration = Double(args[i + 1]) ?? duration; i += 1 }
    case "--break-start": if i + 1 < args.count { breakStart = Double(args[i + 1]) ?? breakStart; i += 1 }
    case "--break-end":   if i + 1 < args.count { breakEnd = Double(args[i + 1]) ?? breakEnd; i += 1 }
    case "--out":         if i + 1 < args.count { outPath = args[i + 1]; i += 1 }
    case "--help", "-h":
        print("Usage: swift render_bgm.swift --style <comedy_erhu|funky_promo|pop_fresh> --duration <sec> [--break-start <sec> --break-end <sec>] --out <out.wav>")
        exit(0)
    default: break
    }
    i += 1
}

let dlsURL = URL(fileURLWithPath: "/System/Library/Components/CoreAudio.component/Contents/Resources/gs_instruments.dls")
let sampleRate: Double = 44100.0
let format = AVAudioFormat(standardFormatWithSampleRate: sampleRate, channels: 2)!

let engine = AVAudioEngine()
let submixer = AVAudioMixerNode()
let reverb = AVAudioUnitReverb()
reverb.loadFactoryPreset(style == "comedy_erhu" ? .mediumRoom : .smallRoom)
reverb.wetDryMix = (style == "comedy_erhu") ? 16.0 : 11.0

let s1 = AVAudioUnitSampler()
let s2 = AVAudioUnitSampler()
let s3 = AVAudioUnitSampler()
let s4 = AVAudioUnitSampler()
let s5 = AVAudioUnitSampler()
let perc = AVAudioUnitSampler()

engine.attach(submixer)
engine.attach(reverb)
for s in [s1, s2, s3, s4, s5, perc] {
    engine.attach(s)
    engine.connect(s, to: submixer, format: format)
}
engine.connect(submixer, to: reverb, format: format)
engine.connect(reverb, to: engine.mainMixerNode, format: format)

try engine.enableManualRenderingMode(.offline, format: format, maximumFrameCount: 512)
try engine.start()

// IMPORTANT: Always load SoundBank instruments AFTER engine.start() on macOS CoreAudio!
let melBank = UInt8(kAUSampler_DefaultMelodicBankMSB)
let perBank = UInt8(kAUSampler_DefaultPercussionBankMSB)
let lsb     = UInt8(kAUSampler_DefaultBankLSB)
try perc.loadSoundBankInstrument(at: dlsURL, program: 0, bankMSB: perBank, bankLSB: lsb)

enum Kind {
    case on(AVAudioUnitSampler, UInt8, UInt8)
    case off(AVAudioUnitSampler, UInt8)
    case bend(AVAudioUnitSampler, UInt16)
    case cc(AVAudioUnitSampler, UInt8, UInt8)
}
struct Ev { let t: Double; let k: Kind }
var evs: [Ev] = []

func add(_ s: AVAudioUnitSampler, _ n: UInt8, _ v: UInt8, _ t: Double, _ dur: Double) {
    guard t < duration - 0.05 else { return }
    evs.append(Ev(t: t, k: .on(s, n, v)))
    evs.append(Ev(t: min(duration - 0.02, t + dur), k: .off(s, n)))
}

func addBend(_ s: AVAudioUnitSampler, start: Double, dur: Double, fromSemi: Double, toSemi: Double, vibHz: Double = 0, vibSemi: Double = 0) {
    let steps = max(4, Int(dur / 0.02))
    for k in 0...steps {
        let f = Double(k) / Double(steps)
        var semi = fromSemi + (toSemi - fromSemi) * f
        if vibHz > 0 {
            let env = min(1.0, f * 2.5) * min(1.0, (1.0 - f) * 4.0)
            semi += sin(2.0 * Double.pi * vibHz * (f * dur)) * vibSemi * env
        }
        let val = max(0, min(16383, Int(8192.0 + semi * 4096.0)))
        evs.append(Ev(t: start + f * dur, k: .bend(s, UInt16(val))))
    }
}

if style == "comedy_erhu" {
    try s1.loadSoundBankInstrument(at: dlsURL, program: 45, bankMSB: melBank, bankLSB: lsb)  // Pizzicato
    try s2.loadSoundBankInstrument(at: dlsURL, program: 107, bankMSB: melBank, bankLSB: lsb) // Koto
    try s3.loadSoundBankInstrument(at: dlsURL, program: 32, bankMSB: melBank, bankLSB: lsb)  // Upright Bass
    try s4.loadSoundBankInstrument(at: dlsURL, program: 110, bankMSB: melBank, bankLSB: lsb) // Fiddle / Erhu
    try s5.loadSoundBankInstrument(at: dlsURL, program: 9, bankMSB: melBank, bankLSB: lsb)   // Glockenspiel
    s1.volume = 0.88; s1.pan = -0.15
    s2.volume = 0.72; s2.pan =  0.22
    s3.volume = 0.85; s3.pan =  0.00
    s4.volume = 0.92; s4.pan =  0.00
    s5.volume = 0.48; s5.pan =  0.15
    perc.volume = 0.36

    let erhuStart = breakStart > 0 ? breakStart : duration * 0.40
    let erhuEnd   = breakEnd > erhuStart ? breakEnd : min(duration - 3.5, erhuStart + 4.8)
    let mel: [(Int, UInt8)] = [(0,74),(2,78),(3,81),(4,78),(6,76),(7,74),(8,71),(10,69),(12,74),(13,76),(14,78),(15,81)]
    let bas: [(Int, UInt8)] = [(0,50),(2,45),(4,47),(6,45),(8,43),(10,45),(12,50),(14,45)]
    let eighth = 0.24
    let totalSteps = Int((duration - 0.55) / eighth)
    for step in 0..<totalSteps {
        let t = Double(step) * eighth
        if t >= erhuStart - 0.08 && t < erhuEnd + 0.04 { continue }
        let ps = step % 16
        for (ms, mn) in mel where ms == ps {
            add(s1, mn, 80, t, 0.21)
            if ps % 4 == 0 { add(s2, mn, 72, t, 0.32) }
        }
        for (bs, bn) in bas where bs == ps { add(s3, bn, 80, t, 0.36) }
        if step % 2 == 0 { add(perc, 70, 32, t, 0.05) }
        if step % 4 == 1 { add(perc, 76, 42, t, 0.05) }
        else if step % 4 == 3 { add(perc, 77, 38, t, 0.05) }
    }
    // Weeping Erhu solo during [erhuStart, erhuEnd]
    evs.append(Ev(t: erhuStart, k: .cc(s4, 1, 75)))
    add(s2, 59, 68, erhuStart + 0.04, 1.30)
    let eDur = erhuEnd - erhuStart
    let p1 = min(1.3, eDur * 0.32), p2 = min(1.3, eDur * 0.34), p3 = max(0.5, eDur - p1 - p2 - 0.12)
    add(s4, 78, 84, erhuStart + 0.06, p1)
    addBend(s4, start: erhuStart + 0.06, dur: 0.22, fromSemi: -1.5, toSemi: 0.0)
    addBend(s4, start: erhuStart + 0.28, dur: max(0.2, p1 - 0.22), fromSemi: 0.0, toSemi: -0.25, vibHz: 5.4, vibSemi: 0.16)
    let t2 = erhuStart + 0.08 + p1
    add(s2, 59, 66, t2, 1.10)
    add(s4, 81, 88, t2, p2)
    addBend(s4, start: t2, dur: 0.20, fromSemi: -1.4, toSemi: 0.0)
    addBend(s4, start: t2 + 0.20, dur: max(0.2, p2 - 0.20), fromSemi: 0.0, toSemi: -0.35, vibHz: 5.6, vibSemi: 0.18)
    let t3 = t2 + p2 + 0.02
    add(s4, 74, 90, t3, p3)
    addBend(s4, start: t3, dur: p3, fromSemi: 0.2, toSemi: -1.8, vibHz: 5.8, vibSemi: 0.18)
    evs.append(Ev(t: erhuEnd + 0.02, k: .bend(s4, 8192)))
    // Snap-back glissando + DING!
    for (idx, n) in [UInt8(74), 76, 78, 81, 86].enumerated() {
        add(s2, n, UInt8(82 + idx * 3), erhuEnd + 0.04 + Double(idx) * 0.045, 0.35)
    }
    add(s5, 86, 78, erhuEnd + 0.22, 0.45)
    // Crisp final chord
    let endT = duration - 0.42
    for n: UInt8 in [74, 78, 81, 86] { add(s1, n, 88, endT, 0.35) }
    add(s2, 86, 86, endT + 0.02, 0.40); add(s5, 86, 78, endT + 0.02, 0.40); add(s3, 50, 90, endT, 0.40)

} else if style == "funky_promo" {
    try s1.loadSoundBankInstrument(at: dlsURL, program: 36, bankMSB: melBank, bankLSB: lsb) // Slap Bass
    try s2.loadSoundBankInstrument(at: dlsURL, program: 28, bankMSB: melBank, bankLSB: lsb) // Muted Funk Guitar
    try s3.loadSoundBankInstrument(at: dlsURL, program: 4, bankMSB: melBank, bankLSB: lsb)  // Electric Piano
    try s4.loadSoundBankInstrument(at: dlsURL, program: 61, bankMSB: melBank, bankLSB: lsb) // Brass Section
    try s5.loadSoundBankInstrument(at: dlsURL, program: 12, bankMSB: melBank, bankLSB: lsb) // Marimba
    s1.volume = 0.92; s2.volume = 0.72; s2.pan = -0.25; s3.volume = 0.62; s3.pan = 0.22
    s4.volume = 0.58; s5.volume = 0.68; perc.volume = 0.98

    let s16 = 60.0 / 130.0 / 4.0
    let chords: [[UInt8]] = [[67,71,74,79],[64,67,71,74],[60,64,67,71],[62,66,69,72]]
    let roots: [(UInt8,UInt8,UInt8)] = [(43,55,45),(40,52,43),(48,60,47),(50,62,45)]
    let riff: [[(Int,UInt8)]] = [
        [(0,79),(3,74),(6,76),(8,79),(11,81),(14,79)],
        [(0,76),(3,74),(6,71),(8,74),(11,76),(14,74)],
        [(0,72),(3,76),(6,79),(8,76),(11,74),(14,72)],
        [(0,74),(3,78),(6,81),(8,79),(10,78),(12,74)]
    ]
    let totalSteps = Int((duration - 0.55) / s16)
    for step in 0..<totalSteps {
        let t = Double(step) * s16
        if breakStart > 0 && t >= breakStart && t < breakEnd { continue }
        let bar = (step / 16) % 4, st = step % 16
        if st == 0 || st == 6 || st == 8 || st == 10 { add(perc, 36, (st==0||st==8) ? 112 : 92, t, 0.12) }
        if st == 4 || st == 12 { add(perc, 39, 102, t, 0.10); add(perc, 38, 84, t, 0.09) }
        if st % 2 == 0 { add(perc, st == 14 ? 46 : 42, st == 14 ? 76 : 58, t, 0.07) }
        let (rL, rH, rP) = roots[bar]
        if st == 0 || st == 8 { add(s1, rL, 104, t, s16 * 2.1) }
        else if st == 3 || st == 11 { add(s1, rH, 92, t, s16 * 1.4) }
        else if st == 6 { add(s1, rL, 96, t, s16 * 1.5) }
        else if st == 14 { add(s1, rP, 94, t, s16 * 1.5) }
        let ch = chords[bar]
        if st == 2 || st == 4 || st == 7 || st == 10 || st == 12 || st == 15 {
            for n in ch.prefix(3) { add(s2, n, (st==4||st==12) ? 84 : 64, t, 0.08) }
        }
        if st == 0 || st == 6 || st == 12 { for n in ch { add(s3, n, 72, t, s16 * 1.7) } }
        for (rs, rn) in riff[bar] where rs == st { add(s5, rn, 80, t, 0.14) }
        if st == 0 || st == 14 { for n in ch.prefix(3) { add(s4, n, st==0 ? 78 : 66, t, 0.16) } }
    }
    let endT = duration - 0.45
    add(perc, 36, 122, endT, 0.20); add(perc, 39, 110, endT, 0.16); add(perc, 49, 86, endT, 0.50); add(s1, 43, 114, endT, 0.42)
    for n: UInt8 in [67,71,74,79] { add(s4, n, 96, endT, 0.34); add(s3, n, 88, endT, 0.42) }

} else {
    // pop_fresh: 126 BPM D-Major Kalimba tropical dance-pop
    try s1.loadSoundBankInstrument(at: dlsURL, program: 38, bankMSB: melBank, bankLSB: lsb)  // Synth Bass
    try s2.loadSoundBankInstrument(at: dlsURL, program: 108, bankMSB: melBank, bankLSB: lsb) // Kalimba
    try s3.loadSoundBankInstrument(at: dlsURL, program: 7, bankMSB: melBank, bankLSB: lsb)   // Clavinet
    try s4.loadSoundBankInstrument(at: dlsURL, program: 62, bankMSB: melBank, bankLSB: lsb)  // Synth Brass
    s1.volume = 0.88; s2.volume = 0.85; s2.pan = -0.15; s3.volume = 0.62; s3.pan = 0.22; s4.volume = 0.56; perc.volume = 0.96

    let s16 = 60.0 / 126.0 / 4.0
    let chords: [[UInt8]] = [[62,66,69,74],[61,64,69,73],[62,66,71,74],[62,67,71,74]]
    let bRoot: [(UInt8,UInt8)] = [(38,50),(45,57),(47,59),(43,55)]
    let hook: [[(Int,UInt8)]] = [
        [(0,74),(3,78),(6,81),(8,78),(11,74),(14,76)],
        [(0,73),(3,76),(6,81),(8,76),(11,73),(14,74)],
        [(0,71),(3,74),(6,78),(8,81),(11,78),(14,76)],
        [(0,74),(3,79),(6,78),(8,74),(10,76),(12,78)]
    ]
    let totalSteps = Int((duration - 0.50) / s16)
    for step in 0..<totalSteps {
        let t = Double(step) * s16
        if breakStart > 0 && t >= breakStart && t < breakEnd { continue }
        let bar = (step / 16) % 4, st = step % 16
        if st == 0 || st == 4 || st == 8 || st == 12 { add(perc, 36, (st==0||st==8) ? 114 : 102, t, 0.12) }
        if st == 4 || st == 12 { add(perc, 39, 102, t, 0.09); add(perc, 38, 78, t, 0.08) }
        if st % 2 == 1 { add(perc, st == 15 ? 46 : 42, st == 15 ? 74 : 58, t, 0.07) }
        if st % 4 == 2 { add(perc, 70, 38, t, 0.05) }
        let (bL, bH) = bRoot[bar]
        if st == 0 || st == 6 || st == 10 { add(s1, bL, 102, t, s16 * 1.8) }
        if st == 2 || st == 8 || st == 14 { add(s1, bH, 92, t, s16 * 1.3) }
        for (rs, rn) in hook[bar] where rs == st { add(s2, rn, 88, t, 0.22) }
        let ch = chords[bar]
        if st == 2 || st == 6 || st == 10 || st == 14 { for n in ch.prefix(3) { add(s3, n, 68, t, 0.10) } }
        if st == 0 { for n in ch.prefix(3) { add(s4, n, 74, t, 0.18) } }
    }
    let endT = duration - 0.42
    add(perc, 36, 122, endT, 0.18); add(perc, 39, 108, endT, 0.16); add(perc, 49, 84, endT, 0.50); add(s1, 38, 114, endT, 0.42)
    for n: UInt8 in [62,66,69,74] { add(s4, n, 96, endT, 0.35); add(s2, n + 12, 92, endT, 0.42) }
}

evs.sort { $0.t < $1.t }
let outFile = try AVAudioFile(forWriting: URL(fileURLWithPath: outPath), settings: format.settings)
let totalFrames = AVAudioFramePosition(duration * sampleRate)
let chunkSize: AVAudioFrameCount = 512
let buf = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: chunkSize)!
var cur: AVAudioFramePosition = 0
var idx = 0
while cur < totalFrames {
    let endT = Double(cur + AVAudioFramePosition(chunkSize)) / sampleRate
    while idx < evs.count && evs[idx].t <= endT {
        switch evs[idx].k {
        case .on(let s, let n, let v): s.startNote(n, withVelocity: v, onChannel: 0)
        case .off(let s, let n):       s.stopNote(n, onChannel: 0)
        case .bend(let s, let val):    s.sendPitchBend(val, onChannel: 0)
        case .cc(let s, let c, let v): s.sendController(c, withValue: v, onChannel: 0)
        }
        idx += 1
    }
    let frames = min(chunkSize, AVAudioFrameCount(totalFrames - cur))
    if try engine.renderOffline(frames, to: buf) == .success {
        try outFile.write(from: buf)
        cur += AVAudioFramePosition(buf.frameLength)
    } else { break }
}
engine.stop()
print("Rendered [\(style)] (\(duration)s) -> \(outPath)")
