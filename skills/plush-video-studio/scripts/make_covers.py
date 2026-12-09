#!/usr/bin/env python3
"""Generate high-CTR multi-platform covers (3:4, 9:16, 4:3, 16:9).

Features:
- Yuanti SC Bold headlines + PingFang SC Semibold pill badges
- Crisp vector golden map-pin icon (zero broken emoji boxes!)
- Optional cream-bordered plush mascot sticker with soft drop shadow
- For horizontal 4:3 / 16:9 covers: smooth cosine-feathered left hero + warm blurred right editorial pane
"""
import argparse, math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance


def find_font(filename: str, style_kw: str):
    for root in (Path("/System/Library/AssetsV2"), Path("/System/Library/Fonts"), Path("/Library/Fonts")):
        if not root.exists():
            continue
        for p in root.rglob(filename):
            for idx in range(18):
                try:
                    gn = ImageFont.truetype(str(p), 40, index=idx).getname()
                    if "SC" in gn[0] and style_kw in gn[1]:
                        return str(p), idx
                except Exception:
                    break
    return "/System/Library/Fonts/STHeiti Medium.ttc", 0


def polish(im: Image.Image) -> Image.Image:
    im = ImageEnhance.Color(im).enhance(1.10)
    im = ImageEnhance.Contrast(im).enhance(1.06)
    return ImageEnhance.Sharpness(im).enhance(1.12)


def add_grad(im: Image.Image, where="bottom", ratio=0.40, max_alpha=210) -> Image.Image:
    w, h = im.size
    grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = grad.load()
    if where == "bottom":
        y0 = int(h * (1.0 - ratio))
        for y in range(y0, h):
            a = int(max_alpha * (((y - y0) / max(1, h - y0)) ** 1.4))
            for x in range(w):
                px[x, y] = (24, 9, 2, a)
    else:
        y1 = int(h * ratio)
        for y in range(0, y1):
            a = int(max_alpha * ((1.0 - y / max(1, y1)) ** 1.5))
            for x in range(w):
                px[x, y] = (24, 9, 2, a)
    return Image.alpha_composite(im.convert("RGBA"), grad)


def make_sticker(rgba_path: str, target_h: int, border_px=10, rotate_deg=6) -> Image.Image:
    im = Image.open(rgba_path).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    tw = int(round(im.width * (target_h / im.height)))
    im = im.resize((tw, target_h), Image.Resampling.LANCZOS)
    pad = border_px + 28
    cw, ch = tw + pad * 2, target_h + pad * 2
    alpha = im.split()[3]
    exp = alpha.copy()
    for _ in range(max(1, border_px // 2)):
        exp = exp.filter(ImageFilter.MaxFilter(5))
    exp = exp.filter(ImageFilter.GaussianBlur(radius=1.0))

    outline = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    outline.paste(Image.new("RGBA", (tw, target_h), (255, 250, 238, 255)), (pad, pad), exp)
    shadow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", (tw, target_h), (18, 6, 0, 175)), (pad, pad + 8), exp)
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=12))
    fg = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    fg.paste(im, (pad, pad), im)
    return Image.alpha_composite(Image.alpha_composite(shadow, outline), fg).rotate(
        rotate_deg, resample=Image.Resampling.BICUBIC, expand=True
    )


def draw_text(base: Image.Image, text: str, x_pos: int, cy: int, fp: str, fidx: int,
              size: int, fill, stroke_w=13, align="center") -> Image.Image:
    w, h = base.size
    font = ImageFont.truetype(fp, size, index=fidx)
    tmp = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bb = ImageDraw.Draw(tmp).textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x = int(x_pos - tw / 2 - bb[0]) if align == "center" else int(x_pos - bb[0])
    y = int(cy - th / 2 - bb[1])

    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((x, y + 8), text, font=font, fill=(18, 6, 0, 215),
                            stroke_width=stroke_w + 5, stroke_fill=(18, 6, 0, 215))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=12))

    fg = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(fg).text((x, y), text, font=font, fill=fill,
                            stroke_width=stroke_w, stroke_fill=(44, 16, 4, 255))
    return Image.alpha_composite(Image.alpha_composite(base, sh), fg)


def draw_pill(base: Image.Image, text: str, x_pos: int, cy: int, fp: str, fidx: int,
              size=36, bg=(216, 48, 28, 245), border=(255, 232, 165, 255),
              tfill=(255, 252, 240, 255), align="center", pin=False) -> Image.Image:
    w, h = base.size
    font = ImageFont.truetype(fp, size, index=fidx)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bb = d.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pin_w = int(size * 0.95) if pin else 0
    px, py = 28, 13
    rw, rh = tw + pin_w + px * 2, th + py * 2
    x0 = int(x_pos - rw / 2) if align == "center" else int(x_pos)
    y0 = int(cy - rh / 2)
    x1, y1 = x0 + rw, y0 + rh

    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0, y0 + 6, x1, y1 + 6], radius=rh // 2, fill=(18, 5, 0, 155))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=9))
    d.rounded_rectangle([x0, y0, x1, y1], radius=rh // 2, fill=bg, outline=border, width=4)

    if pin:
        pcx = x0 + px + int(pin_w * 0.36)
        pcy = cy - 3
        r = int(size * 0.28)
        d.polygon([(pcx - r + 1, pcy + 3), (pcx + r - 1, pcy + 3), (pcx, pcy + r + 9)], fill=(255, 226, 104, 255))
        d.ellipse([pcx - r, pcy - r, pcx + r, pcy + r], fill=(255, 226, 104, 255))
        ir = max(3, int(r * 0.42))
        d.ellipse([pcx - ir, pcy - ir, pcx + ir, pcy + ir], fill=bg)

    d.text((int(x0 + px + pin_w - bb[0]), int(cy - th / 2 - bb[1])), text, font=font, fill=tfill)
    return Image.alpha_composite(Image.alpha_composite(base, sh), layer)


def main():
    ap = argparse.ArgumentParser(description="Create high-CTR cover in 3:4, 9:16, 4:3, or 16:9.")
    ap.add_argument("--image", required=True, help="Background hero image path")
    ap.add_argument("--ratio", choices=["3:4", "9:16", "4:3", "16:9"], default="3:4")
    ap.add_argument("--title1", required=True, help="Main headline line 1 (cream white or gold)")
    ap.add_argument("--title2", required=True, help="Main headline line 2 (bright warm gold)")
    ap.add_argument("--badge", default="", help="Optional top badge text")
    ap.add_argument("--pin", action="store_true", help="Draw crisp vector map-pin icon inside top badge")
    ap.add_argument("--sub", default="", help="Optional bottom subtitle pill text")
    ap.add_argument("--sticker", default="", help="Optional transparent mascot PNG for bottom-right corner")
    ap.add_argument("--crop-y-ratio", type=float, default=0.5, help="Vertical focus 0.0(top)..1.0(bottom) when cropping")
    ap.add_argument("--out", required=True, help="Output JPG path")
    args = ap.parse_args()

    yt_fp, yt_idx = find_font("Yuanti.ttc", "Bold")
    pf_fp, pf_idx = find_font("PingFang.ttc", "Semibold")
    src = polish(Image.open(args.image).convert("RGB"))

    dims = {"3:4": (1080, 1440), "9:16": (1080, 1920), "4:3": (1600, 1200), "16:9": (1920, 1080)}
    W, H = dims[args.ratio]

    if args.ratio in ("3:4", "9:16"):
        # Fit cover cleanly to vertical WxH
        scale = max(W / src.width, H / src.height)
        rs = src.resize((int(round(src.width * scale)), int(round(src.height * scale))), Image.Resampling.LANCZOS)
        x0 = (rs.width - W) // 2
        y0 = int(round((rs.height - H) * max(0.0, min(1.0, args.crop_y_ratio))))
        canvas = rs.crop((x0, y0, x0 + W, y0 + H))
        canvas = add_grad(canvas, "top", 0.20, 150)
        canvas = add_grad(canvas, "bottom", 0.38, 215)

        align = "left" if args.sticker else "center"
        tx = 54 if align == "left" else W // 2
        top_y = 92 if args.ratio == "3:4" else 305
        y1 = 1100 if args.ratio == "3:4" else 1350
        y2 = 1232 if args.ratio == "3:4" else 1488
        ys = 1345 if args.ratio == "3:4" else 1602

        if args.sticker:
            stk = make_sticker(args.sticker, target_h=500 if args.ratio == "3:4" else 520)
            sl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sy = (H if args.ratio == "3:4" else 1690) - stk.height + 65
            sl.paste(stk, (W - stk.width + 42, sy), stk)
            canvas = Image.alpha_composite(canvas, sl)

        if args.badge:
            canvas = draw_pill(canvas, args.badge, tx, top_y, pf_fp, pf_idx, size=38, align=align, pin=args.pin)
        s1 = 122 if len(args.title1) <= 6 else 92
        s2 = 100 if len(args.title2) <= 8 else 82
        canvas = draw_text(canvas, args.title1, tx, y1, yt_fp, yt_idx, s1, (255, 252, 244, 255), 14, align)
        canvas = draw_text(canvas, args.title2, tx, y2, yt_fp, yt_idx, s2, (255, 224, 82, 255), 13, align)
        if args.sub:
            canvas = draw_pill(canvas, args.sub, tx, ys, pf_fp, pf_idx, size=33,
                               bg=(46, 20, 8, 225), border=(255, 214, 96, 255),
                               tfill=(255, 232, 140, 255), align=align)
    else:
        # Horizontal 4:3 / 16:9 feathered editorial split!
        bg = src.transpose(Image.FLIP_LEFT_RIGHT).resize((W, H), Image.Resampling.LANCZOS)
        bg = ImageEnhance.Brightness(ImageEnhance.Color(bg.filter(ImageFilter.GaussianBlur(58))).enhance(1.16)).enhance(0.40).convert("RGBA")
        # Crop vertical-ish slice from hero so subject fills full height cleanly
        crop_h = min(src.height, int(src.width * 1.15))
        cy0 = int(round((src.height - crop_h) * max(0.0, min(1.0, args.crop_y_ratio))))
        hero = src.crop((0, cy0, src.width, cy0 + crop_h))
        hw = int(round(hero.width * (H / hero.height)))
        hero = hero.resize((hw, H), Image.Resampling.LANCZOS).convert("RGBA")
        fpx = int(hw * 0.22)
        mask = Image.new("L", (hw, H), 255)
        mpx = mask.load()
        for x in range(hw - fpx, hw):
            val = int(255 * 0.5 * (1.0 + math.cos(math.pi * (x - (hw - fpx)) / max(1, fpx))))
            for y in range(H):
                mpx[x, y] = val
        hero.putalpha(mask)
        hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        hl.paste(hero, (0, 0))
        canvas = Image.alpha_composite(bg, hl)

        if args.sticker:
            stk = make_sticker(args.sticker, target_h=430)
            sl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sl.paste(stk, (W - stk.width + 35, H - stk.height + 55), stk)
            canvas = Image.alpha_composite(canvas, sl)

        align = "left" if args.ratio == "16:9" else "center"
        tx = int(hw * 0.90) if align == "left" else int(hw * 0.85 + (W - hw * 0.85) * 0.50)
        if args.badge:
            canvas = draw_pill(canvas, args.badge, tx, int(H * 0.19), pf_fp, pf_idx, size=36, align=align, pin=args.pin)
        s1 = 152 if args.ratio == "16:9" else 132
        s2 = 112 if args.ratio == "16:9" else 98
        canvas = draw_text(canvas, args.title1, tx, int(H * 0.39), yt_fp, yt_idx, s1, (255, 252, 244, 255), 15, align)
        canvas = draw_text(canvas, args.title2, tx, int(H * 0.59), yt_fp, yt_idx, s2, (255, 224, 82, 255), 14, align)
        if args.sub:
            canvas = draw_pill(canvas, args.sub, tx, int(H * 0.78), pf_fp, pf_idx, size=32,
                               bg=(46, 20, 8, 225), border=(255, 214, 96, 255),
                               tfill=(255, 232, 140, 255), align=align)

    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_p, quality=95)
    print(f"Saved cover ({args.ratio}, {W}x{H}): {out_p}")


if __name__ == "__main__":
    main()
