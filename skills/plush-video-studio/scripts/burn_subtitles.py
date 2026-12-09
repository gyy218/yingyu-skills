#!/usr/bin/env python3
"""Burn razor-sharp 1080x1920 borderless channel-style HD subtitles onto vertical videos.

Subtitle JSON format:
[
  {"start": 0.16, "end": 1.48, "text": "本地吃货别划走！", "gold": true, "size": 70, "y": 1465},
  {"start": 1.60, "end": 3.20, "text": "每天现切现穿", "gold": false}
]
"""
import argparse, json, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920


def find_pingfang_semibold():
    roots = [Path("/System/Library/AssetsV2"), Path("/System/Library/Fonts"), Path("/Library/Fonts")]
    for r in roots:
        if not r.exists():
            continue
        for p in r.rglob("PingFang.ttc"):
            for idx in range(18):
                try:
                    name = ImageFont.truetype(str(p), 40, index=idx).getname()
                    if "SC" in name[0] and "Semibold" in name[1]:
                        return str(p), idx
                except Exception:
                    break
    return "/System/Library/Fonts/STHeiti Medium.ttc", 0


def fmt_srt(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    ms = int(round((t - int(t)) * 1000))
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    ap = argparse.ArgumentParser(description="Burn 1080p borderless HD subtitles onto a vertical video.")
    ap.add_argument("--video", required=True, help="Input video path")
    ap.add_argument("--subs", required=True, help="JSON file describing subtitle timeline")
    ap.add_argument("--out", required=True, help="Output MP4 path")
    ap.add_argument("--audio", help="Optional replacement audio WAV/MP3 path")
    ap.add_argument("--srt", help="Optional output SRT path")
    ap.add_argument("--verify", help="Optional 6-frame verification grid JPG path")
    ap.add_argument("--default-y", type=int, default=1465, help="Default subtitle vertical center (px on 1920h)")
    args = ap.parse_args()

    subs = json.loads(Path(args.subs).read_text(encoding="utf-8"))
    font_path, font_idx = find_pingfang_semibold()
    out_video = Path(args.out)
    out_video.parent.mkdir(parents=True, exist_ok=True)

    if args.srt:
        srt_txt = "\n".join(
            f"{i}\n{fmt_srt(it['start'])} --> {fmt_srt(it['end'])}\n{it['text']}\n"
            for i, it in enumerate(subs, 1)
        )
        Path(args.srt).write_text(srt_txt, encoding="utf-8")

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        pngs = []
        for i, it in enumerate(subs):
            txt = it["text"]
            is_gold = bool(it.get("gold", False))
            fsize = int(it.get("size", 68 if len(txt) <= 9 else (62 if len(txt) <= 12 else 56)))
            yc = int(it.get("y", args.default_y))

            font = ImageFont.truetype(font_path, fsize, index=font_idx)
            fill = (255, 226, 92, 255) if is_gold else (255, 252, 244, 255)
            stroke = (44, 18, 5, 255)

            tmp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            bbox = ImageDraw.Draw(tmp).textbbox((0, 0), txt, font=font, stroke_width=10)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            x = (W - tw) // 2 - bbox[0]
            y = yc - th // 2 - bbox[1]

            sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(sh).text((x, y + 6), txt, font=font, fill=(20, 7, 0, 195),
                                    stroke_width=14, stroke_fill=(20, 7, 0, 195))
            sh = sh.filter(ImageFilter.GaussianBlur(radius=11))

            fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(fg).text((x, y), txt, font=font, fill=fill,
                                    stroke_width=9, stroke_fill=stroke)

            p = td_p / f"sub_{i:02d}.png"
            Image.alpha_composite(sh, fg).save(p)
            pngs.append((float(it["start"]), float(it["end"]), p))

        cmd = ["ffmpeg", "-y", "-i", args.video]
        audio_map = "0:a?"
        offset = 1
        if args.audio:
            cmd += ["-i", args.audio]
            audio_map = "1:a"
            offset = 2
        for _, _, p in pngs:
            cmd += ["-loop", "1", "-i", str(p)]

        fc = [
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
            "crop=1080:1920,unsharp=3:3:0.35:3:3:0.0,setsar=1[v0]"
        ]
        prev = "v0"
        for idx, (st, et, _) in enumerate(pngs):
            nxt = f"v{idx + 1}"
            fc.append(f"[{prev}][{idx + offset}:v]overlay=0:0:shortest=1:enable='between(t,{st:.2f},{et:.2f})'[{nxt}]")
            prev = nxt

        cmd += [
            "-filter_complex", ";".join(fc),
            "-map", f"[{prev}]", "-map", audio_map,
            "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest",
            str(out_video)
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"Rendered: {out_video} ({out_video.stat().st_size / 1024 / 1024:.1f} MB)")

        if args.verify:
            dur = float(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(out_video)
            ], text=True).strip())
            thumbs = []
            for k in range(6):
                t = (k + 0.5) * dur / 6.0
                fp = td_p / f"chk_{k}.jpg"
                subprocess.run(["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", str(out_video),
                                "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "2", str(fp)],
                               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                thumbs.append(Image.open(fp).convert("RGB"))
            tw, th = thumbs[0].size
            grid = Image.new("RGB", (tw * 3 + 16, th * 2 + 12), (20, 20, 20))
            for idx, im in enumerate(thumbs):
                r, c = divmod(idx, 3)
                grid.paste(im, (4 + c * (tw + 4), 4 + r * (th + 4)))
            grid.save(args.verify, quality=90)
            print(f"Saved verification grid: {args.verify}")


if __name__ == "__main__":
    main()
