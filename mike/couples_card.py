# Mike X Assistant — built by Lula Coder
"""Image cards for /couples and /ship, drawn with Pillow.

Couples card mirrors the reference look: light-blue romantic background,
two large circular profile photos with pink borders and heart clusters,
a glowing heart outline top-centre, an ECG line joining the circles and
the script line "You ❤ me / Forever & Always" at the bottom.

Ship card mirrors its reference: pink/purple gradient with faint hearts,
two circular photos, a big red heart in the centre holding the match
percentage, bold names, a progress bar and a verdict line.
"""
import hashlib
import io
import logging
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

log = logging.getLogger("mike.couples_card")

W, H = 1280, 720

_FONT_CANDIDATES = {
    "bold": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ],
    "regular": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ],
    "script": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
    ],
    "script_bold": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf",
    ],
}


def _font(kind: str, size: int):
    for path in _FONT_CANDIDATES[kind]:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _gradient(size, top, bottom):
    w, h = size
    base = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(h - 1, 1)
        base.putpixel((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * t)
                                    for i in range(3)))
    return base.resize((w, h))


def _heart_points(cx, cy, size):
    """Parametric heart outline as a polygon point list."""
    pts = []
    for i in range(60):
        t = 2 * math.pi * i / 60
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * size / 16, cy - y * size / 16))
    return pts


def _draw_heart(draw, cx, cy, size, fill=None, outline=None, width=3):
    pts = _heart_points(cx, cy, size)
    draw.polygon(pts, fill=fill, outline=outline)
    if outline and width > 1 and not fill:
        for off in range(1, width):
            draw.polygon([(x, y) for x, y in _heart_points(cx, cy, size)],
                         outline=outline)


def _glow_heart(base, cx, cy, size, color=(255, 105, 180)):
    glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for s, alpha in ((size * 1.25, 60), (size * 1.12, 90)):
        gd.polygon(_heart_points(cx, cy, s), fill=color + (alpha,))
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    base.alpha_composite(glow)
    d = ImageDraw.Draw(base)
    d.line(_heart_points(cx, cy, size) + [_heart_points(cx, cy, size)[0]],
           fill=(255, 80, 160, 255), width=7, joint="curve")


def placeholder_avatar(size=640):
    """Default Telegram-style placeholder: blue disc, white silhouette."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([0, 0, size, size], fill=(84, 169, 235, 255))
    head_r = size * 0.17
    cx, cy = size / 2, size * 0.40
    d.ellipse([cx - head_r, cy - head_r, cx + head_r, cy + head_r],
              fill=(255, 255, 255, 255))
    sw, sh = size * 0.62, size * 0.52
    d.ellipse([cx - sw / 2, size * 0.98 - sh / 2 - size * 0.16,
               cx + sw / 2, size * 0.98 + sh / 2 - size * 0.16],
              fill=(255, 255, 255, 255))
    return img


def _circle_photo(img, diameter, border=(255, 150, 190), border_w=10):
    img = img.convert("RGB")
    side = min(img.size)
    img = img.crop(((img.width - side) // 2, (img.height - side) // 2,
                    (img.width + side) // 2, (img.height + side) // 2))
    img = img.resize((diameter, diameter), Image.LANCZOS)
    out = Image.new("RGBA", (diameter + border_w * 2, diameter + border_w * 2),
                    (0, 0, 0, 0))
    mask = Image.new("L", (diameter, diameter), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([0, 0, diameter, diameter], fill=255)
    out.paste(img, (border_w, border_w), mask)
    d = ImageDraw.Draw(out)
    d.ellipse([border_w // 2, border_w // 2,
               diameter + border_w * 3 // 2, diameter + border_w * 3 // 2],
              outline=border + (255,), width=border_w)
    return out


async def fetch_avatar(client, user_id):
    """Download a user's profile photo as a PIL image, else placeholder."""
    try:
        photos = []
        async for p in client.get_profile_photos(user_id, limit=1):
            photos.append(p)
        if photos:
            buf = await client.download_media(photos[0].file_id, in_memory=True)
            if buf is not None:
                buf.seek(0)
                return Image.open(buf).convert("RGB")
    except Exception as e:
        log.debug("avatar fetch failed for %s: %s", user_id, e)
    return placeholder_avatar()


def _png(img) -> io.BytesIO:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    buf.name = "card.png"
    return buf


def couples_card(img1, img2) -> io.BytesIO:
    """Build the daily-couple card (1280x720) from two avatar images."""
    base = _gradient((W, H), (168, 216, 244), (214, 236, 250)).convert("RGBA")
    # soft decorative blobs + faint hearts, composited so they stay subtle
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    rng = random.Random(7)
    for _ in range(14):
        x, y = rng.randint(0, W), rng.randint(0, H)
        r = rng.randint(12, 40)
        od.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 44))
    for _ in range(10):
        _draw_heart(od, rng.randint(40, W - 40), rng.randint(40, H - 40),
                    rng.randint(8, 18), fill=(255, 140, 190, 60))
    base.alpha_composite(overlay)
    d = ImageDraw.Draw(base, "RGBA")

    dia = 330
    cy = 320
    left_cx, right_cx = 300, W - 300
    p1 = _circle_photo(img1, dia)
    p2 = _circle_photo(img2, dia)
    base.alpha_composite(p1, (left_cx - dia // 2 - 10, cy - dia // 2 - 10))
    base.alpha_composite(p2, (right_cx - dia // 2 - 10, cy - dia // 2 - 10))
    d = ImageDraw.Draw(base, "RGBA")

    # ECG / heartbeat line joining the two circles, small heart in middle
    mid_y = cy
    pts = [(left_cx + dia // 2 - 6, mid_y), (520, mid_y), (548, mid_y - 14),
           (576, mid_y + 46), (606, mid_y - 78), (636, mid_y + 10),
           (664, mid_y), (760, mid_y)]
    d.line(pts, fill=(235, 70, 130, 255), width=6, joint="curve")
    _draw_heart(d, 640, mid_y - 6, 20, fill=(235, 40, 110, 255))

    # small pink heart clusters above each circle
    for cx in (left_cx, right_cx):
        for dx, dy, s in ((-120, -196, 17), (-72, -222, 24), (-16, -206, 15),
                          (44, -224, 21), (98, -198, 14)):
            _draw_heart(d, cx + dx, cy + dy, s, fill=(255, 110, 175, 235))

    # glowing heart outline, top centre
    _glow_heart(base, W // 2, 128, 54)
    d = ImageDraw.Draw(base, "RGBA")

    # script line: You <heart> me  /  Forever & Always
    f_script = _font("script_bold", 84)
    f_small = _font("script", 34)
    you_w = d.textlength("You ", font=f_script)
    me_w = d.textlength(" me", font=f_script)
    heart_w = 64
    total = you_w + heart_w + me_w
    x0 = (W - total) / 2
    y0 = 566
    d.text((x0, y0), "You ", font=f_script, fill=(38, 44, 66, 255))
    _draw_heart(d, x0 + you_w + heart_w / 2, y0 + 52, 30,
                fill=(232, 30, 90, 255))
    d.text((x0 + you_w + heart_w, y0), " me", font=f_script,
           fill=(38, 44, 66, 255))
    sub = "Forever & Always"
    sw = d.textlength(sub, font=f_small)
    d.text(((W - sw) / 2 + 70, y0 + 88), sub, font=f_small,
           fill=(232, 60, 120, 255))
    return _png(base)


# --- Ship -------------------------------------------------------------------

SHIP_VERDICTS = [
    (0, 10, "Run. Just run."),
    (10, 25, "Yikes... barely a spark."),
    (25, 40, "Maybe as friends, okay?"),
    (40, 60, "There is something here."),
    (60, 80, "Strong chemistry!"),
    (80, 101, "Made for each other!"),
]


def ship_verdict(pct: int) -> str:
    for lo, hi, text in SHIP_VERDICTS:
        if lo <= pct < hi:
            return text
    return SHIP_VERDICTS[-1][2]


def ship_percentage(user_a: int, user_b: int, day: str) -> int:
    """Deterministic per pair per day, so repeats give the same score."""
    lo, hi = sorted((int(user_a), int(user_b)))
    digest = hashlib.sha256(f"{lo}:{hi}:{day}".encode()).hexdigest()
    return int(digest[:6], 16) % 101


def ship_card(img1, img2, name1, name2, pct) -> io.BytesIO:
    """Build the ship card (1280x720) from two avatars, names and a score."""
    base = _gradient((W, H), (214, 64, 160), (122, 60, 190)).convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    rng = random.Random(11)
    for _ in range(16):  # faint hearts background, composited to stay faint
        _draw_heart(od, rng.randint(30, W - 30), rng.randint(30, H - 30),
                    rng.randint(14, 42), fill=(255, 255, 255, 30))
    base.alpha_composite(overlay)
    d = ImageDraw.Draw(base, "RGBA")

    dia = 300
    cy = 268
    left_cx, right_cx = 300, W - 300
    p1 = _circle_photo(img1, dia, border=(255, 255, 255), border_w=8)
    p2 = _circle_photo(img2, dia, border=(255, 255, 255), border_w=8)
    base.alpha_composite(p1, (left_cx - dia // 2 - 8, cy - dia // 2 - 8))
    base.alpha_composite(p2, (right_cx - dia // 2 - 8, cy - dia // 2 - 8))
    d = ImageDraw.Draw(base, "RGBA")

    # big red heart in the centre holding the percentage
    _draw_heart(d, W // 2, cy, 118, fill=(232, 30, 70, 255),
                outline=(255, 255, 255, 255), width=4)
    f_pct = _font("bold", 62)
    pct_text = f"{pct}%"
    tw = d.textlength(pct_text, font=f_pct)
    d.text((W // 2 - tw / 2, cy - 44), pct_text, font=f_pct,
           fill=(255, 255, 255, 255))

    # names in bold caps under the photos
    f_name = _font("bold", 44)
    for cx, name in ((left_cx, name1), (right_cx, name2)):
        label = (name or "USER").upper()[:16]
        tw = d.textlength(label, font=f_name)
        while tw > dia + 90 and len(label) > 3:
            label = label[:-2].rstrip() + "…"
            tw = d.textlength(label, font=f_name)
        d.text((cx - tw / 2, cy + dia // 2 + 26), label, font=f_name,
               fill=(255, 255, 255, 255))

    # progress bar filled to the percentage
    bar_w, bar_h = 760, 40
    bx, by = (W - bar_w) // 2, 548
    d.rounded_rectangle([bx, by, bx + bar_w, by + bar_h], radius=bar_h // 2,
                        fill=(255, 255, 255, 255))
    fill_w = max(bar_h, int(bar_w * pct / 100))
    if pct > 0:
        d.rounded_rectangle([bx, by, bx + fill_w, by + bar_h],
                            radius=bar_h // 2, fill=(250, 200, 40, 255))

    verdict = ship_verdict(pct)
    f_verdict = _font("bold", 42)
    tw = d.textlength(verdict, font=f_verdict)
    d.text(((W - tw) / 2, by + bar_h + 26), verdict, font=f_verdict,
           fill=(255, 255, 255, 255))
    return _png(base)
