#!/usr/bin/env python3
"""Render full 1920x1080 16:9 Long-Form MP4 videos for Start Smaller Studio (LF01 & LF02).

Uses Pillow beat-boards precisely timed to the verified SRT/chapter timestamps in
`start_smaller_studio/longform_audio/`, then assembles them via ffmpeg concat +
smooth animated top amber progress bar + broadcast audio mix.

Run with:
    /home/antigravity/.venv-sss-render/bin/python start_smaller_studio/render_longform_video.py --target all
"""

from __future__ import annotations

import argparse
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

KIT_DIR = Path(__file__).resolve().parent
REPO_ROOT = KIT_DIR.parent
AUDIO_DIR = KIT_DIR / "longform_audio"
SCENES_DIR = KIT_DIR / "scenes"
RENDERS_DIR = KIT_DIR / "renders"

FONT_BOLD = str(REPO_ROOT / "resource" / "fonts" / "BeVietnamPro-Bold.ttf")
FONT_MED = str(REPO_ROOT / "resource" / "fonts" / "BeVietnamPro-Medium.ttf")

W, H = 1920, 1080
FPS = 30

# Brand Palette
BG_NAVY = (15, 30, 37)       # #0F1E25
CARD_BG = (22, 42, 51)       # #162A33
CARD_DARK = (17, 34, 42)     # #11222A
CARD_LIGHT = (246, 248, 249) # Clean doc canvas tint
DOC_TEXT = (24, 38, 46)
DOC_MUTED = (96, 118, 130)
BORDER = (43, 70, 84)        # #2B4654
AMBER = (230, 159, 69)       # #E69F45
AMBER_DARK = (54, 38, 18)
WHITE = (255, 255, 255)      # #FFFFFF
MUTED = (159, 179, 189)      # #9FB3BD
CORAL = (217, 75, 67)        # #D94B43
CORAL_DARK = (54, 22, 24)
SAGE = (103, 184, 148)

LF01_DURATION = 346.920
LF02_DURATION = 213.168

LF01_CHAPTERS = [
    (0.0, "Scoreboard"),
    (52.0, "5-Sec Rule"),
    (100.0, "Eat the Frog"),
    (151.0, "Pomodoro"),
    (198.0, "Desk Reset"),
    (247.0, "60-Sec Start"),
    (315.0, "Run Tomorrow"),
]

LF02_CHAPTERS = [
    (0.0, "Blank Cursor"),
    (34.0, "Min 1: Rename"),
    (74.0, "Min 2: Headings"),
    (114.0, "Min 3-4: Sprint"),
    (154.0, "Min 5: Polish"),
    (179.0, "Before / After"),
]


@dataclass(frozen=True)
class Beat:
    start: float
    chapter_idx: int
    chapter_label: str
    renderer: Callable[[], Image.Image]


def fnt_bold(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD, size)


def fnt_med(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_MED, size)


def apply_glow(img: Image.Image, glow_fn: Callable[[ImageDraw.ImageDraw], None], blur: int = 28) -> Image.Image:
    """Safely composite a blurred glow while keeping the returned image in RGB mode."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow_fn(ImageDraw.Draw(layer, "RGBA"))
    return Image.alpha_composite(img.convert("RGBA"), layer.filter(ImageFilter.GaussianBlur(blur))).convert("RGB")


def draw_check(draw: ImageDraw.ImageDraw, cx: int, cy: int, s: float, color: tuple[int, int, int], width: int = 8) -> None:
    pts = [
        (cx - 0.56 * s, cy + 0.04 * s),
        (cx - 0.14 * s, cy + 0.48 * s),
        (cx + 0.62 * s, cy - 0.44 * s),
    ]
    draw.line(pts, fill=color, width=width, joint="curve")


def draw_cross(draw: ImageDraw.ImageDraw, cx: int, cy: int, s: float, color: tuple[int, int, int], width: int = 8) -> None:
    draw.line([(cx - s, cy - s), (cx + s, cy + s)], fill=color, width=width)
    draw.line([(cx + s, cy - s), (cx - s, cy + s)], fill=color, width=width)


def draw_window_dots(draw: ImageDraw.ImageDraw, x: int, y: int) -> None:
    for i, col in enumerate((CORAL, AMBER, (90, 128, 140))):
        draw.ellipse([x + i * 24, y, x + i * 24 + 13, y + 13], fill=col)


def text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> tuple[int, int]:
    bb = draw.textbbox((0, 0), text, font=font)
    return bb[2] - bb[0], bb[3] - bb[1]


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int],
) -> None:
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), text, font=font, fill=fill)


def draw_pill(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    bg: tuple[int, int, int, int],
    fg: tuple[int, int, int],
    outline: tuple[int, int, int, int] | None = None,
    pad_x: int = 28,
    pad_y: int = 12,
    radius: int = 18,
    outline_width: int = 2,
) -> tuple[int, int, int, int]:
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x0, y0 = cx - tw // 2 - pad_x, cy - th // 2 - pad_y
    x1, y1 = cx + tw // 2 + pad_x, cy + th // 2 + pad_y
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=bg, outline=outline, width=outline_width if outline else 0)
    draw.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), text, font=font, fill=fg)
    return (x0, y0, x1, y1)


def wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    cur = words[0]
    for word in words[1:]:
        cand = f"{cur} {word}"
        w, _ = text_size(draw, cand, font)
        if w <= max_w:
            cur = cand
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


def draw_wrapped_text(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_w: int,
    fill: tuple[int, int, int],
    line_gap: int = 10,
    align: str = "left",
) -> int:
    """Draw wrapped text and return final bottom y coordinate."""
    lines = wrap_lines(draw, text, font, max_w)
    cur_y = y
    for line in lines:
        bb = draw.textbbox((0, 0), line, font=font)
        lw, lh = bb[2] - bb[0], bb[3] - bb[1]
        if align == "center":
            lx = x + (max_w - lw) // 2 - bb[0]
        elif align == "right":
            lx = x + max_w - lw - bb[0]
        else:
            lx = x - bb[0]
        draw.text((lx, cur_y - bb[1]), line, font=font, fill=fill)
        cur_y += lh + line_gap
    return cur_y


def load_cover_photo(path: Path, darken: float = 0.28) -> Image.Image:
    src = Image.open(path).convert("RGB")
    sw, sh = src.size
    scale = max(W / sw, H / sh)
    nw, nh = int(sw * scale) + 1, int(sh * scale) + 1
    resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - W) // 2
    top = (nh - H) // 2
    cropped = resized.crop((left, top, left + W, top + H))
    cropped = ImageEnhance.Brightness(cropped).enhance(darken)
    cropped = ImageEnhance.Contrast(cropped).enhance(1.06)
    return cropped


def make_base_frame(
    chapter_idx: int,
    chapter_label: str,
    chapters: list[tuple[float, str]],
    glow_center: tuple[int, int] = (960, 480),
    glow_color: tuple[int, int, int] = AMBER,
    glow_alpha: int = 34,
    photo_bg: Path | None = None,
    photo_darken: float = 0.24,
) -> Image.Image:
    """Create consistent 1920x1080 RGB canvas with brand top bar & bottom chapter rail."""
    if photo_bg is not None and photo_bg.exists():
        img = load_cover_photo(photo_bg, darken=photo_darken)
        d = ImageDraw.Draw(img, "RGBA")
        d.rectangle([0, 0, W, H], fill=(*BG_NAVY, 165))
    else:
        img = Image.new("RGB", (W, H), BG_NAVY)
        d = ImageDraw.Draw(img, "RGBA")
        for gx in range(80, W, 120):
            d.line([(gx, 0), (gx, H)], fill=(*BORDER, 54), width=1)
        for gy in range(80, H, 120):
            d.line([(0, gy), (W, gy)], fill=(*BORDER, 54), width=1)

    img = apply_glow(
        img,
        lambda gd: gd.ellipse(
            [glow_center[0] - 540, glow_center[1] - 320, glow_center[0] + 540, glow_center[1] + 320],
            fill=(*glow_color, glow_alpha),
        ),
        blur=120,
    )
    d = ImageDraw.Draw(img, "RGBA")

    # Top reserved strip for ffmpeg animated amber progress bar (y=0..8)
    d.rectangle([0, 0, W, 8], fill=(*BORDER, 130))

    # Header bar (y=20..84)
    d.rectangle([0, 8, W, 88], fill=(*BG_NAVY, 210))
    d.line([(0, 88), (W, 88)], fill=(*BORDER, 130), width=1)

    # 3-bar amber brand mark
    bx, by = 64, 62
    d.rounded_rectangle([bx, by - 14, bx + 8, by], radius=2, fill=AMBER)
    d.rounded_rectangle([bx + 13, by - 24, bx + 21, by], radius=2, fill=AMBER)
    d.rounded_rectangle([bx + 26, by - 34, bx + 34, by], radius=2, fill=AMBER)
    d.text((bx + 50, 35), "START SMALLER STUDIO", font=fnt_bold(24), fill=WHITE)

    total_ch = len(chapters)
    badge_text = f"CH {chapter_idx + 1}/{total_ch}  |  {chapter_label.upper()}"
    f_badge = fnt_bold(19)
    bw, _ = text_size(d, badge_text, f_badge)
    draw_pill(
        d,
        W - 64 - bw // 2 - 24,
        48,
        badge_text,
        f_badge,
        bg=(*CARD_BG, 235),
        fg=AMBER,
        outline=(*AMBER, 160),
        pad_x=24,
        pad_y=10,
        radius=16,
    )

    # Bottom chapter rail (y=986..1046)
    d.rectangle([0, 976, W, H], fill=(*BG_NAVY, 230))
    d.line([(0, 976), (W, 976)], fill=(*BORDER, 120), width=1)
    margin = 64
    gap = 12
    usable_w = W - margin * 2 - gap * (total_ch - 1)
    seg_w = usable_w / total_ch
    f_rail = fnt_med(17)
    f_rail_b = fnt_bold(17)
    for i, (_, name) in enumerate(chapters):
        x0 = int(margin + i * (seg_w + gap))
        x1 = int(x0 + seg_w)
        if i < chapter_idx:
            bar_col = (*AMBER, 185)
            txt_col = WHITE
            fnt = f_rail
        elif i == chapter_idx:
            bar_col = (*AMBER, 255)
            txt_col = AMBER
            fnt = f_rail_b
        else:
            bar_col = (*BORDER, 150)
            txt_col = MUTED
            fnt = f_rail
        d.rounded_rectangle([x0, 994, x1, 1002], radius=4, fill=bar_col)
        draw_centered_text(d, (x0 + x1) // 2, 1029, f"{i + 1}. {name}", fnt, txt_col)

    return img


# ---------------------------------------------------------------------------
# Shared Graphic Helpers (Scoreboard, Google Doc, End Screen)
# ---------------------------------------------------------------------------

SCOREBOARD_RULES = [
    ("1", "5-SEC RULE", "Good for movement,\nweak for thinking work"),
    ("2", "EAT THE FROG", "Too cold, triggers\nmorning avoidance"),
    ("3", "POMODORO", "Great for momentum,\nbad for starting"),
    ("4", "DESK RESET", "Fake-productive\nstall tactic"),
    ("5", "60-SEC START", "Worked 7/7 days\neven with zero energy"),
]


def render_scoreboard_stage(
    title: str,
    subtitle: str,
    verdicts: list[str | None],
    chapter_idx: int,
    chapter_label: str,
    footer_pill: str | None = None,
    footer_color: tuple[int, int, int] = AMBER,
) -> Image.Image:
    """Render the iconic 5-rule scoreboard matching thumb_only_1_worked.jpg."""
    has_winner = verdicts[4] == "win"
    img = make_base_frame(
        chapter_idx,
        chapter_label,
        LF01_CHAPTERS,
        glow_center=(1510 if has_winner else 960, 520),
        glow_color=AMBER if has_winner else CORAL if "x" in verdicts else AMBER,
        glow_alpha=52 if has_winner else 28,
    )
    if has_winner:
        # Extra warm highlight behind Card 5
        img = apply_glow(
            img,
            lambda gd: gd.rounded_rectangle([1470, 326, 1812, 810], radius=34, fill=(*AMBER, 105)),
            blur=36,
        )
    d = ImageDraw.Draw(img, "RGBA")

    draw_centered_text(d, W // 2, 178, title, fnt_bold(52), WHITE)
    draw_centered_text(d, W // 2, 240, subtitle, fnt_med(28), MUTED)

    margin = 104
    gap = 28
    card_w = (W - margin * 2 - gap * 4) // 5  # ~320px each
    y0, y1 = 326, 804
    f_num = fnt_bold(24)
    f_name = fnt_bold(28)
    f_note = fnt_med(21)

    for i, (num, name, note) in enumerate(SCOREBOARD_RULES):
        x0 = margin + i * (card_w + gap)
        x1 = x0 + card_w
        cx = (x0 + x1) // 2
        v = verdicts[i]

        if v == "x":
            fill = (*CARD_DARK, 240)
            outline = (*CORAL, 200)
            ow = 3
            name_col = MUTED
            num_bg = (*CORAL_DARK, 245)
            num_fg = CORAL
        elif v == "win":
            fill = (32, 54, 62, 250)
            outline = (*AMBER, 255)
            ow = 5
            name_col = WHITE
            num_bg = (*AMBER, 255)
            num_fg = BG_NAVY
        else:
            fill = (*CARD_BG, 240)
            outline = (*BORDER, 220)
            ow = 3
            name_col = WHITE
            num_bg = (*CARD_DARK, 245)
            num_fg = AMBER

        d.rounded_rectangle([x0, y0, x1, y1], radius=28, fill=fill, outline=outline, width=ow)
        draw_pill(d, cx, y0 + 54, f"RULE {num}", f_num, bg=num_bg, fg=num_fg, pad_x=22, pad_y=8, radius=14)
        draw_centered_text(d, cx, y0 + 132, name, f_name, name_col)

        # Verdict stamp circle
        scy = y0 + 270
        if v == "x":
            d.ellipse([cx - 64, scy - 64, cx + 64, scy + 64], fill=(*CORAL_DARK, 245), outline=(*CORAL, 240), width=4)
            draw_cross(d, cx, scy, 28, CORAL, width=10)
            draw_wrapped_text(d, x0 + 24, y0 + 368, note.replace("\n", " "), f_note, card_w - 48, MUTED, line_gap=8, align="center")
        elif v == "win":
            d.ellipse([cx - 68, scy - 68, cx + 68, scy + 68], fill=(*AMBER, 255))
            draw_check(d, cx, scy + 2, 42, BG_NAVY, width=12)
            draw_wrapped_text(d, x0 + 22, y0 + 368, note.replace("\n", " "), fnt_bold(22), card_w - 44, AMBER, line_gap=8, align="center")
        else:
            d.ellipse([cx - 58, scy - 58, cx + 58, scy + 58], fill=(*CARD_DARK, 220), outline=(*BORDER, 220), width=3)
            draw_centered_text(d, cx, scy, "?", fnt_bold(58), MUTED)
            draw_centered_text(d, cx, y0 + 394, "PENDING TEST", fnt_bold(19), BORDER)

    if footer_pill:
        pill_bg = (*AMBER_DARK, 245) if footer_color == AMBER else (*CORAL_DARK, 245)
        draw_pill(
            d,
            W // 2,
            888,
            footer_pill,
            fnt_bold(26),
            bg=pill_bg,
            fg=footer_color,
            outline=(*footer_color, 230),
            pad_x=38,
            pad_y=15,
            radius=20,
        )
    return img


def render_split_cards(
    chapter_idx: int,
    chapter_label: str,
    chapters: list[tuple[float, str]],
    headline: str,
    subhead: str,
    left_tag: str,
    left_title: str,
    left_lines: list[str],
    left_accent: tuple[int, int, int],
    left_icon: str,
    right_tag: str,
    right_title: str,
    right_lines: list[str],
    right_accent: tuple[int, int, int],
    right_icon: str,
    bottom_note: str | None = None,
) -> Image.Image:
    img = make_base_frame(chapter_idx, chapter_label, chapters, glow_center=(960, 500), glow_color=right_accent, glow_alpha=34)
    d = ImageDraw.Draw(img, "RGBA")

    draw_centered_text(d, W // 2, 168, headline, fnt_bold(50), WHITE)
    draw_centered_text(d, W // 2, 228, subhead, fnt_med(26), MUTED)

    specs = [
        (120, 926, left_tag, left_title, left_lines, left_accent, left_icon),
        (994, 1800, right_tag, right_title, right_lines, right_accent, right_icon),
    ]
    for x0, x1, tag, ttl, lines, acc, icon in specs:
        d.rounded_rectangle([x0, 294, x1, 792], radius=30, fill=(*CARD_BG, 245), outline=(*acc, 210), width=4)
        tag_bg = (*AMBER_DARK, 240) if acc == AMBER else (*CORAL_DARK, 240) if acc == CORAL else (*CARD_DARK, 240)
        draw_pill(d, x0 + 185, 356, tag, fnt_bold(20), bg=tag_bg, fg=acc, outline=(*acc, 180), pad_x=24, pad_y=9, radius=14)

        icx, icy = x1 - 82, 356
        d.ellipse([icx - 36, icy - 36, icx + 36, icy + 36], fill=tag_bg, outline=(*acc, 230), width=3)
        if icon == "check":
            draw_check(d, icx, icy + 1, 22, acc, width=7)
        elif icon == "cross":
            draw_cross(d, icx, icy, 15, acc, width=7)
        else:
            draw_centered_text(d, icx, icy, icon, fnt_bold(30), acc)

        draw_wrapped_text(d, x0 + 54, 424, ttl, fnt_bold(40), (x1 - x0) - 108, WHITE, line_gap=10)
        d.line([(x0 + 54, 520), (x1 - 54, 520)], fill=(*BORDER, 190), width=2)
        ly = 556
        for ln in lines:
            d.ellipse([x0 + 58, ly + 12, x0 + 70, ly + 24], fill=acc)
            ly = draw_wrapped_text(d, x0 + 90, ly, ln, fnt_med(27), (x1 - x0) - 144, WHITE, line_gap=10) + 18

    if bottom_note:
        draw_pill(
            d,
            W // 2,
            876,
            bottom_note,
            fnt_bold(26),
            bg=(*CARD_DARK, 245),
            fg=AMBER,
            outline=(*AMBER, 200),
            pad_x=38,
            pad_y=15,
            radius=20,
        )
    return img


def render_hero_card(
    chapter_idx: int,
    chapter_label: str,
    chapters: list[tuple[float, str]],
    eyebrow: str,
    headline: str,
    subtext: str,
    accent: tuple[int, int, int] = AMBER,
    chips: list[str] | None = None,
    photo_bg: Path | None = None,
) -> Image.Image:
    img = make_base_frame(
        chapter_idx,
        chapter_label,
        chapters,
        glow_center=(960, 510),
        glow_color=accent,
        glow_alpha=46,
        photo_bg=photo_bg,
        photo_darken=0.30,
    )
    d = ImageDraw.Draw(img, "RGBA")
    bg_pill = (*AMBER_DARK, 240) if accent == AMBER else (*CORAL_DARK, 240)
    draw_pill(d, W // 2, 260, eyebrow, fnt_bold(24), bg=bg_pill, fg=accent, outline=(*accent, 210), pad_x=32, pad_y=12, radius=18)

    y_after = draw_wrapped_text(d, 170, 346, headline, fnt_bold(68), W - 340, WHITE, line_gap=18, align="center")
    draw_wrapped_text(d, 260, y_after + 26, subtext, fnt_med(32), W - 520, MUTED, line_gap=14, align="center")

    if chips:
        f_chip = fnt_bold(24)
        widths = [text_size(d, c, f_chip)[0] + 56 for c in chips]
        gap = 24
        total_w = sum(widths) + gap * (len(chips) - 1)
        cur_x = (W - total_w) // 2
        for c, cw in zip(chips, widths):
            draw_pill(d, cur_x + cw // 2, 790, c, f_chip, bg=(*CARD_BG, 240), fg=WHITE, outline=(*accent, 180), pad_x=28, pad_y=15, radius=20)
            cur_x += cw + gap
    return img


def render_end_screen(
    chapter_idx: int,
    chapter_label: str,
    chapters: list[tuple[float, str]],
    next_label: str,
    next_title: str,
    next_sub: str,
) -> Image.Image:
    img = make_base_frame(chapter_idx, chapter_label, chapters, glow_center=(760, 500), glow_color=AMBER, glow_alpha=44)
    d = ImageDraw.Draw(img, "RGBA")

    draw_centered_text(d, W // 2, 182, "START SMALLER TODAY", fnt_bold(56), WHITE)
    draw_centered_text(d, W // 2, 246, "Open one file. Write one ugly line. Survive sixty seconds.", fnt_med(28), AMBER)

    # Left 16:9 YouTube End Screen slot
    vx0, vy0, vx1, vy1 = 190, 340, 1070, 835
    d.rounded_rectangle([vx0, vy0, vx1, vy1], radius=28, fill=(*CARD_BG, 245), outline=(*AMBER, 235), width=4)
    draw_pill(d, vx0 + 180, vy0 + 54, "WATCH NEXT", fnt_bold(22), bg=(*AMBER, 255), fg=BG_NAVY, pad_x=24, pad_y=9, radius=14)
    draw_wrapped_text(d, vx0 + 56, vy0 + 132, next_title, fnt_bold(42), (vx1 - vx0) - 112, WHITE, line_gap=12)
    draw_wrapped_text(d, vx0 + 56, vy0 + 320, next_sub, fnt_med(26), (vx1 - vx0) - 112, MUTED, line_gap=8)
    draw_pill(d, vx0 + 230, vy1 - 66, next_label, fnt_bold(20), bg=(*CARD_DARK, 245), fg=AMBER, outline=(*AMBER, 160), pad_x=22, pad_y=9, radius=12)

    # Right circular Subscribe End Screen slot
    scx, scy = 1460, 560
    d.ellipse([scx - 175, scy - 175, scx + 175, scy + 175], fill=(*CARD_BG, 245), outline=(*AMBER, 230), width=4)
    # Big 3-bar emblem
    d.rounded_rectangle([scx - 56, scy - 4, scx - 28, scy + 38], radius=6, fill=AMBER)
    d.rounded_rectangle([scx - 14, scy - 34, scx + 14, scy + 38], radius=6, fill=AMBER)
    d.rounded_rectangle([scx + 28, scy - 68, scx + 56, scy + 38], radius=6, fill=AMBER)
    draw_centered_text(d, scx, scy + 92, "SUBSCRIBE", fnt_bold(28), WHITE)
    draw_centered_text(d, scx, 790, "Weekly anti-procrastination resets", fnt_med(25), MUTED)
    return img


def render_google_doc_frame(
    chapter_idx: int,
    chapter_label: str,
    filename: str,
    timer_text: str,
    word_count: int,
    badge_text: str | None = None,
    badge_color: tuple[int, int, int] = AMBER,
    filename_mode: str = "normal",  # normal | danger | selected | renamed
    doc_blocks: list[tuple[str, str]] | None = None,  # (kind, text)
    show_cursor: bool = False,
    footer_pill: str | None = None,
    footer_color: tuple[int, int, int] = AMBER,
) -> Image.Image:
    """Render a crisp 16:9 dark-framed live Google Docs walkthrough mockup for LF02."""
    glow_col = CORAL if badge_color == CORAL or filename_mode == "danger" else AMBER
    img = make_base_frame(chapter_idx, chapter_label, LF02_CHAPTERS, glow_center=(960, 500), glow_color=glow_col, glow_alpha=34)
    if filename_mode == "renamed":
        img = apply_glow(
            img,
            lambda gd: gd.rounded_rectangle([240, 146, 700, 212], radius=16, fill=(*AMBER, 120)),
            blur=24,
        )
    d = ImageDraw.Draw(img, "RGBA")

    wx0, wy0, wx1, wy1 = 160, 126, 1760, 868
    # Outer app window chrome
    d.rounded_rectangle([wx0, wy0, wx1, wy1], radius=26, fill=(*CARD_BG, 248), outline=(*BORDER, 255), width=3)
    draw_window_dots(d, wx0 + 28, wy0 + 36)

    # Filename bar
    fx0, fy0 = wx0 + 114, wy0 + 19
    f_file = fnt_bold(26)
    fw, _ = text_size(d, filename, f_file)
    fx1, fy1 = fx0 + fw + 46, fy0 + 48
    if filename_mode == "danger":
        d.rounded_rectangle([fx0, fy0, fx1, fy1], radius=12, fill=(*CORAL_DARK, 245), outline=(*CORAL, 240), width=3)
        fcol = CORAL
    elif filename_mode == "selected":
        d.rounded_rectangle([fx0, fy0, fx1, fy1], radius=12, fill=(65, 110, 145, 220), outline=(*WHITE, 230), width=3)
        fcol = WHITE
    elif filename_mode == "renamed":
        d.rounded_rectangle([fx0, fy0, fx1, fy1], radius=12, fill=(*AMBER_DARK, 255), outline=(*AMBER, 255), width=4)
        fcol = AMBER
    else:
        d.rounded_rectangle([fx0, fy0, fx1, fy1], radius=12, fill=(*CARD_DARK, 245), outline=(*BORDER, 210), width=2)
        fcol = WHITE
    d.text((fx0 + 22, fy0 + 8), filename, font=f_file, fill=fcol)

    # Right toolbar indicators: optional badge + timer + word count
    rx = wx1 - 30
    wc_txt = f"{word_count} WORDS"
    f_meta = fnt_bold(21)
    wc_w, _ = text_size(d, wc_txt, f_meta)
    draw_pill(
        d, rx - wc_w // 2 - 22, wy0 + 43, wc_txt, f_meta,
        bg=(*CARD_DARK, 245), fg=AMBER if word_count > 0 else MUTED, outline=(*(AMBER if word_count > 0 else BORDER), 185),
        pad_x=22, pad_y=9, radius=14,
    )
    rx -= wc_w + 58

    tm_w, _ = text_size(d, timer_text, f_meta)
    draw_pill(
        d, rx - tm_w // 2 - 22, wy0 + 43, timer_text, f_meta,
        bg=(*CARD_DARK, 245), fg=WHITE, outline=(*BORDER, 220),
        pad_x=22, pad_y=9, radius=14,
    )
    rx -= tm_w + 58

    if badge_text:
        bd_w, _ = text_size(d, badge_text, f_meta)
        bd_bg = (*CORAL_DARK, 250) if badge_color == CORAL else (*AMBER_DARK, 250)
        draw_pill(
            d, rx - bd_w // 2 - 24, wy0 + 43, badge_text, f_meta,
            bg=bd_bg, fg=badge_color, outline=(*badge_color, 235),
            pad_x=24, pad_y=9, radius=14,
        )

    # Subtle toolbar separator
    d.line([(wx0, wy0 + 84), (wx1, wy0 + 84)], fill=(*BORDER, 220), width=2)

    # White document paper inside window
    px0, py0, px1, py1 = wx0 + 80, wy0 + 114, wx1 - 80, wy1 - 36
    d.rounded_rectangle([px0, py0, px1, py1], radius=16, fill=CARD_LIGHT, outline=(218, 226, 231, 255), width=2)

    cur_y = py0 + 52
    inner_x = px0 + 86
    inner_w = (px1 - px0) - 172

    if not doc_blocks:
        if show_cursor:
            d.rectangle([inner_x, cur_y, inner_x + 6, cur_y + 52], fill=DOC_TEXT)
            d.text((inner_x + 28, cur_y + 8), "Start typing...", font=fnt_med(30), fill=(155, 170, 178))
    else:
        for kind, text in doc_blocks:
            if kind == "h":
                cur_y = draw_wrapped_text(d, inner_x, cur_y, text, fnt_bold(32), inner_w, DOC_TEXT, line_gap=6)
                cur_y += 10
            elif kind == "p":
                cur_y = draw_wrapped_text(d, inner_x, cur_y, text, fnt_med(25), inner_w, (48, 66, 76), line_gap=8)
                cur_y += 22
            elif kind == "p_typo":
                # Draw text with a crisp coral highlight tag on messy lines
                cur_y = draw_wrapped_text(d, inner_x, cur_y, text, fnt_med(25), inner_w, (88, 38, 36), line_gap=8)
                cur_y += 22
            elif kind == "strike":
                y_end = draw_wrapped_text(d, inner_x, cur_y, text, fnt_med(24), inner_w, (140, 152, 160), line_gap=8)
                d.line([(inner_x, (cur_y + y_end) // 2 - 4), (inner_x + min(inner_w, 720), (cur_y + y_end) // 2 - 4)], fill=CORAL, width=4)
                cur_y = y_end + 18
            elif kind == "blank_slot":
                d.rounded_rectangle([inner_x, cur_y, inner_x + 560, cur_y + 22], radius=8, fill=(224, 232, 236))
                cur_y += 46
            elif kind == "tag":
                draw_pill(d, inner_x + 150, cur_y + 18, text, fnt_bold(20), bg=(255, 240, 214, 255), fg=(170, 95, 16), outline=(*AMBER, 255), pad_x=18, pad_y=7, radius=10)
                cur_y += 56
        if show_cursor and cur_y < py1 - 60:
            d.rectangle([inner_x, cur_y, inner_x + 5, cur_y + 38], fill=AMBER)

    if footer_pill:
        bg_pill = (*AMBER_DARK, 245) if footer_color == AMBER else (*CORAL_DARK, 245)
        draw_pill(
            d,
            W // 2,
            920,
            footer_pill,
            fnt_bold(25),
            bg=bg_pill,
            fg=footer_color,
            outline=(*footer_color, 230),
            pad_x=36,
            pad_y=13,
            radius=18,
        )
    return img


# ---------------------------------------------------------------------------
# LF01 Storyboard (29 Beats — exact sync to lf01_captions.srt & 346.92s)
# ---------------------------------------------------------------------------

def build_lf01_beats() -> list[Beat]:
    ep01_bg = SCENES_DIR / "ep01" / "scene_1.jpg"
    ep02_bg = SCENES_DIR / "ep02" / "scene_1.jpg"
    ep03_bg = SCENES_DIR / "ep03" / "scene_1.jpg"

    def b_list_cards(ch_idx: int, ch_lbl: str, headline: str, sub: str, items: list[tuple[str, str]], accent: tuple[int, int, int], footer: str | None = None) -> Image.Image:
        img = make_base_frame(ch_idx, ch_lbl, LF01_CHAPTERS, glow_center=(960, 520), glow_color=accent, glow_alpha=36)
        d = ImageDraw.Draw(img, "RGBA")
        draw_centered_text(d, W // 2, 168, headline, fnt_bold(50), WHITE)
        draw_centered_text(d, W // 2, 230, sub, fnt_med(26), MUTED)
        cols = len(items)
        margin = 110
        gap = 28
        cw = (W - margin * 2 - gap * (cols - 1)) // cols
        for i, (tag, body) in enumerate(items):
            x0 = margin + i * (cw + gap)
            x1 = x0 + cw
            d.rounded_rectangle([x0, 326, x1, 760], radius=28, fill=(*CARD_BG, 245), outline=(*accent, 195), width=3)
            draw_pill(d, (x0 + x1) // 2, 404, tag, fnt_bold(24), bg=(*CARD_DARK, 245), fg=accent, outline=(*accent, 190), pad_x=24, pad_y=10, radius=14)
            draw_wrapped_text(d, x0 + 34, 492, body, fnt_bold(31), cw - 68, WHITE, line_gap=12, align="center")
        if footer:
            draw_pill(d, W // 2, 858, footer, fnt_bold(26), bg=(*CARD_DARK, 245), fg=accent, outline=(*accent, 210), pad_x=36, pad_y=14, radius=18)
        return img

    def b_countdown() -> Image.Image:
        img = make_base_frame(1, "5-Sec Rule", LF01_CHAPTERS, glow_center=(960, 500), glow_color=AMBER, glow_alpha=42)
        d = ImageDraw.Draw(img, "RGBA")
        draw_centered_text(d, W // 2, 180, "THE 5-SECOND COUNTDOWN", fnt_bold(50), WHITE)
        draw_centered_text(d, W // 2, 240, "Move before your brain invents an excuse", fnt_med(27), MUTED)
        nums = ["5", "4", "3", "2", "1"]
        start_x = 340
        step = 310
        for i, n in enumerate(nums):
            cx = start_x + i * step
            cy = 500
            active = i == 4
            r = 104 if active else 86
            if active:
                img = apply_glow(img, lambda gd, cx=cx, cy=cy, r=r: gd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*AMBER, 130)), blur=26)
                d = ImageDraw.Draw(img, "RGBA")
            d.ellipse(
                [cx - r, cy - r, cx + r, cy + r],
                fill=(*AMBER, 255) if active else (*CARD_BG, 245),
                outline=(*AMBER, 255) if active else (*BORDER, 230),
                width=4,
            )
            draw_centered_text(d, cx, cy, n, fnt_bold(82 if active else 68), BG_NAVY if active else WHITE)
            if i < 4:
                d.line([(cx + r + 14, cy), (cx + step - r - 14, cy)], fill=(*AMBER, 170), width=5)
        draw_pill(d, W // 2, 740, "PHYSICALLY MOVE BEFORE EXCUSES", fnt_bold(30), bg=(*AMBER_DARK, 245), fg=AMBER, outline=(*AMBER, 220), pad_x=42, pad_y=18, radius=22)
        draw_centered_text(d, W // 2, 845, "Tested on Day 1: chair, water, closing a tab -> worked immediately", fnt_med(26), MUTED)
        return img

    def b_timeline() -> Image.Image:
        img = make_base_frame(2, "Eat the Frog", LF01_CHAPTERS, glow_center=(960, 520), glow_color=CORAL, glow_alpha=38)
        d = ImageDraw.Draw(img, "RGBA")
        draw_centered_text(d, W // 2, 168, "DAY 2 MORNING STANDOFF", fnt_bold(50), WHITE)
        draw_centered_text(d, W // 2, 228, "Staring straight at the scariest task right out of bed", fnt_med(26), MUTED)
        d.line([(170, 510), (1750, 510)], fill=(*CORAL, 190), width=6)
        events = [
            ("08:30", "Open laptop", "Heaviest task\nright in front"),
            ("09:05", "Coffee #2", "\"Just need one\nmore warm-up\""),
            ("09:40", "Check Slack", "Easy distractions\nwin instantly"),
            ("10:25", "One article", "20 min turned\ninto 45 min"),
            ("11:15", "0 FROGS", "0 small tasks\nfinished either"),
        ]
        xs = [230, 595, 960, 1325, 1690]
        for i, ((tm, lbl, desc), cx) in enumerate(zip(events, xs)):
            last = i == 4
            col = CORAL if last else AMBER if i == 0 else BORDER
            d.ellipse([cx - 24, 510 - 24, cx + 24, 510 + 24], fill=(*CORAL, 255) if last else (*CARD_BG, 255), outline=(*col, 255), width=5)
            draw_pill(d, cx, 422, tm, fnt_bold(26), bg=(*CORAL_DARK, 245) if last else (*CARD_DARK, 245), fg=CORAL if last else WHITE, outline=(*col, 220), pad_x=22, pad_y=10, radius=14)
            d.rounded_rectangle([cx - 148, 566, cx + 148, 748], radius=22, fill=(*CORAL_DARK, 240) if last else (*CARD_BG, 245), outline=(*col, 210), width=3)
            draw_centered_text(d, cx, 620, lbl, fnt_bold(30), CORAL if last else WHITE)
            draw_wrapped_text(d, cx - 126, 660, desc.replace("\n", " "), fnt_med(21), 252, MUTED if not last else WHITE, line_gap=6, align="center")
        draw_pill(d, W // 2, 854, "2 HOURS 45 MIN LOST TO AVOIDANCE", fnt_bold(28), bg=(*CORAL_DARK, 245), fg=CORAL, outline=(*CORAL, 230), pad_x=40, pad_y=14, radius=18)
        return img

    def b_pomodoro_intro() -> Image.Image:
        img = make_base_frame(3, "Pomodoro", LF01_CHAPTERS, glow_center=(580, 520), glow_color=AMBER, glow_alpha=38)
        d = ImageDraw.Draw(img, "RGBA")
        # Giant minimalist timer ring on left
        cx, cy, r = 580, 525, 220
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*CARD_BG, 245), outline=(*BORDER, 220), width=20)
        d.arc([cx - r, cy - r, cx + r, cy + r], start=-90, end=210, fill=AMBER, width=20)
        draw_centered_text(d, cx, cy - 16, "25:00", fnt_bold(92), WHITE)
        draw_centered_text(d, cx, cy + 72, "THEN 5 MIN BREAK", fnt_bold(22), AMBER)

        # Right side callout
        rx = 940
        draw_pill(d, rx + 145, 340, "RULE 3 OF 5", fnt_bold(22), bg=(*AMBER_DARK, 245), fg=AMBER, outline=(*AMBER, 200), pad_x=26, pad_y=10, radius=14)
        draw_wrapped_text(d, rx, 410, "The Classic\nPomodoro 25/5", fnt_bold(62), 820, WHITE, line_gap=14)
        draw_wrapped_text(
            d, rx, 595,
            "Honestly, I expected this rule to win. Once I was already typing inside a draft, 25 minutes felt sharp and protective.",
            fnt_med(30), 790, MUTED, line_gap=14,
        )
        draw_pill(d, rx + 250, 775, "TEST QUESTION: DOES IT START?", fnt_bold(24), bg=(*CARD_DARK, 245), fg=WHITE, outline=(*BORDER, 220), pad_x=28, pad_y=13, radius=16)
        return img

    def b_tuesday_case() -> Image.Image:
        img = make_base_frame(5, "60-Sec Start", LF01_CHAPTERS, glow_center=(960, 500), glow_color=AMBER, glow_alpha=44)
        d = ImageDraw.Draw(img, "RGBA")
        draw_centered_text(d, W // 2, 168, "TUESDAY CASE STUDY: OVERDUE SUMMARY", fnt_bold(46), WHITE)
        draw_centered_text(d, W // 2, 226, "Tired, distracted, zero motivation left", fnt_med(26), MUTED)

        # Quote card (typed ugly line)
        d.rounded_rectangle([200, 296, 1720, 470], radius=28, fill=(*CARD_BG, 245), outline=(*AMBER, 235), width=4)
        draw_pill(d, 382, 348, "THE UGLY FIRST LINE", fnt_bold(20), bg=(*AMBER_DARK, 245), fg=AMBER, outline=(*AMBER, 200), pad_x=22, pad_y=8, radius=12)
        draw_centered_text(d, W // 2, 408, "\"This project slipped by four days and here is why.\"", fnt_bold(40), WHITE)

        # Flow stats row
        stats = [
            ("00:00", "HIT START", "Gave permission to\nstop at sixty seconds", BORDER, WHITE),
            ("00:45", "WALL COLLAPSED", "Brain stopped judging\nand started fixing", AMBER, AMBER),
            ("22:00", "REAL FLOW", "Kept going straight\nwithout touching phone", AMBER, WHITE),
        ]
        xs = [200, 730, 1260]
        for (big, tag, desc, acc, col), sx in zip(stats, xs):
            d.rounded_rectangle([sx, 540, sx + 460, 816], radius=26, fill=(*CARD_BG, 245), outline=(*acc, 230), width=4 if acc == AMBER else 3)
            draw_centered_text(d, sx + 230, 620, big, fnt_bold(76), col)
            draw_centered_text(d, sx + 230, 694, tag, fnt_bold(24), AMBER if acc == AMBER else MUTED)
            draw_wrapped_text(d, sx + 40, 728, desc.replace("\n", " "), fnt_med(22), 380, MUTED, line_gap=6, align="center")
        draw_pill(d, W // 2, 886, "FROM STUCK TO 22 MINUTES OF UNINTERRUPTED WORK", fnt_bold(24), bg=(*AMBER_DARK, 245), fg=AMBER, outline=(*AMBER, 220), pad_x=36, pad_y=12, radius=18)
        return img

    def b_7day_score() -> Image.Image:
        img = make_base_frame(5, "60-Sec Start", LF01_CHAPTERS, glow_center=(960, 500), glow_color=AMBER, glow_alpha=44)
        d = ImageDraw.Draw(img, "RGBA")
        draw_centered_text(d, W // 2, 168, "THE REAL 7-DAY RESULT", fnt_bold(52), WHITE)
        draw_centered_text(d, W // 2, 230, "Zero heroics. Zero guilt. Moved forward every single morning.", fnt_med(27), MUTED)

        # Big bar visual
        bx0, by0, bx1, by1 = 220, 340, 1700, 444
        split_x = bx0 + int((bx1 - bx0) * (5 / 7))
        d.rounded_rectangle([bx0, by0, bx1, by1], radius=26, fill=(*CARD_DARK, 245), outline=(*BORDER, 220), width=3)
        d.rounded_rectangle([bx0, by0, split_x, by1], radius=26, fill=(*AMBER, 255))
        draw_centered_text(d, (bx0 + split_x) // 2, (by0 + by1) // 2, "5 / 7 DAYS  -  KEPT WORKING PAST THE CHIME", fnt_bold(30), BG_NAVY)
        draw_centered_text(d, (split_x + bx1) // 2, (by0 + by1) // 2, "2 / 7 DAYS  -  60s", fnt_bold(28), WHITE)

        # Two explanation cards
        d.rounded_rectangle([220, 504, 930, 816], radius=28, fill=(*CARD_BG, 245), outline=(*AMBER, 230), width=4)
        draw_centered_text(d, 575, 576, "5 OUT OF 7 DAYS", fnt_bold(36), AMBER)
        draw_wrapped_text(d, 276, 634, "Once minute one passed, resistance faded and I naturally kept building for 15-25 minutes.", fnt_med(27), 598, WHITE, line_gap=12, align="center")

        d.rounded_rectangle([990, 504, 1700, 816], radius=28, fill=(*CARD_BG, 245), outline=(*BORDER, 230), width=3)
        draw_centered_text(d, 1345, 576, "2 OUT OF 7 DAYS", fnt_bold(36), WHITE)
        draw_wrapped_text(d, 1046, 634, "Felt awful, stopped honestly at 60 seconds, and STILL moved further ahead than zero.", fnt_med(27), 598, MUTED, line_gap=12, align="center")

        draw_pill(d, W // 2, 882, "SHRINK THE DOORWAY UNTIL YOU CAN WALK THROUGH ON YOUR WORST DAY", fnt_bold(23), bg=(*AMBER_DARK, 245), fg=AMBER, outline=(*AMBER, 210), pad_x=34, pad_y=12, radius=18)
        return img

    return [
        # Ch 1: The 7-Day Scoreboard Setup (00:00 -> 00:52)
        Beat(0.00, 0, "Scoreboard", lambda: render_scoreboard_stage(
            "5 RULES  |  7 DAYS  |  REAL TASKS",
            "I stopped bookmarking advice and tested every rule honestly",
            [None, None, None, None, None], 0, "Scoreboard",
            footer_pill="ONLY 1 WORKED EVERY SINGLE MORNING", footer_color=AMBER,
        )),
        Beat(7.58, 0, "Scoreboard", lambda: b_list_cards(
            0, "Scoreboard", "THE 5 POPULAR RULES TESTED",
            "Every productivity channel repeats these exact five rules",
            [("RULE 1", "5-Second\nCountdown"), ("RULE 2", "Eat the\nFrog First"), ("RULE 3", "Pomodoro\n25 / 5"), ("RULE 4", "Full Desk\n& App Reset"), ("RULE 5", "60-Second\nUgly Start")],
            AMBER,
        )),
        Beat(16.27, 0, "Scoreboard", lambda: b_list_cards(
            0, "Scoreboard", "NO EASY DEMOS — ONLY REAL AVOIDED WORK",
            "Tested for 7 straight days on tasks I actually wanted to dodge",
            [("TASK A", "Boring Client\nUpdates"), ("TASK B", "Messy Blank\nOutlines"), ("TASK C", "Overdue\nTaxes"), ("TASK D", "2-Week Late\nEmails")],
            AMBER, footer="ZERO HYPOTHETICALS — REAL FRICTION",
        )),
        Beat(28.83, 0, "Scoreboard", lambda: render_hero_card(
            0, "Scoreboard", LF01_CHAPTERS,
            "THE ONE BRUTAL METRIC",
            "\"Did it get my hands moving\nwhen my brain wanted to quit?\"",
            "Not how inspiring it sounded. Not how pretty the desk looked.",
            accent=AMBER, chips=["HANDS MOVING", "MINUTE ZERO", "NO EXCUSES"],
        )),
        Beat(36.83, 0, "Scoreboard", lambda: b_list_cards(
            0, "Scoreboard", "WHAT HAPPENED OVER 7 DAYS",
            "Here is the honest preview before we stamp the board",
            [("1 RULE", "Collapsed completely\nby Day 3"), ("1 RULE", "Actually made\nprocrastination worse"), ("ONLY 1", "Worked 7/7 days\neven tired & unmotivated")],
            AMBER, footer="HERE IS THE HONEST SCOREBOARD",
        )),

        # Ch 2: Rule 1 — 5-Second Countdown (00:52 -> 01:40)
        Beat(52.00, 1, "5-Sec Rule", lambda: render_hero_card(
            1, "5-Sec Rule", LF01_CHAPTERS,
            "RULE 1 OF 5",
            "The 5-Second Countdown",
            "Count 5-4-3-2-1 the moment you hesitate, and move before excuses win.",
            accent=AMBER, photo_bg=ep03_bg,
        )),
        Beat(58.00, 1, "5-Sec Rule", b_countdown),
        Beat(64.98, 1, "5-Sec Rule", lambda: render_split_cards(
            1, "5-Sec Rule", LF01_CHAPTERS,
            "PHYSICAL MOTION  vs  THINKING WORK",
            "Countdown rules treat two totally different problems as one",
            "WORKED", "Physical Tasks",
            ["Stand up from the couch", "Walk to grab a glass of water", "Close a noisy browser tab"],
            AMBER, "check",
            "FAILED", "Blank-Page Thinking",
            ["Opening a vague writing task", "Figuring out sentence number one", "High-friction creative decisions"],
            CORAL, "cross",
            bottom_note="PHYSICAL OBEYS COUNTDOWNS  |  THINKING NEEDS CLARITY",
        )),
        Beat(80.47, 1, "5-Sec Rule", lambda: render_hero_card(
            1, "5-Sec Rule", LF01_CHAPTERS,
            "THE FREEZE MOMENT",
            "Hit 1. Sat Down. Still Froze.",
            "Standing up is easy. Knowing what the first messy sentence should be is hard.\nThe countdown gets your body to the desk — not your mind into the work.",
            accent=CORAL, chips=["BODY AT DESK", "MIND STILL FROZEN", "RULE 1 = RED X"],
        )),
        Beat(93.90, 1, "5-Sec Rule", lambda: render_scoreboard_stage(
            "SCOREBOARD UPDATE  |  RULE 1",
            "Keep it for getting off the couch — not for curing a blank page",
            ["x", None, None, None, None], 1, "5-Sec Rule",
            footer_pill="RULE 1 STAMPED X  -  WEAK FOR THINKING WORK", footer_color=CORAL,
        )),

        # Ch 3: Rule 2 — Eat the Frog (01:40 -> 02:31)
        Beat(100.00, 2, "Eat the Frog", lambda: render_hero_card(
            2, "Eat the Frog", LF01_CHAPTERS,
            "RULE 2 OF 5",
            "Eat the Frog First",
            "Tackle the biggest, scariest task on your list first thing in the morning.",
            accent=AMBER, chips=["SOUNDS HEROIC", "DAY 2 TEST"],
        )),
        Beat(111.77, 2, "Eat the Frog", b_timeline),
        Beat(134.62, 2, "Eat the Frog", lambda: render_hero_card(
            2, "Eat the Frog", LF01_CHAPTERS,
            "THE HIDDEN TRAP",
            "Cold Brain + Hardest Wall\n= Instant Avoidance",
            "Forcing an un-warmed-up mind to climb a cliff right out of bed doesn't build discipline — it triggers escape.",
            accent=CORAL, chips=["WARM UP FIRST", "DON'T DEMAND PEAK AT 8 AM"],
        )),
        Beat(146.70, 2, "Eat the Frog", lambda: render_scoreboard_stage(
            "SCOREBOARD UPDATE  |  RULE 2",
            "Warm up the engine before demanding peak output",
            ["x", "x", None, None, None], 2, "Eat the Frog",
            footer_pill="RULE 2 STAMPED X  -  TRIGGERS MORNING AVOIDANCE", footer_color=CORAL,
        )),

        # Ch 4: Rule 3 — Pomodoro 25/5 (02:31 -> 03:18)
        Beat(151.00, 3, "Pomodoro", b_pomodoro_intro),
        Beat(162.85, 3, "Pomodoro", lambda: render_split_cards(
            3, "Pomodoro", LF01_CHAPTERS,
            "STAYING TOOL  vs  STARTING TOOL",
            "Pomodoro shines in the middle — and fails at minute zero",
            "GREAT WHEN MOVING", "Staying in Flow",
            ["Sharp 25-minute container", "Protects against random checks", "Clean built-in recovery break"],
            AMBER, "check",
            "FAILS AT ZERO", "Starting Cold",
            ["25 locked-in min feels heavy", "Like signing an unwanted contract", "High resistance blocks hitting Start"],
            CORAL, "cross",
            bottom_note="MOMENTUM IS EASY  |  MINUTE ZERO IS THE REAL ENEMY",
        )),
        Beat(174.87, 3, "Pomodoro", lambda: render_hero_card(
            3, "Pomodoro", LF01_CHAPTERS,
            "THE CONTRACT TRAP",
            "Stared at the Start Button\nfor 10 Straight Minutes",
            "Twice this week, I froze right in front of the timer because clicking Start meant 25 uninterrupted minutes of friction.",
            accent=CORAL, chips=["25 MIN = TOO HEAVY", "FAILED TWICE THIS WEEK"],
        )),
        Beat(194.83, 3, "Pomodoro", lambda: render_scoreboard_stage(
            "SCOREBOARD UPDATE  |  RULE 3",
            "Fantastic once you are moving — still fails at minute zero",
            ["x", "x", "x", None, None], 3, "Pomodoro",
            footer_pill="RULE 3 STAMPED X  -  BAD FOR STARTING", footer_color=CORAL,
        )),

        # Ch 5: Rule 4 — Full Desk & App Reset (03:18 -> 04:07)
        Beat(198.00, 4, "Desk Reset", lambda: render_hero_card(
            4, "Desk Reset", LF01_CHAPTERS,
            "RULE 4 OF 5",
            "Full Desk & App Reset",
            "Clear cables, wipe the desk, close noisy apps, create the \"ideal\" setup first.",
            accent=CORAL, photo_bg=ep01_bg,
        )),
        Beat(213.26, 4, "Desk Reset", lambda: render_split_cards(
            4, "Desk Reset", LF01_CHAPTERS,
            "THURSDAY MORNING REALITY CHECK",
            "This rule was dangerous because it felt amazingly productive",
            "38 MINUTES SPENT", "Looked Like a Magazine Shoot",
            ["Reorganized every desktop folder", "Wiped screen & sorted sticky notes", "Color-coded my entire task app"],
            MUTED, "38m",
            "ACTUAL OUTPUT", "0 Words Written",
            ["Real task untouched all morning", "Zero progress on the hard draft", "Energy spent on visual neatness"],
            CORAL, "0",
            bottom_note="38 MINUTES OF TIDYING  =  0 REAL PROGRESS",
        )),
        Beat(228.00, 4, "Desk Reset", lambda: render_hero_card(
            4, "Desk Reset", LF01_CHAPTERS,
            "CHEAP DOPAMINE TRAP",
            "Avoidance Wearing a\nProductivity Costume",
            "Visual neatness hands out dopamine with zero emotional risk.\nFlip the order: cleanup is your reward AFTER you start, never your ticket to enter.",
            accent=CORAL, chips=["LOOKS BUSY", "ZERO RISK", "FLIP THE ORDER"],
        )),
        Beat(239.42, 4, "Desk Reset", lambda: render_scoreboard_stage(
            "SCOREBOARD UPDATE  |  RULE 4",
            "Four popular rules down — only one rule left standing",
            ["x", "x", "x", "x", None], 4, "Desk Reset",
            footer_pill="RULE 4 STAMPED X  -  FAKE-PRODUCTIVE STALL TACTIC", footer_color=CORAL,
        )),

        # Ch 6: Rule 5 — The 60-Second Ugly Start (04:07 -> 05:15)
        Beat(247.00, 5, "60-Sec Start", lambda: render_hero_card(
            5, "60-Sec Start", LF01_CHAPTERS,
            "RULE 5 OF 5  -  THE WINNER",
            "The 60-Second Ugly Start",
            "The only rule that worked all 7 mornings — even tired, stressed, and unmotivated.",
            accent=AMBER, photo_bg=ep02_bg, chips=["WORKED 7 / 7 DAYS", "ZERO GUILT"],
        )),
        Beat(257.08, 5, "60-Sec Start", lambda: b_list_cards(
            5, "60-Sec Start", "THE EXACT 3-STEP PROTOCOL",
            "Run every single morning from Monday to Sunday",
            [("STEP 1", "Open the exact file\nyou've been dodging.\nNo cleaning first."), ("STEP 2", "Type ONE blunt,\nmessy sentence that\nstates what it's about."), ("STEP 3", "Start 60s timer —\nwith honest permission\nto stop at zero.")],
            AMBER, footer="NO HEROICS  |  NO MORNING SPEECH",
        )),
        Beat(276.52, 5, "60-Sec Start", b_tuesday_case),
        Beat(299.50, 5, "60-Sec Start", b_7day_score),
        Beat(308.90, 5, "60-Sec Start", lambda: render_scoreboard_stage(
            "FINAL 7-DAY SCOREBOARD",
            "Only one rule broke the freeze on every single morning",
            ["x", "x", "x", "x", "win"], 5, "60-Sec Start",
            footer_pill="WINNER: THE 60-SECOND UGLY START  (7 / 7 DAYS)", footer_color=AMBER,
        )),

        # Ch 7: How to Run Only the Winner Tomorrow (05:15 -> 05:46.92)
        Beat(315.00, 6, "Run Tomorrow", lambda: b_list_cards(
            6, "Run Tomorrow", "DROP RULES 1-4 FOR ONE WEEK",
            "Tomorrow morning: no countdown, no desk reset, no 25-minute contract",
            [("MOVE 1", "Open\nOne Exact\nFile"), ("MOVE 2", "Write One\nUgly First\nLine"), ("MOVE 3", "Survive\nJust 60\nSeconds")],
            AMBER, footer="THREE TINY MOVES  -  ZERO FRICTION",
        )),
        Beat(334.91, 6, "Run Tomorrow", lambda: render_end_screen(
            6, "Run Tomorrow", LF01_CHAPTERS,
            "RLKxsX7w5yc  -  4:18",
            "The 60-Second Reset\nThat Breaks Procrastination",
            "Watch this exact winning rule run live from a blank document to a finished rough draft.",
        )),
    ]


# ---------------------------------------------------------------------------
# LF02 Storyboard (22 Beats — exact sync to lf02_captions.srt & 213.168s)
# ---------------------------------------------------------------------------

def build_lf02_beats() -> list[Beat]:
    def b_four_step_roadmap() -> Image.Image:
        img = make_base_frame(0, "Blank Cursor", LF02_CHAPTERS, glow_center=(960, 500), glow_color=AMBER, glow_alpha=38)
        d = ImageDraw.Draw(img, "RGBA")
        draw_centered_text(d, W // 2, 168, "THE 5-MINUTE UGLY DRAFT METHOD", fnt_bold(50), WHITE)
        draw_centered_text(d, W // 2, 228, "Four tiny moves from blank void to usable rough draft", fnt_med(26), MUTED)
        steps = [
            ("MIN 1", "Rename\nthe File", "Lower the stakes\nwith 3 silly words"),
            ("MIN 2", "Type 3 Blunt\nHeadings", "Skip the intro;\ncreate 3 tiny boxes"),
            ("MIN 3-4", "Zero-Backspace\nSprint", "Leave typos;\nlock editor out"),
            ("MIN 5", "One-Pass\nPolish", "Fix typos, cut fluff,\nship the draft"),
        ]
        margin = 112
        gap = 28
        cw = (W - margin * 2 - gap * 3) // 4
        for i, (tag, ttl, desc) in enumerate(steps):
            x0 = margin + i * (cw + gap)
            x1 = x0 + cw
            cx = (x0 + x1) // 2
            d.rounded_rectangle([x0, 326, x1, 768], radius=28, fill=(*CARD_BG, 245), outline=(*AMBER, 200), width=3)
            draw_pill(d, cx, 404, tag, fnt_bold(24), bg=(*AMBER_DARK, 245), fg=AMBER, outline=(*AMBER, 210), pad_x=24, pad_y=10, radius=14)
            draw_wrapped_text(d, x0 + 30, 480, ttl.replace("\n", " "), fnt_bold(34), cw - 60, WHITE, line_gap=10, align="center")
            d.line([(x0 + 48, 608), (x1 - 48, 608)], fill=(*BORDER, 200), width=2)
            draw_wrapped_text(d, x0 + 30, 640, desc.replace("\n", " "), fnt_med(24), cw - 60, MUTED, line_gap=10, align="center")
        draw_pill(d, W // 2, 858, "SEPARATE CREATING FROM JUDGING", fnt_bold(27), bg=(*AMBER_DARK, 245), fg=AMBER, outline=(*AMBER, 220), pad_x=40, pad_y=14, radius=18)
        return img

    def b_sprint_rules() -> Image.Image:
        img = make_base_frame(3, "Min 3-4: Sprint", LF02_CHAPTERS, glow_center=(960, 500), glow_color=CORAL, glow_alpha=36)
        d = ImageDraw.Draw(img, "RGBA")
        draw_centered_text(d, W // 2, 168, "THE ONLY RULE FOR MINUTES 3-4", fnt_bold(50), WHITE)
        draw_centered_text(d, W // 2, 228, "Keep typing forward. Do NOT touch the Backspace key once.", fnt_med(27), CORAL)
        cards = [
            ("MISSPELL A WORD?", "LEAVE IT", "Red squiggles are\nproof you're moving"),
            ("CLUNKY SENTENCE?", "LEAVE IT", "Nobody grades raw\nclay on minute three"),
            ("MISSING A NUMBER?", "[ADD NUMBER]", "Drop brackets and\nkeep rolling forward"),
        ]
        margin = 120
        gap = 34
        cw = (W - margin * 2 - gap * 2) // 3
        for i, (q, ans, sub) in enumerate(cards):
            x0 = margin + i * (cw + gap)
            x1 = x0 + cw
            cx = (x0 + x1) // 2
            card_accent = AMBER if i == 2 else CORAL
            pill_bg = AMBER_DARK if i == 2 else CORAL_DARK
            d.rounded_rectangle([x0, 326, x1, 768], radius=28, fill=(*CARD_BG, 245), outline=(*card_accent, 210), width=3)
            draw_centered_text(d, cx, 424, q, fnt_bold(26), MUTED)
            draw_pill(d, cx, 536, ans, fnt_bold(38), bg=(*pill_bg, 250), fg=card_accent, outline=(*card_accent, 235), pad_x=32, pad_y=18, radius=18)
            draw_wrapped_text(d, x0 + 44, 636, sub.replace("\n", " "), fnt_med(25), cw - 88, WHITE, line_gap=10, align="center")
        draw_pill(d, W // 2, 858, "EDITOR LOCKED OUTSIDE THE ROOM", fnt_bold(26), bg=(*CORAL_DARK, 245), fg=CORAL, outline=(*CORAL, 220), pad_x=38, pad_y=14, radius=18)
        return img

    def b_before_after() -> Image.Image:
        img = make_base_frame(5, "Before / After", LF02_CHAPTERS, glow_center=(1340, 520), glow_color=AMBER, glow_alpha=46)
        img = apply_glow(img, lambda gd: gd.rounded_rectangle([994, 294, 1800, 792], radius=30, fill=(*AMBER, 85)), blur=34)
        d = ImageDraw.Draw(img, "RGBA")
        draw_centered_text(d, W // 2, 168, "BEFORE  vs  AFTER: 5 MINUTES", fnt_bold(52), WHITE)
        draw_centered_text(d, W // 2, 228, "You never needed inspiration — just permission to draft ugly", fnt_med(27), MUTED)

        # Left card: 0 WORDS
        d.rounded_rectangle([120, 296, 926, 792], radius=30, fill=(*CARD_DARK, 245), outline=(*CORAL, 210), width=4)
        draw_pill(d, 260, 356, "BEFORE", fnt_bold(22), bg=(*CORAL_DARK, 245), fg=CORAL, outline=(*CORAL, 210), pad_x=24, pad_y=9, radius=14)
        draw_centered_text(d, 523, 502, "0 WORDS", fnt_bold(82), CORAL)
        draw_centered_text(d, 523, 584, "40 Minutes Staring  |  Blank Void", fnt_bold(26), MUTED)
        d.rounded_rectangle([210, 646, 836, 728], radius=16, fill=CARD_LIGHT)
        d.rectangle([244, 666, 250, 708], fill=DOC_TEXT)
        d.text((268, 672), "Q4_FINAL_PROPOSAL_v1...", font=fnt_med(24), fill=DOC_MUTED)

        # Right card: 184 WORDS
        d.rounded_rectangle([994, 296, 1800, 792], radius=30, fill=(32, 54, 62, 250), outline=(*AMBER, 255), width=5)
        draw_pill(d, 1134, 356, "AFTER  5 MIN", fnt_bold(22), bg=(*AMBER, 255), fg=BG_NAVY, pad_x=24, pad_y=9, radius=14)
        draw_centered_text(d, 1397, 502, "184 WORDS", fnt_bold(82), AMBER)
        draw_centered_text(d, 1397, 584, "Clean Structure  |  Usable Draft", fnt_bold(26), WHITE)
        d.rounded_rectangle([1084, 640, 1710, 742], radius=16, fill=CARD_LIGHT)
        for i, w_bar in enumerate((480, 560, 410)):
            d.rounded_rectangle([1114, 658 + i * 26, 1114 + w_bar, 670 + i * 26], radius=6, fill=(56, 76, 88) if i < 2 else AMBER)

        draw_pill(d, W // 2, 876, "PARALYSIS  ->  PROGRESS  IN  5  HONEST  MINUTES", fnt_bold(27), bg=(*AMBER_DARK, 245), fg=AMBER, outline=(*AMBER, 230), pad_x=40, pad_y=14, radius=20)
        return img

    def b_challenge_recap() -> Image.Image:
        img = make_base_frame(5, "Before / After", LF02_CHAPTERS, glow_center=(960, 520), glow_color=AMBER, glow_alpha=38)
        d = ImageDraw.Draw(img, "RGBA")
        draw_centered_text(d, W // 2, 172, "YOUR 5-MINUTE CHALLENGE TODAY", fnt_bold(52), WHITE)
        draw_centered_text(d, W // 2, 234, "Try it once on the exact file you have been avoiding all week", fnt_med(27), MUTED)
        rows = [
            ("1", "RENAME THE FILE", "Change it to UGLY DRAFT 00 to drop perfectionism instantly"),
            ("2", "TYPE 3 BLUNT HEADINGS", "What is happening? / Why does it matter? / What next?"),
            ("3", "RUN 2 MIN ZERO-BACKSPACE", "No deleting. Drop [ADD DATE] brackets and keep typing."),
            ("4", "POLISH ONCE FOR 60 SEC", "Fix typos, cut one filler line, and stop."),
        ]
        y = 324
        for num, ttl, desc in rows:
            d.rounded_rectangle([240, y, 1680, y + 104], radius=22, fill=(*CARD_BG, 245), outline=(*AMBER, 190), width=3)
            d.ellipse([278, y + 22, 338, y + 82], fill=(*AMBER, 255))
            draw_centered_text(d, 308, y + 52, num, fnt_bold(32), BG_NAVY)
            d.text((374, y + 20), ttl, font=fnt_bold(29), fill=WHITE)
            d.text((374, y + 58), desc, font=fnt_med(22), fill=MUTED)
            y += 126
        draw_pill(d, W // 2, 876, "EMAIL  |  ESSAY  |  REPORT  |  SCRIPT  —  IT WORKS ON ALL FOUR", fnt_bold(24), bg=(*AMBER_DARK, 245), fg=AMBER, outline=(*AMBER, 220), pad_x=36, pad_y=12, radius=18)
        return img

    h1 = "1. What is actually happening?"
    h2 = "2. Why does it matter right now?"
    h3 = "3. What do we do next?"

    return [
        # Ch 1: Blank Cursor (00:00 -> 00:34)
        Beat(0.00, 0, "Blank Cursor", lambda: render_google_doc_frame(
            0, "Blank Cursor", "Q4_FINAL_PROPOSAL_v1", "40:00", 0,
            badge_text="STUCK", badge_color=CORAL, filename_mode="normal",
            doc_blocks=None, show_cursor=True,
            footer_pill="40 MIN STARING  |  0 WORDS WRITTEN", footer_color=CORAL,
        )),
        Beat(8.99, 0, "Blank Cursor", lambda: render_split_cards(
            0, "Blank Cursor", LF02_CHAPTERS,
            "NOT A TALENT PROBLEM",
            "You are trying to run two opposite jobs at the exact same moment",
            "JOB 1: CREATE", "Explore & Dump Ideas",
            ["Move forward without censoring", "Let rough clay hit the page", "Speed beats polish right now"],
            AMBER, "1",
            "JOB 2: JUDGE", "Edit & Critique Every Word",
            ["Hit backspace after 3 words", "Worry how smart it sounds", "Slams the brakes on momentum"],
            CORAL, "2",
            bottom_note="CREATING + JUDGING TOGETHER = INSTANT FREEZE",
        )),
        Beat(22.50, 0, "Blank Cursor", b_four_step_roadmap),

        # Ch 2: Minute 1 Rename (00:34 -> 01:14)
        Beat(34.00, 1, "Min 1: Rename", lambda: render_google_doc_frame(
            1, "Min 1: Rename", "Q4_FINAL_PROPOSAL_v1", "00:15", 0,
            badge_text="PRESSURE: HIGH", badge_color=CORAL, filename_mode="danger",
            doc_blocks=None, show_cursor=True,
            footer_pill="BRAIN HEARS: \"EVERY LINE HERE WILL BE GRADED\"", footer_color=CORAL,
        )),
        Beat(51.68, 1, "Min 1: Rename", lambda: render_google_doc_frame(
            1, "Min 1: Rename", "Q4_FINAL_PROPOSAL_v1", "00:38", 0,
            badge_text="RENAMING...", badge_color=AMBER, filename_mode="selected",
            doc_blocks=None, show_cursor=True,
            footer_pill="WATCH WHAT 3 RIDICULOUS WORDS DO TO THE FREEZE", footer_color=AMBER,
        )),
        Beat(55.90, 1, "Min 1: Rename", lambda: render_google_doc_frame(
            1, "Min 1: Rename", "UGLY DRAFT 00", "00:55", 0,
            badge_text="STAKES LOWERED", badge_color=AMBER, filename_mode="renamed",
            doc_blocks=[("tag", "PERMISSION GRANTED: RAW CLAY ONLY")], show_cursor=True,
            footer_pill="YOU ARE NOT SHIPPING IT  -  JUST PUTTING CLAY ON THE TABLE", footer_color=AMBER,
        )),

        # Ch 3: Minute 2 Headings (01:14 -> 01:54)
        Beat(74.00, 2, "Min 2: Headings", lambda: render_google_doc_frame(
            2, "Min 2: Headings", "UGLY DRAFT 00", "01:05", 0,
            badge_text="SKIP THE INTRO", badge_color=CORAL, filename_mode="renamed",
            doc_blocks=[
                ("strike", "Write a brilliant, unforgettable introduction paragraph..."),
                ("p", "Introductions are the hardest paragraph because you don't know what you think yet."),
            ],
            footer_pill="NEVER WRITE THE INTRODUCTION FIRST", footer_color=CORAL,
        )),
        Beat(92.25, 2, "Min 2: Headings", lambda: render_google_doc_frame(
            2, "Min 2: Headings", "UGLY DRAFT 00", "01:20", 5,
            badge_text="3 BLUNT HEADINGS", badge_color=AMBER, filename_mode="renamed",
            doc_blocks=[("h", h1), ("blank_slot", "")], show_cursor=True,
            footer_pill="NO CLEVER PHRASING  -  JUST HUMAN QUESTIONS", footer_color=AMBER,
        )),
        Beat(95.18, 2, "Min 2: Headings", lambda: render_google_doc_frame(
            2, "Min 2: Headings", "UGLY DRAFT 00", "01:35", 11,
            badge_text="3 BLUNT HEADINGS", badge_color=AMBER, filename_mode="renamed",
            doc_blocks=[("h", h1), ("blank_slot", ""), ("h", h2), ("blank_slot", "")], show_cursor=True,
            footer_pill="NO ADJECTIVES  -  JUST STRUCTURE", footer_color=AMBER,
        )),
        Beat(97.33, 2, "Min 2: Headings", lambda: render_google_doc_frame(
            2, "Min 2: Headings", "UGLY DRAFT 00", "01:50", 16,
            badge_text="STRUCTURE READY", badge_color=AMBER, filename_mode="renamed",
            doc_blocks=[("h", h1), ("blank_slot", ""), ("h", h2), ("blank_slot", ""), ("h", h3), ("blank_slot", "")],
            show_cursor=True,
            footer_pill="20 SECONDS  -  STRUCTURE IS ALREADY BUILT", footer_color=AMBER,
        )),
        Beat(103.16, 2, "Min 2: Headings", lambda: render_split_cards(
            2, "Min 2: Headings", LF02_CHAPTERS,
            "THE EMOTIONAL SHIFT ON THE PAGE",
            "Why three blunt headings beat staring at an open white void",
            "BEFORE", "Terrifying Blank Void",
            ["\"Write a great report\" feels huge", "Brain has nowhere safe to land", "Willpower drains before line one"],
            CORAL, "cross",
            "NOW", "Three Tiny Boxes",
            ["One simple answer per box", "Near-zero willpower required", "Instant sense of real momentum"],
            AMBER, "check",
        )),

        # Ch 4: Minute 3-4 Zero-Backspace Sprint (01:54 -> 02:34)
        Beat(114.00, 3, "Min 3-4: Sprint", lambda: render_google_doc_frame(
            3, "Min 3-4: Sprint", "UGLY DRAFT 00", "02:00", 16,
            badge_text="NO BACKSPACE", badge_color=CORAL, filename_mode="renamed",
            doc_blocks=[("h", h1), ("blank_slot", ""), ("h", h2), ("blank_slot", ""), ("h", h3), ("blank_slot", "")],
            show_cursor=True,
            footer_pill="LOCK THE DELETE KEY FOR 2 STRAIGHT MINUTES", footer_color=CORAL,
        )),
        Beat(122.33, 3, "Min 3-4: Sprint", b_sprint_rules),
        Beat(132.00, 3, "Min 3-4: Sprint", lambda: render_google_doc_frame(
            3, "Min 3-4: Sprint", "UGLY DRAFT 00", "02:45", 58,
            badge_text="NO BACKSPACE", badge_color=CORAL, filename_mode="renamed",
            doc_blocks=[
                ("h", h1),
                ("p_typo", "Q4 launch slipped slightly because two key deliverabls waited on vendor signoff and we did not lock scope early enough. The team is moving now but timeline needs honest reset."),
                ("h", h2),
                ("blank_slot", ""),
                ("h", h3),
            ],
            show_cursor=True,
            footer_pill="TYPO \"deliverabls\" LEFT IN  -  KEEP MOVING FORWARD", footer_color=AMBER,
        )),
        Beat(138.00, 3, "Min 3-4: Sprint", lambda: render_google_doc_frame(
            3, "Min 3-4: Sprint", "UGLY DRAFT 00", "03:20", 121,
            badge_text="NO BACKSPACE", badge_color=CORAL, filename_mode="renamed",
            doc_blocks=[
                ("h", h1),
                ("p_typo", "Q4 launch slipped slightly because two key deliverabls waited on vendor signoff and we did not lock scope early enough. The team is moving now but timeline needs honest reset."),
                ("h", h2),
                ("p_typo", "If stakeholders plan around the old [ADD DATE] target, everyone wastes a week rebuilding schedules. Honest update today protects trust across product and support."),
                ("h", h3),
            ],
            show_cursor=True,
            footer_pill="PLACEHOLDER [ADD DATE] DROPPED  -  MOMENTUM UNBROKEN", footer_color=AMBER,
        )),
        Beat(142.05, 3, "Min 3-4: Sprint", lambda: render_google_doc_frame(
            3, "Min 3-4: Sprint", "UGLY DRAFT 00", "03:58", 184,
            badge_text="SPRINT DONE", badge_color=AMBER, filename_mode="renamed",
            doc_blocks=[
                ("h", h1),
                ("p_typo", "Q4 launch slipped because two deliverabls waited on vendor signoff. Timeline needs an honest reset today."),
                ("h", h2),
                ("p_typo", "If teams plan around the old [ADD DATE] date, schedules break and rework doubles next week."),
                ("h", h3),
                ("p_typo", "Share new milestone plan by 4 PM, cut nice-to-have scope, and confirm next review with leads."),
            ],
            footer_pill="YOU CANNOT POLISH A BLANK PAGE  -  ANYONE CAN EDIT CLAY", footer_color=AMBER,
        )),

        # Ch 5: Minute 5 One-Pass Polish (02:34 -> 02:59)
        Beat(154.00, 4, "Min 5: Polish", lambda: render_google_doc_frame(
            4, "Min 5: Polish", "UGLY DRAFT 00", "04:05", 184,
            badge_text="ONE-PASS POLISH", badge_color=AMBER, filename_mode="renamed",
            doc_blocks=[
                ("tag", "EDITOR UNLOCKED FOR 60 SECONDS ONLY"),
                ("h", h1),
                ("p", "One quick pass top to bottom: fix typos, sharpen vague words, cut one filler sentence per block."),
            ],
            footer_pill="DO NOT REWRITE FROM SCRATCH  -  JUST CLEAR FRICTION", footer_color=AMBER,
        )),
        Beat(160.87, 4, "Min 5: Polish", lambda: render_google_doc_frame(
            4, "Min 5: Polish", "UGLY DRAFT 00", "04:40", 184,
            badge_text="ONE-PASS POLISH", badge_color=AMBER, filename_mode="renamed",
            doc_blocks=[
                ("h", h1),
                ("p", "Q4 launch slipped four days because two vendor deliverables waited on final signoff."),
                ("h", h2),
                ("p", "Resetting the old Oct 18 milestone today protects trust and prevents schedule rework next week."),
                ("strike", "And basically we should probably align everyone when possible."),
                ("h", h3),
                ("p", "Publish the revised milestone plan by 4 PM and cut non-essential scope before Monday."),
            ],
            footer_pill="FIXED TYPOS  |  FILLED Oct 18  |  CUT 1 FILLER LINE", footer_color=AMBER,
        )),
        Beat(173.77, 4, "Min 5: Polish", lambda: render_google_doc_frame(
            4, "Min 5: Polish", "Q4_PROPOSAL_DRAFT_1", "05:00", 184,
            badge_text="READY TO SHARE", badge_color=AMBER, filename_mode="renamed",
            doc_blocks=[
                ("h", h1),
                ("p", "Q4 launch slipped four days because two vendor deliverables waited on final signoff. We have reset scope to keep momentum steady."),
                ("h", h2),
                ("p", "Updating stakeholders beyond the old Oct 18 milestone protects trust and eliminates wasted rework across teams."),
                ("h", h3),
                ("p", "Share the revised milestone schedule by 4 PM, trim non-critical items, and confirm Friday's review."),
            ],
            footer_pill="05:00 TOTAL  |  ZERO STARING  |  ZERO GUILT", footer_color=AMBER,
        )),

        # Ch 6: Before vs After + Challenge (02:59 -> 03:33.17)
        Beat(179.00, 5, "Before / After", b_before_after),
        Beat(191.93, 5, "Before / After", b_challenge_recap),
        Beat(202.09, 5, "Before / After", lambda: render_end_screen(
            5, "Before / After", LF02_CHAPTERS,
            "LONG-FORM #1  -  5:47",
            "I Tested 5 Rules\nfor 7 Days (Only 1 Worked)",
            "See which procrastination rule survived a real 7-day test alongside four famous rules that failed.",
        )),
    ]


def validate_beats(beats: list[Beat], total_duration: float) -> list[tuple[Beat, float]]:
    """Validate strictly monotonic beat start times covering [0.0, total_duration]."""
    if not beats:
        raise ValueError("beats must not be empty")
    if abs(beats[0].start) > 1e-6:
        raise ValueError(f"first beat must start at 0.0, got {beats[0].start}")
    spans: list[tuple[Beat, float]] = []
    for i, beat in enumerate(beats):
        end = total_duration if i == len(beats) - 1 else beats[i + 1].start
        dur = end - beat.start
        if dur <= 0.0:
            raise ValueError(f"non-positive duration {dur:.3f} at beat {i} (start={beat.start}, end={end})")
        spans.append((beat, dur))
    return spans


def write_ffconcat(frame_durations: list[tuple[Path, float]], out_file: Path) -> None:
    """Write ffmpeg concat demuxer script, repeating final frame so ffmpeg holds it."""
    lines = ["ffconcat version 1.0"]
    for path, dur in frame_durations:
        safe = str(path.resolve()).replace("'", "'\\''")
        lines.append(f"file '{safe}'")
        lines.append(f"duration {dur:.3f}")
    # Required by ffmpeg concat demuxer so final image keeps its full duration
    last_safe = str(frame_durations[-1][0].resolve()).replace("'", "'\\''")
    lines.append(f"file '{last_safe}'")
    out_file.write_text("\n".join(lines) + "\n", encoding="utf-8")


def render_target(target: str) -> Path:
    if target == "lf01":
        beats = build_lf01_beats()
        total_dur = LF01_DURATION
        audio_path = AUDIO_DIR / "lf01_voice_with_bgm.mp3"
        out_path = RENDERS_DIR / "lf01_tested_5_anti_procrastination_rules.mp4"
    elif target == "lf02":
        beats = build_lf02_beats()
        total_dur = LF02_DURATION
        audio_path = AUDIO_DIR / "lf02_voice_with_bgm.mp3"
        out_path = RENDERS_DIR / "lf02_the_blank_page_cure.mp4"
    else:
        raise ValueError(f"unknown target: {target}")

    if not audio_path.exists():
        raise FileNotFoundError(f"Missing audio file: {audio_path}")

    spans = validate_beats(beats, total_dur)
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=f"sss_{target}_") as td:
        tmp = Path(td)
        frame_durations: list[tuple[Path, float]] = []
        print(f"[{target}] Rendering {len(spans)} beat frames ({W}x{H})...")
        for i, (beat, dur) in enumerate(spans):
            img = beat.renderer()
            if img.mode != "RGB":
                img = img.convert("RGB")
            fp = tmp / f"beat_{i:03d}.png"
            img.save(fp, format="PNG", compress_level=3)
            frame_durations.append((fp, dur))

        concat_file = tmp / "beats.ffconcat"
        write_ffconcat(frame_durations, concat_file)

        # Overlay a 1920x8 amber bar sliding left->right across total_dur
        fade_out_st = max(0.0, total_dur - 0.6)
        filter_complex = (
            f"[0:v]fps={FPS},format=yuv420p[base];"
            f"[2:v]format=yuv420p[bar];"
            f"[base][bar]overlay=x='-w+w*t/{total_dur:.3f}':y=0:eval=frame:shortest=1,"
            f"fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out_st:.3f}:d=0.6[vout]"
        )
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-i", str(audio_path),
            "-f", "lavfi", "-i", f"color=c=0xE69F45:s={W}x8:r={FPS}:d={total_dur:.3f}",
            "-filter_complex", filter_complex,
            "-map", "[vout]", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart",
            "-t", f"{total_dur:.3f}",
            str(out_path),
        ]
        print(f"[{target}] Encoding MP4 -> {out_path.name} ...")
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"ffmpeg failed ({res.returncode}):\n{res.stderr}")

    size_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"[{target}] DONE: {out_path} ({size_mb:.2f} MB)")
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render LF01/LF02 1080p MP4 videos")
    parser.add_argument("--target", choices=["lf01", "lf02", "all"], default="all")
    args = parser.parse_args(argv)

    targets = ["lf01", "lf02"] if args.target == "all" else [args.target]
    for tgt in targets:
        render_target(tgt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
