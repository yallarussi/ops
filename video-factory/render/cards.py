# -*- coding: utf-8 -*-
"""Card rendering for the video factory.

Everything is drawn at 2x (2160x3840) and downscaled to 1080x1920 by ffmpeg, so
type stays crisp through the slow push-in.

Arabic goes through PIL's libraqm path (direction='rtl'), which joins letters
properly. Never draw Arabic as a raw LTR string.
"""
import os, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 2160, 3840
INNER = 1700            # safe text width at 2x
INK_TOP = (14, 18, 26)
INK_BOT = (7, 9, 14)
PAPER = (243, 245, 249)
MUTED = (150, 160, 178)
GOLD = (217, 164, 65)
ACCENT = (228, 87, 46)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(HERE, "assets", "fonts")
CAIRO = os.path.join(FONTS, "Cairo-var.ttf")
SERIF = os.path.join(FONTS, "NotoSerif-Bold.ttf")
ARB = os.path.join(FONTS, "NotoSansArabic-Bold.ttf")


def cairo(size, weight=700):
    f = ImageFont.truetype(CAIRO, size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def serif(size):
    return ImageFont.truetype(SERIF, size)


def arab(size):
    return ImageFont.truetype(ARB, size)


def background():
    img = Image.new("RGB", (W, H), INK_BOT)
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(INK_TOP, INK_BOT)))
    glow = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(glow)
    cx, cy, r = W // 2, int(H * 0.42), int(W * 0.62)
    for i in range(28, 0, -1):
        k = i / 28
        rr = int(r * k)
        gd.ellipse([cx - rr, cy - int(rr * 1.15), cx + rr, cy + int(rr * 1.15)], fill=int(9 * (1 - k) + 2))
    warm = Image.new("RGB", (W, H), (28, 22, 14))
    img = Image.composite(warm, img, glow.filter(ImageFilter.GaussianBlur(160)))
    v = Image.new("L", (W, H), 0)
    vd = ImageDraw.Draw(v)
    vd.ellipse([-W * 0.35, -H * 0.25, W * 1.35, H * 1.25], fill=255)
    v = v.filter(ImageFilter.GaussianBlur(300))
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    img = Image.composite(img, dark, v)
    rnd = random.Random(7)
    px = img.load()
    for _ in range(26000):
        x, y = rnd.randrange(W), rnd.randrange(H)
        r, g, b = px[x, y]
        n = rnd.randint(-5, 5)
        px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    return img


def _bbox(d, text, font, direction):
    return d.textbbox((0, 0), text, font=font, direction=direction,
                      language="ar" if direction == "rtl" else None)


def _width(d, text, font, direction):
    b = _bbox(d, text, font, direction)
    return b[2] - b[0]


def wrap(d, text, font, maxw, direction):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if _width(d, trial, font, direction) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit(d, text, fontfn, maxw=INNER, start=200, floor=96, direction="rtl", max_lines=4):
    size = start
    while size >= floor:
        f = fontfn(size)
        lines = wrap(d, text, f, maxw, direction)
        widest = max(_width(d, ln, f, direction) for ln in lines)
        lh = int(f.size * (1.42 if direction == "rtl" else 1.24))
        if widest <= maxw and len(lines) <= max_lines:
            return lines, f, lh
        size -= 4
    raise SystemExit(f"REFUSED: cannot fit {text!r} inside {maxw}px (last size {floor})")


def draw_block(img, lines, font, line_h, top, fill, direction="rtl"):
    d = ImageDraw.Draw(img)
    y = top
    for ln in lines:
        w = _width(d, ln, font, direction)
        d.text(((W - w) // 2, y), ln, font=font, fill=fill, direction=direction,
               language="ar" if direction == "rtl" else None)
        y += line_h
    return y


def rule(img, y, width=260, color=GOLD, thickness=7):
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([(W - width) // 2, y, (W + width) // 2, y + thickness],
                        radius=thickness // 2, fill=color)
    return y + thickness


def kicker(img, text, y, color=GOLD, size=76):
    d = ImageDraw.Draw(img)
    f = cairo(size, 600)
    w = _width(d, text, f, "rtl")
    d.text(((W - w) // 2, y), text, font=f, fill=color, direction="rtl", language="ar")
    return y + int(size * 1.6)


def scene_hook(hook, kicker_text=None):
    img = background()
    d = ImageDraw.Draw(img)
    lines, f, lh = fit(d, hook, lambda s: cairo(s, 800), start=210, floor=112, max_lines=4)
    block_h = lh * len(lines)
    top = int(H * 0.45) - block_h // 2
    if kicker_text:
        kicker(img, kicker_text, top - 270, MUTED, 76)
    rule(img, top - 70, width=220, thickness=10)
    draw_block(img, lines, f, lh, top + 60, PAPER)
    return img


def _block_layer(parts, pad=0):
    """parts: list of (lines, font, line_h, fill, direction, gap_before).
    A part may also be ("rule", width, color, thickness, gap_before).
    Returns an RGBA layer sized to the content and its height."""
    total = 0
    for p in parts:
        if p[0] == "rule":
            total += p[4] + p[3]
        else:
            total += p[5] + p[2] * len(p[0])
    layer = Image.new("RGBA", (W, max(1, total + 2 * pad)), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    y = pad
    for p in parts:
        if p[0] == "rule":
            _, width, color, thick, gap = p
            y += gap
            d.rounded_rectangle([(W - width) // 2, y, (W + width) // 2, y + thick],
                                radius=thick // 2, fill=color)
            y += thick
            continue
        lines, font, lh, fill, direction, gap = p
        y += gap
        for ln in lines:
            w = _width(d, ln, font, direction)
            d.text(((W - w) // 2, y), ln, font=font, fill=fill, direction=direction,
                   language="ar" if direction == "rtl" else None)
            y += lh
    return layer, layer.height


def scene_phrase(ru, tr, ar, section, emphasize=False):
    img = background().convert("RGBA")
    d = ImageDraw.Draw(img)
    parts = []
    if section:
        parts.append(([section], cairo(78, 600), int(78 * 1.6), GOLD if emphasize else MUTED, "rtl", 0))
    ru_lines, rf, rlh = fit(d, ru, lambda s: serif(s), start=200, floor=104, direction="ltr", max_lines=3)
    parts.append((ru_lines, rf, rlh, PAPER, "ltr", 70))
    parts.append(("rule", 210, ACCENT, 9, 74))
    tr_lines, tf, tlh = fit(d, tr, lambda s: arab(s), start=120, floor=74, max_lines=3)
    parts.append((tr_lines, tf, tlh, GOLD, "rtl", 62))
    if ar:
        ar_lines, af, alh = fit(d, "«" + ar + "»", lambda s: cairo(s, 600), start=106, floor=64, max_lines=3)
        parts.append((ar_lines, af, alh, PAPER if emphasize else MUTED, "rtl", 78))
    layer, h = _block_layer(parts)
    top = int(H * 0.47) - h // 2
    img.alpha_composite(layer, (0, max(0, top)))
    return img.convert("RGB")


def scene_cta(line1, line2="", line3=""):
    img = background()
    d = ImageDraw.Draw(img)
    parts = []
    l1, f1, lh1 = fit(d, line1, lambda s: cairo(s, 800), start=220, floor=120, max_lines=2)
    parts.append((l1, f1, lh1, PAPER, "rtl", 0))
    parts.append(("rule", 240, GOLD, 10, 135))
    if line2:
        l2, f2, lh2 = fit(d, line2, lambda s: serif(s), start=150, floor=88, direction="ltr", max_lines=1)
        parts.append((l2, f2, lh2, GOLD, "ltr", 70))
    if line3:
        l3, f3, lh3 = fit(d, line3, lambda s: cairo(s, 600), start=96, floor=62, max_lines=2)
        parts.append((l3, f3, lh3, MUTED, "rtl", 56))
    layer, h = _block_layer(parts)
    top = int(H * 0.44) - h // 2
    img = img.convert("RGBA")
    img.alpha_composite(layer, (0, max(0, top)))
    return img.convert("RGB")
