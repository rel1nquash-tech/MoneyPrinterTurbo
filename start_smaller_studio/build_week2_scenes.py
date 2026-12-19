#!/usr/bin/env python3
"""Generate 12 bespoke 1080x1920 30fps animated UI scene clips for Week 2 (ep04-ep06).

All hero graphics stay strictly inside y=230..1000px so:
- y=0..210px stays clear for the animated progress bar (y=84px) & brand eyebrow (y=120px)
- y=1040..1360px stays calm & dark for the kinetic caption pill centered at y=1180px
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

KIT_DIR = Path(__file__).resolve().parent
REPO_ROOT = KIT_DIR.parent
SCENES_DIR = KIT_DIR / "scenes"
THUMBS_DIR = KIT_DIR / "thumbnails"
FONT_BOLD = str(REPO_ROOT / "resource" / "fonts" / "BeVietnamPro-Bold.ttf")
FONT_MED = str(REPO_ROOT / "resource" / "fonts" / "BeVietnamPro-Medium.ttf")

W, H = 1080, 1920
FPS = 30
DURATION_S = 6.5
TOTAL_FRAMES = int(round(DURATION_S * FPS))  # 195 frames

BG_NAVY = (15, 30, 37)       # #0F1E25
CARD_BG = (22, 42, 51)       # #162A33
CARD_BG_DARK = (17, 34, 42)
BORDER = (43, 70, 84)        # #2B4654
AMBER = (230, 159, 69)       # #E69F45
WHITE = (255, 255, 255)      # #FFFFFF
MUTED = (159, 179, 189)      # #9FB3BD
CORAL = (217, 75, 67)        # #D94B43


def fnt_bold(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD, size)


def fnt_med(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_MED, size)


def clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def progress(t: float, t0: float, t1: float) -> float:
    if t1 <= t0:
        return 1.0 if t >= t1 else 0.0
    return clamp01((t - t0) / (t1 - t0))


def ease_out(x: float) -> float:
    u = clamp01(x)
    return 1.0 - (1.0 - u) ** 3


def ease_in_out(x: float) -> float:
    u = clamp01(x)
    return 3 * u * u - 2 * u * u * u


def lerp(a: float, b: float, u: float) -> float:
    return a + (b - a) * u


def make_grid_bg(glow_center: tuple[int, int] = (540, 560), glow_alpha: int = 44) -> Image.Image:
    base = Image.new("RGBA", (W, H), (*BG_NAVY, 255))
    draw = ImageDraw.Draw(base)
    for gx in range(60, W, 120):
        draw.line([(gx, 0), (gx, H)], fill=(43, 70, 84, 52), width=1)
    for gy in range(60, H, 120):
        draw.line([(0, gy), (W, gy)], fill=(43, 70, 84, 52), width=1)

    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx, cy = glow_center
    ImageDraw.Draw(glow).ellipse([cx - 420, cy - 340, cx + 420, cy + 340], fill=(*AMBER, glow_alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(130))
    base = Image.alpha_composite(base, glow)

    # Extra calm darkening across caption band (y=1030..1390) & bottom
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(980, H):
        u = clamp01((y - 980) / 380.0)
        sd.line([(0, y), (W, y)], fill=(*BG_NAVY, int(130 * u)))
    return Image.alpha_composite(base, shade).convert("RGB")


def cover_crop(img: Image.Image, target_w: int, target_h: int, x_bias: float = 0.5, y_bias: float = 0.5, zoom: float = 1.0) -> Image.Image:
    w, h = img.size
    crop_w = max(1, int(w / zoom))
    crop_h = max(1, int(h / zoom))
    scale = max(target_w / crop_w, target_h / crop_h)
    fcw = min(w, max(1, int(target_w / scale)))
    fch = min(h, max(1, int(target_h / scale)))
    left = int((w - fcw) * x_bias)
    top = int((h - fch) * y_bias)
    return img.crop((left, top, left + fcw, top + fch)).resize((target_w, target_h), Image.Resampling.LANCZOS)


def draw_photo_zoom_bg(src_rgb: Image.Image, zoom: float, darken: float = 0.56, x_bias: float = 0.5, y_bias: float = 0.45) -> Image.Image:
    frame = cover_crop(src_rgb, W, H, x_bias=x_bias, y_bias=y_bias, zoom=zoom)
    frame = ImageEnhance.Brightness(frame).enhance(darken)
    frame = ImageEnhance.Contrast(frame).enhance(1.08)
    rgba = frame.convert("RGBA")
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(950, H):
        u = clamp01((y - 950) / 420.0)
        sd.line([(0, y), (W, y)], fill=(*BG_NAVY, int(175 * u)))
    for y in range(0, 260):
        u = 1.0 - y / 260.0
        sd.line([(0, y), (W, y)], fill=(*BG_NAVY, int(145 * u)))
    return Image.alpha_composite(rgba, shade).convert("RGB")


def draw_pill(draw: ImageDraw.ImageDraw, cx: int, cy: int, text: str, font: ImageFont.FreeTypeFont,
              bg: tuple[int, int, int, int], fg: tuple[int, int, int], outline: tuple[int, int, int, int] | None = None,
              pad_x: int = 30, pad_y: int = 16, radius: int = 24) -> None:
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x0, y0 = cx - tw // 2 - pad_x, cy - th // 2 - pad_y
    x1, y1 = cx + tw // 2 + pad_x, cy + th // 2 + pad_y
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=bg, outline=outline, width=2 if outline else 0)
    draw.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), text, font=font, fill=fg)


def draw_window_dots(draw: ImageDraw.ImageDraw, x: int, y: int) -> None:
    for i, col in enumerate(((217, 75, 67), (230, 159, 69), (90, 128, 140))):
        draw.ellipse([x + i * 24, y, x + i * 24 + 13, y + 13], fill=col)


def draw_check(draw: ImageDraw.ImageDraw, cx: int, cy: int, s: float, color: tuple[int, int, int], width: int = 6) -> None:
    pts = [(cx - 0.55 * s, cy + 0.05 * s), (cx - 0.12 * s, cy + 0.48 * s), (cx + 0.62 * s, cy - 0.42 * s)]
    draw.line(pts, fill=color, width=width, joint="curve")


def draw_cross(draw: ImageDraw.ImageDraw, cx: int, cy: int, s: float, color: tuple[int, int, int], width: int = 6) -> None:
    draw.line([(cx - s, cy - s), (cx + s, cy + s)], fill=color, width=width)
    draw.line([(cx + s, cy - s), (cx - s, cy + s)], fill=color, width=width)


def encode_clip(out_path: Path, frame_fn: Callable[[float, int], Image.Image]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "-an",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for i in range(TOTAL_FRAMES):
        t = i / FPS
        frame = frame_fn(t, i)
        if frame.mode != "RGB":
            frame = frame.convert("RGB")
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed ({rc}) encoding {out_path}")


# ---------------------------------------------------------------------------
# EPISODE 4 — "Delete Your Morning Routine. Try This 10-Second Start"
# ---------------------------------------------------------------------------

def build_ep04_scene1(out: Path) -> None:
    bg = make_grid_bg((540, 560), 34)
    rows = [
        ("05:00", "Cold Shower"),
        ("05:15", "Gratitude Journal"),
        ("05:30", "Breathwork"),
        ("05:45", "Plan Your Day"),
    ]
    f_head = fnt_bold(30)
    f_time = fnt_bold(30)
    f_item = fnt_med(36)
    f_pill = fnt_bold(30)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")
        # Main checklist card y=250..850
        d.rounded_rectangle([96, 250, 984, 845], radius=32, fill=(*CARD_BG, 245), outline=(*BORDER, 255), width=3)
        d.text((146, 294), "MORNING ROUTINE  •  45 MIN", font=f_head, fill=AMBER)
        d.line([(146, 354), (934, 354)], fill=BORDER, width=2)

        for idx, (tm, label) in enumerate(rows):
            ry = 408 + idx * 105
            strike_u = ease_out(progress(t, 0.55 + idx * 0.78, 1.15 + idx * 0.78))
            dim_col = tuple(int(lerp(WHITE[c], MUTED[c] - 25, strike_u)) for c in range(3))
            d.rounded_rectangle([146, ry - 12, 934, ry + 66], radius=16, fill=(*CARD_BG_DARK, 210), outline=(*BORDER, 150), width=2)
            d.text((180, ry + 8), tm, font=f_time, fill=AMBER if strike_u < 0.2 else MUTED)
            d.text((310, ry + 4), label, font=f_item, fill=dim_col)
            if strike_u > 0.01:
                sw = int(lerp(0, 740, strike_u))
                d.line([(170, ry + 27), (170 + sw, ry + 27)], fill=CORAL, width=8)

        # Bottom status pill pulsing gently inside y=880..975
        pulse = 0.5 + 0.5 * math.sin(max(0.0, t - 2.0) * 5.0)
        border_a = int(lerp(130, 245, pulse)) if t > 1.8 else 110
        draw_pill(d, 540, 928, "REAL TASK: UNTOUCHED", f_pill,
                  bg=(48, 22, 24, 240), fg=CORAL, outline=(*CORAL, border_a), pad_x=40, pad_y=20, radius=26)
        return img

    encode_clip(out, frame)


def build_ep04_scene2(out: Path) -> None:
    bg = make_grid_bg((540, 580), 48)
    notifs = [
        ("Slack", "14 unread mentions", CORAL, 310),
        ("Email", "29 new inbox threads", (110, 148, 168), 475),
        ("Messages", "8 waiting alerts", (110, 148, 168), 640),
    ]
    f_app = fnt_bold(32)
    f_sub = fnt_med(28)
    f_file = fnt_bold(42)
    f_tag = fnt_bold(26)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        # Distraction cards slide off-left between t=0.75..2.4
        for idx, (app, sub, badge_col, ny) in enumerate(notifs):
            u = ease_in_out(progress(t, 0.70 + idx * 0.22, 2.05 + idx * 0.22))
            if u >= 1.0:
                continue
            dx = int(-1050 * u)
            a = int(255 * (1.0 - u * 0.85))
            x0, x1 = 120 + dx, 960 + dx
            d.rounded_rectangle([x0, ny, x1, ny + 132], radius=24, fill=(*CARD_BG, a), outline=(*BORDER, a), width=2)
            d.ellipse([x0 + 36, ny + 44, x0 + 82, ny + 90], fill=(*badge_col, a))
            d.text((x0 + 112, ny + 26), app, font=f_app, fill=(*WHITE, a))
            d.text((x0 + 112, ny + 72), sub, font=f_sub, fill=(*MUTED, a))

        # Target file card slides smoothly into center focus (y=360..840)
        in_u = ease_out(progress(t, 1.85, 3.65))
        if in_u > 0.01:
            oy = int(lerp(180, 0, in_u))
            alpha = int(255 * in_u)
            y0, y1 = 360 + oy, 835 + oy
            glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(glow).rounded_rectangle([118, y0 - 6, 962, y1 + 6], radius=36, fill=(*AMBER, int(75 * in_u)))
            img = Image.alpha_composite(img.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(28))).convert("RGB")
            d = ImageDraw.Draw(img, "RGBA")

            d.rounded_rectangle([118, y0, 962, y1], radius=34, fill=(*CARD_BG, alpha), outline=(*AMBER, alpha), width=4)
            draw_pill(d, 540, y0 + 78, "FIRST MOVE  •  BEFORE INBOX", f_tag,
                      bg=(230, 159, 69, int(42 * in_u)), fg=AMBER, outline=(*AMBER, int(170 * in_u)), pad_x=28, pad_y=12, radius=18)
            # Minimal amber doc icon
            ix0, iy0 = 468, y0 + 138
            d.rounded_rectangle([ix0, iy0, ix0 + 144, iy0 + 168], radius=20, fill=(*AMBER, alpha))
            for ly in (iy0 + 44, iy0 + 78, iy0 + 112):
                d.rounded_rectangle([ix0 + 26, ly, ix0 + (116 if ly < iy0 + 112 else 90), ly + 12], radius=5, fill=(*BG_NAVY, int(190 * in_u)))
            draw_pill(d, 540, y0 + 382, "HARDEST_TASK.doc", f_file,
                      bg=(15, 30, 37, int(220 * in_u)), fg=WHITE, outline=(*BORDER, alpha), pad_x=36, pad_y=14, radius=18)

        return img

    encode_clip(out, frame)


def build_ep04_scene3(out: Path) -> None:
    bg = make_grid_bg((540, 560), 40)
    lines = [
        "• What the client actually needs",
        "• Draft rough numbers first",
        "• Send ugly version by 2pm",
    ]
    full_text = "\n".join(lines)
    f_hdr = fnt_bold(26)
    f_timer = fnt_bold(30)
    f_body = fnt_med(36)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        # Dark editor window y=250..960
        d.rounded_rectangle([88, 250, 992, 955], radius=32, fill=(*CARD_BG, 250), outline=(*AMBER, 165), width=3)
        d.rounded_rectangle([88, 250, 992, 338], radius=32, fill=(*CARD_BG_DARK, 255))
        d.rectangle([88, 306, 992, 338], fill=(*CARD_BG_DARK, 255))
        d.line([(88, 338), (992, 338)], fill=BORDER, width=2)
        draw_window_dots(d, 128, 288)
        d.text((228, 280), "HARDEST_TASK.doc", font=f_hdr, fill=WHITE)

        # Live ticking amber stopwatch 00:00 -> 00:10
        secs = int(min(10, math.floor(progress(t, 0.2, 5.0) * 10.0 + 0.001)))
        draw_pill(d, 876, 294, f"00:{secs:02d}", f_timer,
                  bg=(*AMBER, 42), fg=AMBER, outline=(*AMBER, 190), pad_x=22, pad_y=10, radius=16)

        # Live typing across t=0.45..4.85
        u = progress(t, 0.45, 4.85)
        shown = full_text[: int(round(u * len(full_text)))]
        shown_lines = shown.split("\n")
        cursor_on = (int(t * 2.5) % 2 == 0) or (u < 1.0 and t < 4.9)

        y = 420
        for li, ln in enumerate(shown_lines):
            col = AMBER if ln.startswith("•") else WHITE
            if ln.startswith("•"):
                d.text((138, y), "•", font=f_body, fill=AMBER)
                d.text((178, y), ln[2:], font=f_body, fill=WHITE)
                tx_end = 178 + int(d.textlength(ln[2:], font=f_body))
            else:
                d.text((138, y), ln, font=f_body, fill=col)
                tx_end = 138 + int(d.textlength(ln, font=f_body))
            if li == len(shown_lines) - 1 and cursor_on:
                d.rectangle([tx_end + 6, y + 4, tx_end + 12, y + 46], fill=AMBER)
            y += 108

        # Subtle footer counter
        d.line([(128, 862), (952, 862)], fill=BORDER, width=2)
        words = len([w for w in shown.replace("•", " ").split() if w])
        d.text((138, 888), f"{words} words typed  •  zero inbox checked", font=fnt_med(26), fill=MUTED)
        return img

    encode_clip(out, frame)


def build_ep04_scene4(out: Path) -> None:
    photo = Image.open(SCENES_DIR / "ep02" / "scene_4.jpg").convert("RGB")
    f_big = fnt_bold(56)
    f_sub = fnt_med(28)

    def frame(t: float, _: int) -> Image.Image:
        zoom = lerp(1.0, 1.09, t / DURATION_S)
        img = draw_photo_zoom_bg(photo, zoom=zoom, darken=0.52, x_bias=0.52, y_bias=0.45)
        d = ImageDraw.Draw(img, "RGBA")

        # Dark-glass centered badge inside y=300..820
        d.rounded_rectangle([190, 290, 890, 860], radius=44, fill=(*BG_NAVY, 224), outline=(*AMBER, 175), width=3)
        cx, cy, r = 540, 505, 118
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*BORDER, 220), width=18)

        ring_u = ease_out(progress(t, 0.35, 3.85))
        if ring_u > 0.01:
            end_deg = -90 + 360 * ring_u
            d.arc([cx - r, cy - r, cx + r, cy + r], start=-90, end=end_deg, fill=AMBER, width=18)

        chk_u = ease_out(progress(t, 3.55, 4.35))
        if chk_u > 0.01:
            draw_check(d, cx, cy, 58 * chk_u, WHITE, width=14)
        else:
            pct_txt = f"{int(round(ring_u * 100))}%"
            pf = fnt_bold(48)
            bb = d.textbbox((0, 0), pct_txt, font=pf)
            d.text((cx - (bb[2] - bb[0]) // 2, cy - (bb[3] - bb[1]) // 2 - bb[1]), pct_txt, font=pf, fill=AMBER)

        lb = d.textbbox((0, 0), "10-SEC START", font=f_big)
        d.text((540 - (lb[2] - lb[0]) // 2, 682), "10-SEC START", font=f_big, fill=WHITE)
        sb = d.textbbox((0, 0), "BEATS THE PERFECT ROUTINE", font=f_sub)
        d.text((540 - (sb[2] - sb[0]) // 2, 764), "BEATS THE PERFECT ROUTINE", font=f_sub, fill=AMBER)
        return img

    encode_clip(out, frame)


# ---------------------------------------------------------------------------
# EPISODE 5 — "Stop Cleaning Your Desk Before You Start"
# ---------------------------------------------------------------------------

def build_ep05_scene1(out: Path) -> None:
    thumb = Image.open(THUMBS_DIR / "thumb_60sec_reset.jpg").convert("RGB")
    left_half = thumb.crop((0, 0, thumb.size[0] // 2, thumb.size[1]))
    tasks = ["Wipe desk surface", "Sort desktop folders", "Align pens & mugs"]
    f_hdr = fnt_bold(28)
    f_row = fnt_med(38)
    f_pill = fnt_bold(32)

    def frame(t: float, _: int) -> Image.Image:
        zoom = lerp(1.0, 1.10, t / DURATION_S)
        img = draw_photo_zoom_bg(left_half, zoom=zoom, darken=0.45, x_bias=0.5, y_bias=0.5)
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([108, 275, 972, 770], radius=34, fill=(*BG_NAVY, 232), outline=(*BORDER, 255), width=3)
        d.text((156, 320), "FAKE-PRODUCTIVE CHECKLIST", font=f_hdr, fill=MUTED)
        d.line([(156, 376), (924, 376)], fill=BORDER, width=2)

        for idx, label in enumerate(tasks):
            ry = 432 + idx * 104
            chk_u = ease_out(progress(t, 0.45 + idx * 0.72, 0.95 + idx * 0.72))
            box = [156, ry + 4, 210, ry + 58]
            d.rounded_rectangle(box, radius=12, fill=(*MUTED, int(65 * chk_u)), outline=MUTED, width=3)
            if chk_u > 0.15:
                draw_check(d, 183, ry + 31, 18 * chk_u, MUTED, width=6)
            d.text((242, ry + 6), label, font=f_row, fill=MUTED if chk_u > 0.4 else WHITE)

        # Slide-in coral pill
        su = ease_out(progress(t, 2.75, 3.65))
        if su > 0.01:
            py = int(lerp(940, 865, su))
            draw_pill(d, 540, py, "AVOIDANCE IN DISGUISE", f_pill,
                      bg=(52, 22, 24, int(245 * su)), fg=CORAL, outline=(*CORAL, int(230 * su)),
                      pad_x=42, pad_y=22, radius=28)
        return img

    encode_clip(out, frame)


def build_ep05_scene2(out: Path) -> None:
    bg = make_grid_bg((540, 620), 42)
    f_hdr = fnt_bold(30)
    f_lbl = fnt_bold(36)
    f_badge = fnt_bold(28)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([88, 285, 992, 925], radius=34, fill=(*CARD_BG, 248), outline=(*BORDER, 255), width=3)
        d.text((140, 336), "WHERE YOUR ENERGY GOES", font=f_hdr, fill=AMBER)
        d.line([(140, 392), (940, 392)], fill=BORDER, width=2)

        # Row 1: Easy Neatness
        d.text((140, 444), "EASY NEATNESS", font=f_lbl, fill=MUTED)
        d.rounded_rectangle([140, 508, 940, 574], radius=18, fill=(*BG_NAVY, 240), outline=BORDER, width=2)
        u1 = ease_out(progress(t, 0.35, 1.95))
        bw1 = max(24, int(lerp(0, 740, u1)))
        d.rounded_rectangle([144, 512, 144 + bw1, 570], radius=15, fill=(92, 118, 132, 255))
        if t > 1.75:
            a1 = int(255 * ease_out(progress(t, 1.75, 2.25)))
            draw_pill(d, 775, 464, "ZERO PROGRESS", f_badge,
                      bg=(52, 22, 24, a1), fg=CORAL, outline=(*CORAL, a1), pad_x=24, pad_y=10, radius=16)

        # Row 2: Real Work
        d.text((140, 668), "REAL WORK", font=f_lbl, fill=WHITE)
        d.rounded_rectangle([140, 732, 940, 798], radius=18, fill=(*BG_NAVY, 240), outline=(*AMBER, 160), width=2)
        u2 = ease_out(progress(t, 2.05, 4.45))
        if u2 > 0.01:
            bw2 = max(24, int(lerp(0, 792, u2)))
            d.rounded_rectangle([144, 736, 144 + bw2, 794], radius=15, fill=AMBER)
        if t > 4.05:
            a2 = int(255 * ease_out(progress(t, 4.05, 4.55)))
            draw_pill(d, 758, 688, "MOVES THE NEEDLE", f_badge,
                      bg=(*AMBER, int(42 * a2 / 255)), fg=AMBER, outline=(*AMBER, a2), pad_x=24, pad_y=10, radius=16)

        return img

    encode_clip(out, frame)


def build_ep05_scene3(out: Path) -> None:
    photo = Image.open(SCENES_DIR / "ep02" / "scene_1.jpg").convert("RGB")
    steps = ["1. PAUSE", "2. SIT", "3. OPEN FILE"]
    f_step = fnt_bold(30)

    def frame(t: float, _: int) -> Image.Image:
        zoom = lerp(1.0, 1.10, t / DURATION_S)
        img = draw_photo_zoom_bg(photo, zoom=zoom, darken=0.58, x_bias=0.5, y_bias=0.55)
        d = ImageDraw.Draw(img, "RGBA")

        # Horizontal 3-step amber indicator bar strictly inside y=260..390
        d.rounded_rectangle([72, 268, 1008, 392], radius=30, fill=(*BG_NAVY, 232), outline=(*BORDER, 255), width=2)
        positions = [228, 540, 852]
        for idx, (label, cx) in enumerate(zip(steps, positions)):
            active = progress(t, 0.5 + idx * 1.15, 0.95 + idx * 1.15)
            is_on = active > 0.2
            bg_c = (*AMBER, 255) if is_on else (*CARD_BG, 230)
            fg_c = BG_NAVY if is_on else MUTED
            out_c = (*AMBER, 255) if is_on else (*BORDER, 200)
            draw_pill(d, cx, 330, label, f_step, bg=bg_c, fg=fg_c, outline=out_c, pad_x=28, pad_y=16, radius=20)
            if idx < 2:
                ax0, ax1 = cx + 114, positions[idx + 1] - 120
                d.line([(ax0, 330), (ax1, 330)], fill=AMBER if active > 0.8 else BORDER, width=4)

        return img

    encode_clip(out, frame)


def build_ep05_scene4(out: Path) -> None:
    bg = make_grid_bg((540, 560), 42)
    f_tag = fnt_bold(26)
    f_title = fnt_bold(40)
    f_sub = fnt_med(30)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        # Top card: FIRST: OPEN AVOIDED DOC (y=260..585)
        u_top = ease_out(progress(t, 0.2, 0.8))
        d.rounded_rectangle([108, 265, 972, 585], radius=32, fill=(*CARD_BG, int(250 * u_top)), outline=(*AMBER, 240), width=4)
        d.text((156, 308), "FIRST  •  START HERE", font=f_tag, fill=AMBER)
        d.text((156, 352), "OPEN AVOIDED DOC", font=f_title, fill=WHITE)

        # 3 minimalist typing skeleton lines filling in (0.6s..3.2s)
        widths = [710, 620, 440]
        for i, mw in enumerate(widths):
            lu = ease_out(progress(t, 0.65 + i * 0.72, 1.35 + i * 0.72))
            ly = 432 + i * 38
            d.rounded_rectangle([156, ly, 156 + mw, ly + 18], radius=9, fill=(*BG_NAVY, 240))
            if lu > 0.02:
                d.rounded_rectangle([156, ly, 156 + int(mw * lu), ly + 18], radius=9, fill=AMBER if i == 2 else (218, 229, 235))

        # Animated downward amber arrow (y=600..692)
        au = ease_out(progress(t, 2.9, 3.6))
        if au > 0.05:
            ay_top = 602
            ay_mid = int(lerp(610, 656, au))
            d.line([(540, ay_top), (540, ay_mid)], fill=AMBER, width=10)
            d.polygon([(512, ay_mid - 4), (568, ay_mid - 4), (540, ay_mid + 34)], fill=AMBER)

        # Bottom card: REWARD AFTER: TIDY DESK ✓ (y=712..965)
        ru = ease_out(progress(t, 3.35, 4.45))
        b_col = (*AMBER, 255) if ru > 0.5 else (*BORDER, 220)
        card_fill = (28, 52, 62, 250) if ru > 0.4 else (*CARD_BG_DARK, 190)
        d.rounded_rectangle([108, 712, 972, 955], radius=32, fill=card_fill, outline=b_col, width=3)
        d.text((156, 756), "REWARD AFTER", font=f_tag, fill=AMBER if ru > 0.4 else MUTED)
        d.text((156, 804), "TIDY YOUR DESK", font=f_title, fill=WHITE if ru > 0.4 else MUTED)
        d.text((156, 868), "Earned after 60 seconds of real output", font=f_sub, fill=MUTED)
        if ru > 0.55:
            cx, cy = 876, 834
            d.ellipse([cx - 44, cy - 44, cx + 44, cy + 44], fill=AMBER)
            draw_check(d, cx, cy, 24 * min(1.0, (ru - 0.55) / 0.35), BG_NAVY, width=9)

        return img

    encode_clip(out, frame)


# ---------------------------------------------------------------------------
# EPISODE 6 — "The 3-Word File Name That Stops Overthinking"
# ---------------------------------------------------------------------------

def build_ep06_scene1(out: Path) -> None:
    bg = make_grid_bg((540, 560), 28)
    f_hdr = fnt_bold(28)
    f_badge = fnt_bold(26)
    f_foot = fnt_med(28)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        pulse = 0.5 + 0.5 * math.sin(t * 4.5)
        border_a = int(lerp(130, 255, pulse))

        # Editor window y=250..965
        d.rounded_rectangle([88, 250, 992, 965], radius=32, fill=(*CARD_BG, 248), outline=(*CORAL, border_a), width=4)
        d.rounded_rectangle([88, 250, 992, 344], radius=32, fill=(*CARD_BG_DARK, 255))
        d.rectangle([88, 310, 992, 344], fill=(*CARD_BG_DARK, 255))
        d.line([(88, 344), (992, 344)], fill=BORDER, width=2)
        draw_window_dots(d, 128, 290)
        d.text((226, 280), "FINAL_REPORT_v3.docx", font=f_hdr, fill=WHITE)

        draw_pill(d, 540, 422, "PERFECTIONISM: HIGH", f_badge,
                  bg=(52, 22, 24, 245), fg=CORAL, outline=(*CORAL, border_a), pad_x=32, pad_y=14, radius=20)

        # Stark blank white page inside editor
        d.rounded_rectangle([180, 488, 900, 845], radius=16, fill=(242, 245, 247, 255))
        if int(t * 2.0) % 2 == 0:
            d.rectangle([232, 548, 240, 622], fill=BG_NAVY)

        d.text((140, 888), "0 words  •  frozen for 40 min", font=f_foot, fill=MUTED)
        return img

    encode_clip(out, frame)


def build_ep06_scene2(out: Path) -> None:
    bg = make_grid_bg((540, 560), 46)
    old_name = "FINAL_REPORT_v3"
    new_name = "UGLY DRAFT 00"
    f_lbl = fnt_bold(26)
    f_name = fnt_bold(56)
    f_pill = fnt_bold(30)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        outline_rgb = AMBER if t > 2.2 else BORDER
        d.rounded_rectangle([88, 330, 992, 855], radius=36, fill=(*CARD_BG, 248), outline=(*outline_rgb, 240), width=4)
        d.text((144, 382), "RENAME DOCUMENT FILE", font=f_lbl, fill=AMBER if t > 2.2 else MUTED)

        # Input box y=458..612
        box_rgb = AMBER if t > 1.2 else BORDER
        d.rounded_rectangle([136, 458, 944, 612], radius=22, fill=(*BG_NAVY, 250), outline=(*box_rgb, 255), width=3)

        tx_x, tx_y = 178, 500
        if t < 1.2:
            # Highlight old_name in selection tint after 0.35s
            tw = int(d.textlength(old_name, font=f_name))
            if t > 0.35:
                d.rounded_rectangle([tx_x - 10, tx_y - 8, tx_x + tw + 10, tx_y + 76], radius=10, fill=(70, 118, 152, 165))
            d.text((tx_x, tx_y), old_name, font=f_name, fill=WHITE)
        elif t < 2.2:
            # Rapidly backspace old_name
            bu = progress(t, 1.2, 2.05)
            remain = old_name[: max(0, int(round(len(old_name) * (1.0 - bu))))]
            d.text((tx_x, tx_y), remain, font=f_name, fill=WHITE)
            cx = tx_x + int(d.textlength(remain, font=f_name)) + 6
            d.rectangle([cx, tx_y + 2, cx + 6, tx_y + 72], fill=AMBER)
        else:
            # Type UGLY DRAFT 00 in glowing warm amber
            tu = progress(t, 2.2, 4.45)
            shown = new_name[: int(round(len(new_name) * tu))]
            glow_l = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(glow_l).text((tx_x, tx_y), shown, font=f_name, fill=(*AMBER, 115))
            img = Image.alpha_composite(img.convert("RGBA"), glow_l.filter(ImageFilter.GaussianBlur(14))).convert("RGB")
            d = ImageDraw.Draw(img, "RGBA")
            d.text((tx_x, tx_y), shown, font=f_name, fill=AMBER)
            if int(t * 2.6) % 2 == 0 or tu < 1.0:
                cx = tx_x + int(d.textlength(shown, font=f_name)) + 8
                d.rectangle([cx, tx_y + 2, cx + 7, tx_y + 72], fill=AMBER)

        if t > 4.4:
            su = ease_out(progress(t, 4.4, 5.05))
            draw_pill(d, 540, 728, "STAKES LOWERED", f_pill,
                      bg=(*AMBER, int(42 * su)), fg=AMBER, outline=(*AMBER, int(235 * su)),
                      pad_x=40, pad_y=18, radius=24)
        else:
            d.text((144, 704), "Three words remove the pressure to impress anyone.", font=fnt_med(28), fill=MUTED)

        return img

    encode_clip(out, frame)


def build_ep06_scene3(out: Path) -> None:
    bg = make_grid_bg((540, 600), 40)
    f_hdr = fnt_bold(30)
    f_big = fnt_bold(110)
    f_pill = fnt_bold(32)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([92, 290, 988, 935], radius=36, fill=(*CARD_BG, 248), outline=(*BORDER, 255), width=3)
        d.text((148, 344), "PERFECTIONISM PRESSURE", font=f_hdr, fill=MUTED)

        u = ease_in_out(progress(t, 0.75, 4.15))
        pct = int(round(lerp(95, 12, u)))
        col = tuple(int(lerp(CORAL[c], AMBER[c], u)) for c in range(3))

        ptxt = f"{pct}%"
        pb = d.textbbox((0, 0), ptxt, font=f_big)
        d.text((540 - (pb[2] - pb[0]) // 2, 424), ptxt, font=f_big, fill=col)

        # Wide horizontal gauge bar
        bx0, by0, bx1, by1 = 148, 616, 932, 686
        d.rounded_rectangle([bx0, by0, bx1, by1], radius=24, fill=(*BG_NAVY, 245), outline=BORDER, width=2)
        fw = max(36, int(lerp(0, bx1 - bx0 - 8, pct / 100.0)))
        d.rounded_rectangle([bx0 + 4, by0 + 4, bx0 + 4 + fw, by1 - 4], radius=20, fill=col)

        if t > 3.85:
            fu = ease_out(progress(t, 3.85, 4.45))
            draw_pill(d, 540, 814, "FREE TO WRITE", f_pill,
                      bg=(*AMBER, int(45 * fu)), fg=AMBER, outline=(*AMBER, int(235 * fu)),
                      pad_x=42, pad_y=20, radius=24)
        else:
            d.text((294, 792), "Lowering the filename drops the fear.", font=fnt_med(28), fill=MUTED)

        return img

    encode_clip(out, frame)


def build_ep06_scene4(out: Path) -> None:
    bg = make_grid_bg((540, 560), 42)
    draft_lines = [
        "Here is what actually",
        "happened this week. Two",
        "things slowed us down and",
        "here is the fix.",
    ]
    full_draft = "\n".join(draft_lines)
    f_hdr = fnt_bold(28)
    f_body = fnt_med(42)
    f_cnt = fnt_bold(30)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([88, 250, 992, 965], radius=32, fill=(*CARD_BG, 250), outline=(*AMBER, 195), width=3)
        d.rounded_rectangle([88, 250, 992, 342], radius=32, fill=(*CARD_BG_DARK, 255))
        d.rectangle([88, 308, 992, 342], fill=(*CARD_BG_DARK, 255))
        d.line([(88, 342), (992, 342)], fill=BORDER, width=2)
        draw_window_dots(d, 128, 290)
        d.text((228, 280), "UGLY DRAFT 00", font=f_hdr, fill=AMBER)

        u = progress(t, 0.35, 4.95)
        shown = full_draft[: int(round(u * len(full_draft)))]
        shown_lines = shown.split("\n")
        cursor_on = (int(t * 2.5) % 2 == 0) or (u < 1.0)

        y = 432
        for li, ln in enumerate(shown_lines):
            d.text((146, y), ln, font=f_body, fill=WHITE)
            if li == len(shown_lines) - 1 and cursor_on:
                ex = 146 + int(d.textlength(ln, font=f_body)) + 6
                d.rectangle([ex, y + 4, ex + 7, y + 54], fill=AMBER)
            y += 88

        d.line([(128, 845), (952, 845)], fill=BORDER, width=2)
        d.text((146, 888), "zero backspacing", font=fnt_med(28), fill=MUTED)
        word_count = len([w for w in shown.split() if w])
        draw_pill(d, 822, 902, f"{word_count} words", f_cnt,
                  bg=(*AMBER, 44), fg=AMBER, outline=(*AMBER, 220), pad_x=28, pad_y=12, radius=18)

        return img

    encode_clip(out, frame)


def main() -> int:
    jobs = [
        (SCENES_DIR / "ep04" / "scene_1.mp4", build_ep04_scene1),
        (SCENES_DIR / "ep04" / "scene_2.mp4", build_ep04_scene2),
        (SCENES_DIR / "ep04" / "scene_3.mp4", build_ep04_scene3),
        (SCENES_DIR / "ep04" / "scene_4.mp4", build_ep04_scene4),
        (SCENES_DIR / "ep05" / "scene_1.mp4", build_ep05_scene1),
        (SCENES_DIR / "ep05" / "scene_2.mp4", build_ep05_scene2),
        (SCENES_DIR / "ep05" / "scene_3.mp4", build_ep05_scene3),
        (SCENES_DIR / "ep05" / "scene_4.mp4", build_ep05_scene4),
        (SCENES_DIR / "ep06" / "scene_1.mp4", build_ep06_scene1),
        (SCENES_DIR / "ep06" / "scene_2.mp4", build_ep06_scene2),
        (SCENES_DIR / "ep06" / "scene_3.mp4", build_ep06_scene3),
        (SCENES_DIR / "ep06" / "scene_4.mp4", build_ep06_scene4),
    ]
    for path, builder in jobs:
        print(f"Building {path.relative_to(REPO_ROOT)}...")
        builder(path)
        size_kb = path.stat().st_size // 1024
        print(f"  -> {size_kb} KB")
    print("All 12 Week 2 animated scene clips generated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
