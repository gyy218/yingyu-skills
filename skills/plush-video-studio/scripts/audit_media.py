#!/usr/bin/env python3
"""Audit a single video or a folder of videos/images.

Outputs:
- Exact resolution, duration, and file size inventory
- Timestamped thumbnail contact sheet(s) for visual inspection
- For a single video: extracts orig.wav and prints 0.15s RMS dBFS profile to locate speech pauses & AI noise glitches
"""
import argparse, json, math, struct, subprocess, tempfile, wave
from pathlib import Path
from PIL import Image, ImageDraw

VID_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}
IMG_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".webp"}


def ffprobe_video(p: Path):
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height:format=duration",
        "-of", "json", str(p)
    ], text=True))
    st = info.get("streams", [{}])[0]
    dur = float(info.get("format", {}).get("duration", 0.0))
    return st.get("width"), st.get("height"), dur


def audit_single_video(src: Path, out_dir: Path, step_sec: float = 0.15):
    out_dir.mkdir(parents=True, exist_ok=True)
    w, h, dur = ffprobe_video(src)
    print(f"VIDEO: {src.name} | {src.stat().st_size/1024/1024:.1f}MB | {w}x{h} | {dur:.2f}s")

    wav = out_dir / "orig.wav"
    subprocess.run(["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-ar", "24000", str(wav)],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if wav.exists() and wav.stat().st_size > 44:
        with wave.open(str(wav), "rb") as wf:
            sr, n = wf.getframerate(), wf.getnframes()
            samples = struct.unpack(f"<{n}h", wf.readframes(n))
        step = max(1, int(sr * step_sec))
        print(f"\n=== {step_sec:.2f}s AUDIO RMS (dBFS) ===")
        for i in range(0, len(samples), step):
            chunk = samples[i:i + step]
            if len(chunk) < 10:
                break
            rms = math.sqrt(sum(x * x for x in chunk) / len(chunk)) / 32768.0
            db = 20 * math.log10(max(rms, 1e-6))
            bar = "#" * max(0, int((db + 48) / 1.5))
            print(f"{i/sr:5.2f}s | {db:6.1f} dB | {bar}")

    thumbs = []
    n_frames = max(1, min(36, int(math.ceil(dur))))
    with tempfile.TemporaryDirectory() as td:
        for i in range(n_frames):
            t = min((i + 0.3) * dur / n_frames, max(0.0, dur - 0.05))
            tp = Path(td) / f"f_{i:02d}.jpg"
            subprocess.run(["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", str(src),
                            "-frames:v", "1", "-vf", "scale=240:-2", "-q:v", "3", str(tp)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if tp.exists():
                im = Image.open(tp).convert("RGB")
                d = ImageDraw.Draw(im)
                d.rectangle([4, 4, 62, 24], fill=(0, 0, 0))
                d.text((8, 7), f"{t:.1f}s", fill=(255, 230, 80))
                thumbs.append(im)
    if thumbs:
        cols = 6
        rows = (len(thumbs) + cols - 1) // cols
        tw, th = thumbs[0].size
        canvas = Image.new("RGB", (cols * (tw + 4) + 4, rows * (th + 4) + 4), (15, 15, 15))
        for idx, im in enumerate(thumbs):
            r, c = divmod(idx, cols)
            canvas.paste(im.resize((tw, th)), (4 + c * (tw + 4), 4 + r * (th + 4)))
        sp = out_dir / "contact_sheet.jpg"
        canvas.save(sp, quality=88)
        print(f"\nSaved: {sp}")


def audit_directory(src_dir: Path, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    vids, imgs = [], []
    for p in sorted(src_dir.rglob("*")):
        if not p.is_file() or any(part.startswith(".") for part in p.relative_to(src_dir).parts):
            continue
        ext = p.suffix.lower()
        sz = p.stat().st_size / (1024 * 1024)
        if ext in VID_EXTS:
            try:
                w, h, dur = ffprobe_video(p)
                vids.append((p, sz, w, h, dur))
            except Exception:
                pass
        elif ext in IMG_EXTS:
            imgs.append((p, sz))

    print(f"=== VIDEOS ({len(vids)}) ===")
    for p, sz, w, h, dur in vids:
        print(f"  {p.relative_to(src_dir)} | {sz:.1f}MB | {w}x{h} | {dur:.1f}s")
    print(f"\n=== IMAGES ({len(imgs)}) ===")
    for p, sz in imgs:
        print(f"  {p.relative_to(src_dir)} | {sz:.1f}MB")

    if vids:
        rows = []
        with tempfile.TemporaryDirectory() as td:
            for idx, (p, sz, w, h, dur) in enumerate(vids):
                thumbs = []
                for k in range(4):
                    t = (k + 0.25) * max(dur, 0.5) / 4.0
                    tp = Path(td) / f"v{idx}_{k}.jpg"
                    subprocess.run(["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", str(p),
                                    "-frames:v", "1", "-vf", "scale=200:-2", "-q:v", "4", str(tp)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    if tp.exists():
                        im = Image.open(tp).convert("RGB")
                        im.thumbnail((200, 240))
                        cell = Image.new("RGB", (200, 240), (30, 30, 30))
                        cell.paste(im, ((200 - im.width) // 2, (240 - im.height) // 2))
                        d = ImageDraw.Draw(cell)
                        d.rectangle([2, 2, 54, 20], fill=(0, 0, 0))
                        d.text((5, 4), f"{t:.1f}s", fill=(255, 230, 80))
                        thumbs.append(cell)
                if thumbs:
                    row = Image.new("RGB", (4 * 204 + 4, 266), (20, 20, 20))
                    ImageDraw.Draw(row).text((6, 5), f"V{idx+1}: {p.name} ({dur:.1f}s, {w}x{h})", fill=(255, 255, 255))
                    for k, c in enumerate(thumbs):
                        row.paste(c, (4 + k * 204, 24))
                    rows.append(row)
        for page in range(0, len(rows), 8):
            chunk = rows[page:page + 8]
            canvas = Image.new("RGB", (chunk[0].width, sum(r.height + 4 for r in chunk) + 4), (10, 10, 10))
            y = 4
            for r in chunk:
                canvas.paste(r, (0, y))
                y += r.height + 4
            sp = out_dir / f"videos_p{page // 8 + 1}.jpg"
            canvas.save(sp, quality=85)
            print("Saved:", sp)

    if imgs:
        cells = []
        with tempfile.TemporaryDirectory() as td:
            for idx, (p, sz) in enumerate(imgs):
                use_p = p
                if p.suffix.lower() == ".heic":
                    jp = Path(td) / f"img_{idx}.jpg"
                    subprocess.run(["sips", "-s", "format", "jpeg", str(p), "--out", str(jp)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    use_p = jp
                try:
                    im = Image.open(use_p).convert("RGB")
                    im.thumbnail((220, 240))
                    cell = Image.new("RGB", (220, 266), (25, 25, 25))
                    cell.paste(im, ((220 - im.width) // 2, (240 - im.height) // 2))
                    ImageDraw.Draw(cell).text((4, 246), f"I{idx+1}: {p.name[:24]}", fill=(240, 240, 240))
                    cells.append(cell)
                except Exception:
                    pass
        for page in range(0, len(cells), 20):
            chunk = cells[page:page + 20]
            cols = 5
            r_cnt = (len(chunk) + cols - 1) // cols
            canvas = Image.new("RGB", (cols * 224 + 4, r_cnt * 270 + 4), (12, 12, 12))
            for k, c in enumerate(chunk):
                r, col = divmod(k, cols)
                canvas.paste(c, (4 + col * 224, 4 + r * 270))
            sp = out_dir / f"images_p{page // 20 + 1}.jpg"
            canvas.save(sp, quality=85)
            print("Saved:", sp)


def main():
    ap = argparse.ArgumentParser(description="Audit video or media directory with contact sheets & audio profile.")
    ap.add_argument("target", help="Path to a single video file or a media directory")
    ap.add_argument("--out", required=True, help="Output directory for contact sheets and wav")
    ap.add_argument("--step", type=float, default=0.15, help="Audio RMS step in seconds (single video mode)")
    args = ap.parse_args()
    t = Path(args.target)
    out = Path(args.out)
    if t.is_file():
        audit_single_video(t, out, step_sec=args.step)
    elif t.is_dir():
        audit_directory(t, out)
    else:
        raise SystemExit(f"Target not found: {t}")


if __name__ == "__main__":
    main()
