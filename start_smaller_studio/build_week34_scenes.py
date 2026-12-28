#!/usr/bin/env python3
"""Generate 16 bespoke 1080x1920 30fps animated UI scene clips for Weeks 3-4 (ep07-ep10).

Reuses the proven RGB + RGBA-draw helpers from build_week2_scenes.py so:
- y=0..210px stays clean for the progress bar (y=84px) & brand eyebrow (y=120px)
- y=230..1000px contains all hero graphics
- y=1040..1360px stays calm & dark for the kinetic caption pill centered at y=1180px
- Zero unsupported Unicode checkmark/cross glyphs inside BeVietnamPro-Bold.ttf strings
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

KIT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT_DIR))

from build_week2_scenes import (  # noqa: E402
    AMBER,
    BG_NAVY,
    BORDER,
    CARD_BG,
    CARD_BG_DARK,
    CORAL,
    DURATION_S,
    H,
    MUTED,
    REPO_ROOT,
    SCENES_DIR,
    W,
    WHITE,
    draw_check,
    draw_pill,
    draw_photo_zoom_bg,
    draw_window_dots,
    ease_in_out,
    ease_out,
    encode_clip,
    fnt_bold,
    fnt_med,
    lerp,
    make_grid_bg,
    progress,
)


def _apply_glow(img: Image.Image, glow_fn) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow_fn(ImageDraw.Draw(layer, "RGBA"))
    out = Image.alpha_composite(img.convert("RGBA"), layer.filter(ImageFilter.GaussianBlur(24))).convert("RGB")
    return out, ImageDraw.Draw(out, "RGBA")


# ---------------------------------------------------------------------------
# EPISODE 7 — "Why You Doomscroll Right Before Hard Tasks"
# ---------------------------------------------------------------------------

def build_ep07_scene1(out: Path) -> None:
    bg = make_grid_bg((540, 560), 36)
    f_hdr = fnt_bold(26)
    f_title = fnt_bold(36)
    f_pill = fnt_bold(26)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        # Top node: CONFUSING TASK (y=260..410)
        d.rounded_rectangle([140, 260, 940, 412], radius=28, fill=(*CARD_BG, 248), outline=(*BORDER, 255), width=3)
        d.text((196, 294), "TRIGGER", font=f_hdr, fill=MUTED)
        d.text((196, 336), "CONFUSING TASK", font=f_title, fill=WHITE)

        # Animated coral arrow: STRESS SPIKE (y=424..536)
        au = ease_out(progress(t, 0.4, 1.35))
        ay_end = int(lerp(436, 496, au))
        d.line([(540, 424), (540, ay_end)], fill=CORAL, width=10)
        if au > 0.3:
            d.polygon([(516, ay_end - 4), (564, ay_end - 4), (540, ay_end + 28)], fill=CORAL)
        draw_pill(d, 740, 474, "STRESS SPIKE", f_pill,
                  bg=(52, 22, 24, 240), fg=CORAL, outline=(*CORAL, 210), pad_x=24, pad_y=10, radius=16)

        # Phone-feed card with scrolling feed blocks (y=540..948)
        px0, py0, px1, py1 = 230, 540, 850, 946
        d.rounded_rectangle([px0, py0, px1, py1], radius=34, fill=(*CARD_BG, 248), outline=(*CORAL, 175), width=3)
        d.rounded_rectangle([476, py0 + 18, 604, py0 + 30], radius=6, fill=BORDER)

        scroll_px = (t * 95.0) % 120.0
        inner_top, inner_bot = py0 + 50, py1 - 88
        for i in range(-1, 4):
            by = int(inner_top + i * 116 - scroll_px)
            if by + 84 < inner_top or by > inner_bot:
                continue
            cy0 = max(inner_top, by)
            cy1 = min(inner_bot, by + 88)
            if cy1 - cy0 < 12:
                continue
            d.rounded_rectangle([px0 + 44, cy0, px1 - 44, cy1], radius=16, fill=(*CARD_BG_DARK, 245), outline=(*BORDER, 180), width=2)
            if cy1 - cy0 > 38:
                d.rounded_rectangle([px0 + 70, cy0 + 20, px0 + 300, cy0 + 34], radius=7, fill=(92, 118, 132, 210))
            if cy1 - cy0 > 62:
                d.rounded_rectangle([px0 + 70, cy0 + 46, px1 - 92, cy0 + 58], radius=6, fill=(65, 88, 99, 170))

        draw_pill(d, 540, 898, "FASTEST NUMB BUTTON", f_pill,
                  bg=(52, 22, 24, 245), fg=CORAL, outline=(*CORAL, 235), pad_x=32, pad_y=14, radius=20)
        return img

    encode_clip(out, frame)


def build_ep07_scene2(out: Path) -> None:
    bg = make_grid_bg((340, 580), 46)
    f_hdr = fnt_bold(26)
    f_big = fnt_bold(42)
    f_sub = fnt_med(26)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        # Left side: expanding/contracting warm amber breathing circle
        cx, cy = 356, 585
        breath = ease_in_out(progress(t, 0.2, 2.2)) if t < 2.4 else 1.0 - 0.55 * ease_in_out(progress(t, 2.4, 4.8))
        r_outer = int(lerp(132, 198, breath))
        r_mid = int(lerp(94, 140, breath))
        img, d = _apply_glow(img, lambda gd: gd.ellipse([cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer], fill=(*AMBER, 52)))
        d.ellipse([cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer], outline=(*AMBER, 165), width=4)
        d.ellipse([cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid], fill=(*CARD_BG, 242), outline=(*AMBER, 240), width=4)
        draw_pill(d, cx, cy - 16, "EXHALE", f_big, bg=(0, 0, 0, 0), fg=WHITE, pad_x=0, pad_y=0)
        draw_pill(d, cx, cy + 36, "4 SEC", f_hdr, bg=(0, 0, 0, 0), fg=AMBER, pad_x=0, pad_y=0)
        draw_pill(d, cx, 854, "ONE SLOW RESET", f_hdr,
                  bg=(*AMBER, 38), fg=AMBER, outline=(*AMBER, 185), pad_x=28, pad_y=12, radius=18)

        # Right side: phone card sliding right & dimming into SCREEN DOWN
        su = ease_in_out(progress(t, 1.0, 3.8))
        ox = int(lerp(-35, 22, su))
        x0, y0, x1, y1 = 684 + ox, 392, 956 + ox, 780
        fill_col = tuple(int(lerp(36, 20, su)) for _ in range(3))
        b_col = (*AMBER, 95) if su > 0.6 else (*CORAL, 180)
        d.rounded_rectangle([x0, y0, x1, y1], radius=34, fill=(fill_col[0], fill_col[1] + 10, fill_col[2] + 16, 235), outline=b_col, width=3)
        # Camera bump icon suggesting screen-down back of phone
        if su > 0.45:
            d.rounded_rectangle([x0 + 30, y0 + 34, x0 + 104, y0 + 108], radius=18, fill=(*BG_NAVY, 245), outline=BORDER, width=2)
            d.ellipse([x0 + 44, y0 + 48, x0 + 66, y0 + 70], fill=BORDER)
            d.ellipse([x0 + 70, y0 + 72, x0 + 92, y0 + 94], fill=BORDER)
            draw_pill(d, (x0 + x1) // 2, (y0 + y1) // 2 + 40, "SCREEN DOWN", fnt_bold(24),
                      bg=(*BG_NAVY, 230), fg=MUTED, outline=BORDER, pad_x=18, pad_y=10, radius=14)
        else:
            d.rounded_rectangle([x0 + 34, y0 + 70, x1 - 34, y0 + 106], radius=10, fill=CORAL)
            d.rounded_rectangle([x0 + 34, y0 + 134, x1 - 74, y0 + 158], radius=8, fill=MUTED)
            d.rounded_rectangle([x0 + 34, y0 + 184, x1 - 54, y0 + 208], radius=8, fill=BORDER)

        draw_pill(d, (x0 + x1) // 2, 854, "OUT OF REACH", f_sub,
                  bg=(*CARD_BG, 235), fg=MUTED, outline=BORDER, pad_x=22, pad_y=12, radius=16)
        return img

    encode_clip(out, frame)


def build_ep07_scene3(out: Path) -> None:
    bg = make_grid_bg((540, 560), 42)
    lines = ["What single step is", "still unclear right", "here?"]
    full_txt = "\n".join(lines)
    f_hdr = fnt_bold(28)
    f_body = fnt_med(46)
    f_pill = fnt_bold(30)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([88, 265, 992, 835], radius=34, fill=(*CARD_BG, 248), outline=(*AMBER, 200), width=3)
        d.text((146, 316), "NAME THE FRICTION", font=f_hdr, fill=AMBER)
        d.line([(146, 372), (934, 372)], fill=BORDER, width=2)

        u = progress(t, 0.35, 3.85)
        shown = full_txt[: int(round(u * len(full_txt)))]
        shown_lines = shown.split("\n")
        cursor_on = (int(t * 2.5) % 2 == 0) or (u < 1.0)

        y = 434
        for li, ln in enumerate(shown_lines):
            d.text((146, y), ln, font=f_body, fill=WHITE)
            if li == len(shown_lines) - 1 and cursor_on:
                ex = 146 + int(d.textlength(ln, font=f_body)) + 8
                d.rectangle([ex, y + 6, ex + 7, y + 58], fill=AMBER)
            y += 88

        if t > 3.65:
            pu = ease_out(progress(t, 3.65, 4.45))
            draw_pill(d, 540, 912, "CLARITY KILLS THE URGE", f_pill,
                      bg=(*AMBER, int(46 * pu)), fg=AMBER, outline=(*AMBER, int(235 * pu)),
                      pad_x=40, pad_y=18, radius=24)
        return img

    encode_clip(out, frame)


def build_ep07_scene4(out: Path) -> None:
    bg = make_grid_bg((540, 580), 42)
    f_hdr = fnt_bold(30)
    f_big = fnt_bold(110)
    f_pill = fnt_bold(32)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([92, 285, 988, 935], radius=36, fill=(*CARD_BG, 248), outline=(*BORDER, 255), width=3)
        d.text((148, 340), "DOOMSCROLL URGE", font=f_hdr, fill=MUTED)

        u = ease_in_out(progress(t, 0.70, 4.10))
        pct = int(round(lerp(92, 14, u)))
        col = tuple(int(lerp(CORAL[c], AMBER[c], u)) for c in range(3))
        ptxt = f"{pct}%"
        pb = d.textbbox((0, 0), ptxt, font=f_big)
        d.text((540 - (pb[2] - pb[0]) // 2, 422), ptxt, font=f_big, fill=col)

        bx0, by0, bx1, by1 = 148, 616, 932, 686
        d.rounded_rectangle([bx0, by0, bx1, by1], radius=24, fill=(*BG_NAVY, 245), outline=BORDER, width=2)
        fw = max(36, int(lerp(0, bx1 - bx0 - 8, pct / 100.0)))
        d.rounded_rectangle([bx0 + 4, by0 + 4, bx0 + 4 + fw, by1 - 4], radius=20, fill=col)

        if t > 3.85:
            fu = ease_out(progress(t, 3.85, 4.45))
            draw_pill(d, 540, 814, "BACK TO WORK", f_pill,
                      bg=(*AMBER, int(46 * fu)), fg=AMBER, outline=(*AMBER, int(235 * fu)),
                      pad_x=44, pad_y=20, radius=24)
        else:
            d.text((258, 792), "Name the vague step to calm the stress.", font=fnt_med(28), fill=MUTED)
        return img

    encode_clip(out, frame)


# ---------------------------------------------------------------------------
# EPISODE 8 — "Never End Your Workday on a Finished Task"
# ---------------------------------------------------------------------------

def build_ep08_scene1(out: Path) -> None:
    bg = make_grid_bg((540, 560), 28)
    f_tag = fnt_bold(26)
    f_title = fnt_bold(38)
    f_pill = fnt_bold(28)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        # Top card: 5:00 PM TASK 100% DONE
        d.rounded_rectangle([104, 260, 976, 476], radius=30, fill=(*CARD_BG, 248), outline=(*BORDER, 255), width=3)
        d.text((156, 302), "5:00 PM", font=f_tag, fill=AMBER)
        d.text((156, 348), "TASK 100% DONE", font=f_title, fill=WHITE)
        d.ellipse([838, 326, 922, 410], fill=AMBER)
        draw_check(d, 880, 368, 24, BG_NAVY, width=8)

        # Downward arrow y=492..578
        au = ease_out(progress(t, 0.75, 1.55))
        ay_end = int(lerp(502, 548, au))
        d.line([(540, 492), (540, ay_end)], fill=MUTED, width=8)
        if au > 0.35:
            d.polygon([(516, ay_end - 4), (564, ay_end - 4), (540, ay_end + 28)], fill=MUTED)

        # Bottom card: 9:00 AM BLANK SCREEN
        in_u = ease_out(progress(t, 1.25, 2.25))
        d.rounded_rectangle([104, 594, 976, 950], radius=30, fill=(*CARD_BG, int(248 * max(0.3, in_u))),
                            outline=(*CORAL, int(225 * max(0.3, in_u))), width=4)
        d.text((156, 634), "9:00 AM", font=f_tag, fill=CORAL)
        d.text((156, 678), "BLANK SCREEN", font=f_title, fill=WHITE)
        d.rounded_rectangle([156, 744, 924, 842], radius=14, fill=(242, 245, 247, 255))
        if int(t * 2.2) % 2 == 0:
            d.rectangle([196, 766, 203, 820], fill=BG_NAVY)

        if t > 2.2:
            draw_pill(d, 540, 898, "COLD START FREEZE", f_pill,
                      bg=(52, 22, 24, 245), fg=CORAL, outline=(*CORAL, 235), pad_x=34, pad_y=12, radius=18)
        return img

    encode_clip(out, frame)


def build_ep08_scene2(out: Path) -> None:
    bg = make_grid_bg((540, 580), 46)
    f_hdr = fnt_bold(28)
    f_node = fnt_bold(32)
    f_sub = fnt_bold(28)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([88, 278, 992, 928], radius=34, fill=(*CARD_BG, 248), outline=(*BORDER, 255), width=3)
        d.text((146, 330), "THE HEMINGWAY BRIDGE", font=f_hdr, fill=AMBER)
        d.line([(146, 384), (934, 384)], fill=BORDER, width=2)

        # Animated glowing arch bridging TODAY (x=250, y=670) -> TOMORROW (x=830, y=670)
        p0, p1, p2 = (250, 670), (540, 410), (830, 670)
        bu = ease_in_out(progress(t, 0.45, 3.85))
        steps = max(2, int(60 * bu))
        pts = []
        for i in range(steps + 1):
            s = (i / 60.0)
            x = (1 - s) ** 2 * p0[0] + 2 * (1 - s) * s * p1[0] + s ** 2 * p2[0]
            y = (1 - s) ** 2 * p0[1] + 2 * (1 - s) * s * p1[1] + s ** 2 * p2[1]
            pts.append((x, y))

        if len(pts) >= 2:
            img, d = _apply_glow(img, lambda gd: gd.line(pts, fill=(*AMBER, 130), width=22, joint="curve"))
            d.line(pts, fill=AMBER, width=10, joint="curve")

        # Left & right nodes
        for nx, label, active in ((250, "TODAY", True), (830, "TOMORROW", bu > 0.92)):
            fill_c = (*AMBER, 255) if active else (*CARD_BG_DARK, 255)
            d.ellipse([nx - 42, 628, nx + 42, 712], fill=fill_c, outline=AMBER if active else BORDER, width=4)
            lb = d.textbbox((0, 0), label, font=f_node)
            d.text((nx - (lb[2] - lb[0]) // 2, 734), label, font=f_node, fill=WHITE if active else MUTED)

        draw_pill(d, 540, 844, "STOP MID-SENTENCE WHILE FLOWING", f_sub,
                  bg=(*AMBER, 42), fg=AMBER, outline=(*AMBER, 200), pad_x=30, pad_y=16, radius=20)
        return img

    encode_clip(out, frame)


def build_ep08_scene3(out: Path) -> None:
    bg = make_grid_bg((540, 560), 40)
    full_txt = "Our rollout plan looks\nsolid for Tuesday.\nThe second reason this\nworks is..."
    f_hdr = fnt_bold(28)
    f_body = fnt_med(42)
    f_pill = fnt_bold(30)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([88, 250, 992, 958], radius=32, fill=(*CARD_BG, 250), outline=(*AMBER, 190), width=3)
        d.rounded_rectangle([88, 250, 992, 342], radius=32, fill=(*CARD_BG_DARK, 255))
        d.rectangle([88, 308, 992, 342], fill=(*CARD_BG_DARK, 255))
        d.line([(88, 342), (992, 342)], fill=BORDER, width=2)
        draw_window_dots(d, 128, 290)
        d.text((228, 280), "DRAFT_NOTES.doc", font=f_hdr, fill=WHITE)

        u = progress(t, 0.35, 3.85)
        shown = full_txt[: int(round(u * len(full_txt)))]
        lines = shown.split("\n")
        y = 422
        for li, ln in enumerate(lines):
            col = AMBER if li >= 2 else WHITE
            d.text((146, y), ln, font=f_body, fill=col)
            if li == len(lines) - 1 and ((int(t * 2.5) % 2 == 0) or u < 1.0):
                ex = 146 + int(d.textlength(ln, font=f_body)) + 6
                d.rectangle([ex, y + 6, ex + 7, y + 54], fill=AMBER)
            y += 88

        if t > 3.7:
            pu = ease_out(progress(t, 3.7, 4.3))
            draw_pill(d, 540, 868, "STOP RIGHT HERE", f_pill,
                      bg=(*AMBER, int(48 * pu)), fg=AMBER, outline=(*AMBER, int(235 * pu)),
                      pad_x=40, pad_y=18, radius=24)
        return img

    encode_clip(out, frame)


def build_ep08_scene4(out: Path) -> None:
    photo = Image.open(SCENES_DIR / "ep02" / "scene_4.jpg").convert("RGB")
    prefix = "The second reason this\nworks is "
    suffix = "momentum\nbeats willpower."
    f_hdr = fnt_bold(26)
    f_body = fnt_med(42)
    f_pill = fnt_bold(30)

    def frame(t: float, _: int) -> Image.Image:
        zoom = lerp(1.0, 1.09, t / DURATION_S)
        img = draw_photo_zoom_bg(photo, zoom=zoom, darken=0.52, x_bias=0.52, y_bias=0.45)
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([96, 290, 984, 862], radius=34, fill=(*BG_NAVY, 232), outline=(*AMBER, 200), width=3)
        d.text((152, 340), "9:00 AM  •  RESUME INSTANTLY", font=f_hdr, fill=AMBER)
        d.line([(152, 392), (928, 392)], fill=BORDER, width=2)

        u = progress(t, 0.85, 3.85)
        full = prefix + suffix[: int(round(u * len(suffix)))]
        lines = full.split("\n")
        y = 452
        for li, ln in enumerate(lines):
            col = WHITE if li == 0 else AMBER
            d.text((152, y), ln, font=f_body, fill=col)
            if li == len(lines) - 1 and ((int(t * 2.5) % 2 == 0) or u < 1.0):
                ex = 152 + int(d.textlength(ln, font=f_body)) + 6
                d.rectangle([ex, y + 6, ex + 7, y + 54], fill=AMBER)
            y += 78

        if t > 3.6:
            pu = ease_out(progress(t, 3.6, 4.35))
            draw_pill(d, 540, 772, "ZERO COLD START", f_pill,
                      bg=(*AMBER, int(48 * pu)), fg=AMBER, outline=(*AMBER, int(240 * pu)),
                      pad_x=40, pad_y=18, radius=24)
        return img

    encode_clip(out, frame)


# ---------------------------------------------------------------------------
# EPISODE 9 — "Close Every Tab Except the One You're Scared Of"
# ---------------------------------------------------------------------------

def build_ep09_scene1(out: Path) -> None:
    bg = make_grid_bg((540, 560), 28)
    tabs = ["News", "Mail", "Video", "Shop", "Docs", "Feed", "Maps", "Chat", "Blog", "Wiki", "Notes", "Cart", "Stats", "Music", "Clip", "Forum", "Tabs", "List", "Cal", "HARD"]
    f_hdr = fnt_bold(28)
    f_chip = fnt_bold(22)
    f_pill = fnt_bold(26)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([84, 250, 996, 956], radius=32, fill=(*CARD_BG, 248), outline=(*CORAL, 190), width=3)
        d.text((138, 296), "20 TABS OPEN", font=f_hdr, fill=WHITE)
        d.line([(138, 348), (942, 348)], fill=BORDER, width=2)

        # 5x4 crowded tab grid y=386..800
        for idx, name in enumerate(tabs):
            col_i = idx % 4
            row_i = idx // 4
            cx0 = 138 + col_i * 204
            cy0 = 386 + row_i * 80
            is_last = idx == 19
            pulse = 0.5 + 0.5 * math.sin(t * 5.0)
            fill_c = (*AMBER, 245) if is_last else (*CARD_BG_DARK, 240)
            out_c = (*AMBER, int(lerp(180, 255, pulse))) if is_last else (*BORDER, 210)
            txt_c = BG_NAVY if is_last else MUTED
            d.rounded_rectangle([cx0, cy0, cx0 + 188, cy0 + 62], radius=14, fill=fill_c, outline=out_c, width=2)
            tb = d.textbbox((0, 0), name, font=f_chip)
            d.text((cx0 + 94 - (tb[2] - tb[0]) // 2, cy0 + 17), name, font=f_chip, fill=txt_c)

        draw_pill(d, 540, 878, "19 ESCAPE ROUTES  •  1 AVOIDED TAB", f_pill,
                  bg=(52, 22, 24, 245), fg=CORAL, outline=(*CORAL, 230), pad_x=28, pad_y=16, radius=20)
        return img

    encode_clip(out, frame)


def build_ep09_scene2(out: Path) -> None:
    bg = make_grid_bg((540, 580), 46)
    decoys = ["Social", "Inbox", "News", "Shopping", "YouTube", "Slack", "Notes"]
    f_row = fnt_med(32)
    f_key = fnt_bold(26)
    f_doc = fnt_bold(40)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        # Keycap flashes top-right inside y=250..320
        flash = 0.5 + 0.5 * math.sin(t * 8.0) if t < 3.6 else 0.0
        draw_pill(d, 862, 290, "CMD + W", f_key,
                  bg=(*AMBER, int(lerp(36, 95, flash))), fg=AMBER, outline=(*AMBER, 225),
                  pad_x=24, pad_y=12, radius=14)
        d.text((112, 272), "CLOSING DECOY TABS", font=fnt_bold(28), fill=MUTED)

        # 7 decoy rows sweep off-right rapidly across t=0.4..3.5
        for idx, name in enumerate(decoys):
            u = ease_in_out(progress(t, 0.35 + idx * 0.40, 0.85 + idx * 0.40))
            if u >= 1.0:
                continue
            dx = int(1020 * u)
            ry = 352 + idx * 80
            d.rounded_rectangle([112 + dx, ry, 968 + dx, ry + 64], radius=16, fill=(*CARD_BG, int(245 * (1.0 - u * 0.85))), outline=(*BORDER, 220), width=2)
            d.text((150 + dx, ry + 12), name, font=f_row, fill=MUTED)
            d.text((914 + dx, ry + 12), "x", font=f_row, fill=CORAL)

        # Center reveal: HARD_PROJECT.doc once decoys clear
        ru = ease_out(progress(t, 3.05, 4.15))
        if ru > 0.01:
            oy = int(lerp(80, 0, ru))
            img, d = _apply_glow(img, lambda gd: gd.rounded_rectangle([140, 440 + oy, 940, 770 + oy], radius=34, fill=(*AMBER, int(82 * ru))))
            d.rounded_rectangle([140, 440 + oy, 940, 770 + oy], radius=34, fill=(*CARD_BG, int(250 * ru)), outline=(*AMBER, 255), width=4)
            draw_pill(d, 540, 520 + oy, "THE ONE TAB LEFT", f_key,
                      bg=(*AMBER, 44), fg=AMBER, outline=(*AMBER, 210), pad_x=28, pad_y=12, radius=16)
            tb = d.textbbox((0, 0), "HARD_PROJECT.doc", font=f_doc)
            d.text((540 - (tb[2] - tb[0]) // 2, 616 + oy), "HARD_PROJECT.doc", font=f_doc, fill=WHITE)
        return img

    encode_clip(out, frame)


def build_ep09_scene3(out: Path) -> None:
    bg = make_grid_bg((540, 560), 42)
    f_hdr = fnt_bold(26)
    widths = [720, 650, 700, 540, 420]

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        su = ease_out(progress(t, 0.1, 0.9))
        pad = int(lerp(42, 0, su))
        x0, y0, x1, y1 = 84 + pad, 255 + pad, 996 - pad, 955 - pad
        d.rounded_rectangle([x0, y0, x1, y1], radius=32, fill=(*CARD_BG, 250), outline=(*AMBER, 220), width=4)
        d.rounded_rectangle([x0, y0, x1, y0 + 88], radius=32, fill=(*CARD_BG_DARK, 255))
        d.rectangle([x0, y0 + 58, x1, y0 + 88], fill=(*CARD_BG_DARK, 255))
        d.line([(x0, y0 + 88), (x1, y0 + 88)], fill=BORDER, width=2)
        draw_window_dots(d, x0 + 38, y0 + 38)
        d.text((x0 + 138, y0 + 28), "1 TAB OPEN  •  ZERO ESCAPE", font=f_hdr, fill=AMBER)

        for i, mw in enumerate(widths):
            lu = ease_out(progress(t, 0.75 + i * 0.58, 1.55 + i * 0.58))
            ly = y0 + 160 + i * 86
            avail = min(mw, x1 - x0 - 110)
            d.rounded_rectangle([x0 + 56, ly, x0 + 56 + avail, ly + 26], radius=12, fill=(*BG_NAVY, 240))
            if lu > 0.02:
                d.rounded_rectangle([x0 + 56, ly, x0 + 56 + int(avail * lu), ly + 26], radius=12, fill=AMBER if i == 0 else (218, 229, 235))
        return img

    encode_clip(out, frame)


def build_ep09_scene4(out: Path) -> None:
    photo = Image.open(SCENES_DIR / "ep02" / "scene_1.jpg").convert("RGB")
    f_big = fnt_bold(64)
    f_sub = fnt_bold(26)
    f_lbl = fnt_bold(40)

    def frame(t: float, _: int) -> Image.Image:
        zoom = lerp(1.0, 1.09, t / DURATION_S)
        img = draw_photo_zoom_bg(photo, zoom=zoom, darken=0.52, x_bias=0.52, y_bias=0.52)
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([180, 290, 900, 880], radius=44, fill=(*BG_NAVY, 230), outline=(*AMBER, 190), width=3)
        cx, cy, r = 540, 505, 130
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*BORDER, 220), width=18)

        u = ease_out(progress(t, 0.25, 4.75))
        if u > 0.01:
            d.arc([cx - r, cy - r, cx + r, cy + r], start=-90, end=-90 + 360 * u, fill=AMBER, width=18)
        secs = int(round(u * 60))
        ttxt = f"00:{secs:02d}"
        tb = d.textbbox((0, 0), ttxt, font=f_big)
        d.text((cx - (tb[2] - tb[0]) // 2, cy - (tb[3] - tb[1]) // 2 - tb[1]), ttxt, font=f_big, fill=WHITE)

        lb = d.textbbox((0, 0), "STAY WITH ONE TAB", font=f_lbl)
        d.text((540 - (lb[2] - lb[0]) // 2, 704), "STAY WITH ONE TAB", font=f_lbl, fill=WHITE)
        sb = d.textbbox((0, 0), "60 HONEST SECONDS", font=f_sub)
        d.text((540 - (sb[2] - sb[0]) // 2, 774), "60 HONEST SECONDS", font=f_sub, fill=AMBER)
        return img

    encode_clip(out, frame)


# ---------------------------------------------------------------------------
# EPISODE 10 — "I Timed How Long Starting Actually Takes"
# ---------------------------------------------------------------------------

def build_ep10_scene1(out: Path) -> None:
    photo = Image.open(SCENES_DIR / "ep01" / "scene_4.jpg").convert("RGB")
    f_hdr = fnt_bold(28)
    f_rec = fnt_bold(24)
    f_clock = fnt_bold(112)
    f_sub = fnt_med(30)

    def frame(t: float, _: int) -> Image.Image:
        zoom = lerp(1.0, 1.09, t / DURATION_S)
        img = draw_photo_zoom_bg(photo, zoom=zoom, darken=0.48, x_bias=0.5, y_bias=0.5)
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([120, 275, 960, 825], radius=40, fill=(*BG_NAVY, 232), outline=(*AMBER, 200), width=3)
        d.text((178, 330), "RESISTANCE EXPERIMENT", font=f_hdr, fill=MUTED)

        # Blinking amber recording dot + badge
        dot_on = int(t * 2.4) % 2 == 0
        draw_pill(d, 540, 424, "RECORDING", f_rec,
                  bg=(*AMBER, 44 if dot_on else 24), fg=AMBER, outline=(*AMBER, 220), pad_x=34, pad_y=12, radius=18)

        elapsed = min(15.0, progress(t, 0.0, 5.2) * 15.0)
        secs = int(elapsed)
        tenths = int((elapsed - secs) * 10)
        ctxt = f"00:{secs:02d}.{tenths}"
        cb = d.textbbox((0, 0), ctxt, font=f_clock)
        d.text((540 - (cb[2] - cb[0]) // 2, 504), ctxt, font=f_clock, fill=WHITE)

        sb = d.textbbox((0, 0), "Measuring the real cost of starting", font=f_sub)
        d.text((540 - (sb[2] - sb[0]) // 2, 704), "Measuring the real cost of starting", font=f_sub, fill=AMBER)
        return img

    encode_clip(out, frame)


def build_ep10_scene2(out: Path) -> None:
    bg = make_grid_bg((540, 560), 38)
    f_hdr = fnt_bold(28)
    f_ax = fnt_bold(24)
    f_pill = fnt_bold(24)

    def curve_pt(u: float) -> tuple[float, float]:
        # x: 160 -> 910 (00:00 -> 01:30), peaks around u=0.50 (00:45)
        x = lerp(160, 910, u)
        if u <= 0.50:
            v = math.sin((u / 0.50) * math.pi * 0.5)
            y = lerp(755, 420, v)
        else:
            v = (u - 0.50) / 0.50
            y = lerp(420, 745, ease_out(v))
        return x, y

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        d.rounded_rectangle([88, 265, 992, 955], radius=34, fill=(*CARD_BG, 248), outline=(*BORDER, 255), width=3)
        d.text((146, 314), "RESISTANCE OVER TIME", font=f_hdr, fill=WHITE)
        d.line([(160, 785), (918, 785)], fill=BORDER, width=3)
        d.line([(160, 410), (160, 785)], fill=BORDER, width=3)

        # Axes ticks
        for lbl, ax in (("00:00", 160), ("00:45", 535), ("01:30", 910)):
            tb = d.textbbox((0, 0), lbl, font=f_ax)
            d.text((ax - (tb[2] - tb[0]) // 2, 804), lbl, font=f_ax, fill=MUTED)

        # Draw plotted curve across t=0.4..4.3
        u = ease_in_out(progress(t, 0.4, 4.3))
        segs = max(2, int(80 * u))
        for i in range(segs):
            u0, u1 = i / 80.0, (i + 1) / 80.0
            p0, p1 = curve_pt(u0), curve_pt(u1)
            col = CORAL if u1 <= 0.52 else AMBER
            d.line([p0, p1], fill=col, width=12)

        if u > 0.50:
            px, py = curve_pt(0.50)
            d.ellipse([px - 14, py - 14, px + 14, py + 14], fill=CORAL, outline=WHITE, width=3)
            draw_pill(d, int(px), int(py) - 48, "PEAK • 00:45", f_pill,
                      bg=(52, 22, 24, 245), fg=CORAL, outline=(*CORAL, 235), pad_x=22, pad_y=8, radius=14)
        if u > 0.85:
            draw_pill(d, 745, 892, "FLOW ZONE", f_pill,
                      bg=(*AMBER, 46), fg=AMBER, outline=(*AMBER, 230), pad_x=26, pad_y=12, radius=16)
        return img

    encode_clip(out, frame)


def build_ep10_scene3(out: Path) -> None:
    bg = make_grid_bg((540, 560), 42)
    f_clock = fnt_bold(46)
    f_tag = fnt_bold(24)
    f_title = fnt_bold(36)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        secs = int(min(62, round(lerp(42, 62, progress(t, 0.25, 4.35)))))
        mm, ss = secs // 60, secs % 60
        switched = secs >= 60

        clk_rgb = AMBER if switched else CORAL
        draw_pill(d, 540, 326, f"{mm:02d}:{ss:02d}", f_clock,
                  bg=(*clk_rgb, 46), fg=clk_rgb,
                  outline=(*clk_rgb, 235), pad_x=44, pad_y=16, radius=22)

        # Top card: ARGUING & BARGAINING
        top_fill = (*CARD_BG_DARK, 170) if switched else (*CARD_BG, 248)
        top_out = (*BORDER, 160) if switched else (*CORAL, 230)
        d.rounded_rectangle([104, 412, 976, 620], radius=30, fill=top_fill, outline=top_out, width=3)
        d.text((156, 456), "FIRST 45 SECONDS", font=f_tag, fill=MUTED if switched else CORAL)
        d.text((156, 504), "ARGUING & BARGAINING", font=f_title, fill=MUTED if switched else WHITE)

        # Bottom card: PROBLEM-SOLVING MODE
        bot_out = (*AMBER, 255) if switched else (*BORDER, 190)
        bot_fill = (*CARD_BG, 250) if switched else (*CARD_BG_DARK, 185)
        d.rounded_rectangle([104, 658, 976, 926], radius=30, fill=bot_fill, outline=bot_out, width=4 if switched else 2)
        d.text((156, 702), "AFTER MINUTE 1", font=f_tag, fill=AMBER if switched else MUTED)
        d.text((156, 748), "PROBLEM-SOLVING MODE", font=f_title, fill=WHITE if switched else MUTED)
        d.rounded_rectangle([156, 830, 924, 868], radius=16, fill=(*BG_NAVY, 245))
        if switched:
            bu = ease_out(progress(t, 3.85, 5.15))
            fw = max(28, int(lerp(0, 760, bu)))
            d.rounded_rectangle([160, 834, 160 + fw, 864], radius=13, fill=AMBER)

        return img

    encode_clip(out, frame)


def build_ep10_scene4(out: Path) -> None:
    bg = make_grid_bg((540, 560), 48)
    f_big = fnt_bold(84)
    f_sub1 = fnt_bold(30)
    f_sub2 = fnt_bold(34)

    def frame(t: float, _: int) -> Image.Image:
        img = bg.copy()
        d = ImageDraw.Draw(img, "RGBA")

        cx, cy, r = 540, 515, 192
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*CARD_BG, 238), outline=(*BORDER, 220), width=22)

        u = ease_out(progress(t, 0.25, 4.25))
        if u > 0.01:
            img, d = _apply_glow(img, lambda gd: gd.arc([cx - r, cy - r, cx + r, cy + r], start=-90, end=-90 + 360 * u, fill=(*AMBER, 130), width=32))
            d.arc([cx - r, cy - r, cx + r, cy + r], start=-90, end=-90 + 360 * u, fill=AMBER, width=22)

        tb = d.textbbox((0, 0), "45 SEC", font=f_big)
        d.text((cx - (tb[2] - tb[0]) // 2, cy - (tb[3] - tb[1]) // 2 - tb[1]), "45 SEC", font=f_big, fill=AMBER)

        s1 = "DON'T COMMIT TO FINISHING"
        b1 = d.textbbox((0, 0), s1, font=f_sub1)
        d.text((540 - (b1[2] - b1[0]) // 2, 766), s1, font=f_sub1, fill=MUTED)
        draw_pill(d, 540, 862, "JUST SURVIVE 45 SECONDS", f_sub2,
                  bg=(*AMBER, 44), fg=WHITE, outline=(*AMBER, 220), pad_x=38, pad_y=18, radius=24)
        return img

    encode_clip(out, frame)


def main() -> int:
    jobs = [
        (SCENES_DIR / "ep07" / "scene_1.mp4", build_ep07_scene1),
        (SCENES_DIR / "ep07" / "scene_2.mp4", build_ep07_scene2),
        (SCENES_DIR / "ep07" / "scene_3.mp4", build_ep07_scene3),
        (SCENES_DIR / "ep07" / "scene_4.mp4", build_ep07_scene4),
        (SCENES_DIR / "ep08" / "scene_1.mp4", build_ep08_scene1),
        (SCENES_DIR / "ep08" / "scene_2.mp4", build_ep08_scene2),
        (SCENES_DIR / "ep08" / "scene_3.mp4", build_ep08_scene3),
        (SCENES_DIR / "ep08" / "scene_4.mp4", build_ep08_scene4),
        (SCENES_DIR / "ep09" / "scene_1.mp4", build_ep09_scene1),
        (SCENES_DIR / "ep09" / "scene_2.mp4", build_ep09_scene2),
        (SCENES_DIR / "ep09" / "scene_3.mp4", build_ep09_scene3),
        (SCENES_DIR / "ep09" / "scene_4.mp4", build_ep09_scene4),
        (SCENES_DIR / "ep10" / "scene_1.mp4", build_ep10_scene1),
        (SCENES_DIR / "ep10" / "scene_2.mp4", build_ep10_scene2),
        (SCENES_DIR / "ep10" / "scene_3.mp4", build_ep10_scene3),
        (SCENES_DIR / "ep10" / "scene_4.mp4", build_ep10_scene4),
    ]
    for path, builder in jobs:
        print(f"Building {path.relative_to(REPO_ROOT)}...")
        builder(path)
        size_kb = path.stat().st_size // 1024
        print(f"  -> {size_kb} KB")
    print("All 16 Week 3-4 animated scene clips generated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
