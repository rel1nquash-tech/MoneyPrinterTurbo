#!/usr/bin/env python3
"""Render upload-ready 9:16 Start Smaller Studio Shorts with kinetic captions.

Requires ffmpeg/ffprobe on PATH and the dedicated render venv
(/home/antigravity/.venv-sss-render) with edge-tts and Pillow.

Supports both:
- Bespoke scene stills in start_smaller_studio/scenes/<ep_id>/scene_*.{jpg,png}
- User-recorded local POV video clips via --clips clip1.mp4,clip2.mp4
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

KIT_DIR = Path(__file__).resolve().parent
REPO_ROOT = KIT_DIR.parent
DEFAULT_EPISODES_PATH = KIT_DIR / "shorts_10_pack.json"
DEFAULT_SCENES_DIR = KIT_DIR / "scenes"
DEFAULT_RENDERS_DIR = KIT_DIR / "renders"
DEFAULT_FONT_PATH = REPO_ROOT / "resource" / "fonts" / "BeVietnamPro-Bold.ttf"
DEFAULT_SONGS_DIR = REPO_ROOT / "resource" / "songs"

VIDEO_W = 1080
VIDEO_H = 1920
FPS = 30
VOICE_DEFAULT = "en-US-AndrewMultilingualNeural"
VOICE_RATE_DEFAULT = "+8%"

SLATE_NAVY = (15, 30, 37)
AMBER = (230, 159, 69)
WHITE = (255, 255, 255)

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "in", "on", "at", "to", "for",
    "of", "by", "as", "is", "it", "be", "are", "was", "were", "has", "have",
    "had", "do", "does", "did", "not", "no", "so", "up", "out", "off", "all",
    "one", "you", "your", "i", "me", "my", "we", "our", "they", "them", "that",
    "this", "what", "when", "with", "from", "into", "just", "then", "than",
    "can", "will", "won't", "it's", "you're", "isn't", "that's", "don't",
}

EPISODE_SLUGS = {
    "ep01": "ep01_your_todo_list_is_why_you_cant_start.mp4",
    "ep02": "ep02_the_ugly_draft_rule.mp4",
    "ep03": "ep03_why_ill_do_it_later_always_wins.mp4",
    "ep04": "ep04_delete_your_morning_routine.mp4",
    "ep05": "ep05_stop_cleaning_your_desk.mp4",
    "ep06": "ep06_the_3_word_file_name.mp4",
    "ep07": "ep07_why_you_doomscroll_before_hard_tasks.mp4",
    "ep08": "ep08_never_end_workday_on_finished_task.mp4",
    "ep09": "ep09_close_every_tab_except_one.mp4",
    "ep10": "ep10_i_timed_how_long_starting_takes.mp4",
}


@dataclass(frozen=True)
class WordEvent:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class CaptionChunk:
    start: float
    end: float
    words: list[str]
    highlight_index: int
    is_hook: bool


def load_episodes(path: Path = DEFAULT_EPISODES_PATH) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("episodes"), list):
        return data["episodes"]
    if isinstance(data, list):
        return data
    raise ValueError(f"Episodes file must contain an 'episodes' list: {path}")


def normalize_episode_id(identifier: str | int) -> str:
    raw = str(identifier).strip().lower()
    if raw.isdigit():
        return f"ep{int(raw):02d}"
    if raw.startswith("ep") and raw[2:].isdigit():
        return f"ep{int(raw[2:]):02d}"
    return raw


def find_episode(identifier: str | int, episodes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    items = episodes if episodes is not None else load_episodes()
    target = normalize_episode_id(identifier)
    for ep in items:
        if str(ep.get("id", "")).strip().lower() == target:
            return ep
    raise ValueError(f"Unknown episode {identifier!r}")


def discover_scene_images(ep_id: str, scenes_root: Path = DEFAULT_SCENES_DIR) -> list[Path]:
    ep_dir = scenes_root / normalize_episode_id(ep_id)
    if not ep_dir.is_dir():
        return []
    images = [
        p for p in ep_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}
    ]
    return sorted(images)


def discover_scene_media(ep_id: str, scenes_root: Path = DEFAULT_SCENES_DIR) -> list[Path]:
    ep_dir = scenes_root / normalize_episode_id(ep_id)
    if not ep_dir.is_dir():
        return []
    media = [
        p for p in ep_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".mp4", ".jpg", ".jpeg", ".png"}
    ]
    return sorted(media)


def default_output_path(episode: dict[str, Any], renders_dir: Path = DEFAULT_RENDERS_DIR) -> Path:
    ep_id = str(episode["id"]).lower()
    if ep_id in EPISODE_SLUGS:
        return renders_dir / EPISODE_SLUGS[ep_id]
    slug = re.sub(r"[^a-z0-9]+", "_", str(episode["title"]).lower()).strip("_")
    return renders_dir / f"{ep_id}_{slug[:48]}.mp4"


def _clean_token(word: str) -> str:
    return re.sub(r"[^a-zA-Z0-9']", "", word).lower()


def pick_highlight_index(words: Sequence[str]) -> int:
    """Select the single punchiest keyword index to highlight in warm amber."""
    if not words:
        return 0
    best_idx = 0
    best_score = -1.0
    for idx, word in enumerate(words):
        cleaned = _clean_token(word)
        if not cleaned:
            continue
        score = float(len(cleaned))
        if any(ch.isdigit() for ch in cleaned):
            score += 6.0
        raw_alpha = re.sub(r"[^a-zA-Z]", "", word)
        if raw_alpha.isupper() and len(raw_alpha) >= 2:
            score += 5.0
        if word[:1].isupper() and idx > 0:
            score += 2.5
        if cleaned in STOPWORDS:
            score *= 0.25
        if score > best_score:
            best_score = score
            best_idx = idx
    return best_idx


def _align_punctuation(script: str, word_events: Sequence[WordEvent]) -> list[WordEvent]:
    """Attach trailing punctuation from script tokens onto WordBoundary words."""
    script_tokens = script.split()
    aligned: list[WordEvent] = []
    s_idx = 0
    for ev in word_events:
        ev_clean = _clean_token(ev.text)
        matched_text = ev.text
        for look in range(s_idx, min(s_idx + 4, len(script_tokens))):
            st_tok = script_tokens[look]
            if _clean_token(st_tok) == ev_clean:
                matched_text = st_tok
                s_idx = look + 1
                break
        aligned.append(WordEvent(start=ev.start, end=ev.end, text=matched_text))
    return aligned


def build_caption_chunks(
    word_events: Sequence[WordEvent],
    script: str = "",
    max_words: int = 3,
    max_chars: int = 20,
    hook_cutoff_s: float = 2.5,
) -> list[CaptionChunk]:
    """Group word events into punchy 2-4 word mobile-readable caption chunks."""
    if not word_events:
        return []
    events = _align_punctuation(script, word_events) if script else list(word_events)
    groups: list[list[WordEvent]] = []
    current: list[WordEvent] = []

    for ev in events:
        current_text_len = sum(len(w.text) + 1 for w in current) + len(ev.text)
        should_split_before = bool(current) and (
            len(current) >= max_words
            or (current_text_len > max_chars and len(current) >= 2)
        )
        if should_split_before:
            groups.append(current)
            current = []
        current.append(ev)
        if re.search(r"[.?!,:;\u2014]$", ev.text):
            groups.append(current)
            current = []

    if current:
        groups.append(current)

    # Avoid lonely 1-word non-punctuation orphan chunks when safe to merge
    merged: list[list[WordEvent]] = []
    for grp in groups:
        if (
            len(grp) == 1
            and merged
            and not re.search(r"[.?!]$", merged[-1][-1].text)
            and len(merged[-1]) < 4
            and sum(len(w.text) + 1 for w in merged[-1]) + len(grp[0].text) <= 24
        ):
            merged[-1].extend(grp)
        else:
            merged.append(grp)

    chunks: list[CaptionChunk] = []
    for idx, grp in enumerate(merged):
        start = grp[0].start
        if idx + 1 < len(merged):
            end = max(start + 0.12, merged[idx + 1][0].start)
        else:
            end = max(start + 0.25, grp[-1].end + 0.22)
        words = [w.text for w in grp]
        chunks.append(
            CaptionChunk(
                start=round(start, 3),
                end=round(end, 3),
                words=words,
                highlight_index=pick_highlight_index(words),
                is_hook=start < hook_cutoff_s,
            )
        )
    return chunks


def progress_bar_width(current_t: float, total_duration: float, video_width: int = VIDEO_W) -> int:
    if total_duration <= 0:
        return 0
    ratio = max(0.0, min(1.0, current_t / total_duration))
    return int(round(ratio * video_width))


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def synthesize_voice(
    text: str,
    out_mp3: Path,
    voice: str = VOICE_DEFAULT,
    rate: str = VOICE_RATE_DEFAULT,
) -> list[WordEvent]:
    import edge_tts

    async def _run() -> list[WordEvent]:
        comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
        events: list[WordEvent] = []
        with out_mp3.open("wb") as fh:
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    fh.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    start_s = chunk["offset"] / 1e7
                    dur_s = max(0.05, chunk["duration"] / 1e7)
                    events.append(WordEvent(start=start_s, end=start_s + dur_s, text=chunk["text"]))
        return events

    return asyncio.run(_run())


def _pick_default_bgm(ep_id: str, songs_dir: Path = DEFAULT_SONGS_DIR) -> Path | None:
    if not songs_dir.is_dir():
        return None
    songs = sorted(p for p in songs_dir.glob("*.mp3") if p.is_file())
    if not songs:
        return None
    idx = 0
    norm = normalize_episode_id(ep_id)
    if norm.startswith("ep") and norm[2:].isdigit():
        idx = int(norm[2:]) % len(songs)
    return songs[idx]


def _render_caption_png(chunk: CaptionChunk, out_png: Path, font_path: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGBA", (VIDEO_W, VIDEO_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Subtle brand eyebrow at top-left (y=120px, safe below mobile status bar)
    bar_x = 96
    bar_base_y = 148
    for i, h in enumerate((12, 20, 28)):
        bx = bar_x + i * 10
        draw.rounded_rectangle(
            [bx, bar_base_y - h, bx + 6, bar_base_y],
            radius=2,
            fill=(*AMBER, 165),
        )
    eyebrow_font = ImageFont.truetype(str(font_path), 24)
    draw.text((bar_x + 38, 121), "START SMALLER STUDIO", font=eyebrow_font, fill=(255, 255, 255, 155))

    # Measure & fit caption line(s) inside safe horizontal width (max 780px text -> <= 860px pill)
    max_text_w = 780
    font_size = 74 if chunk.is_hook else 68

    def _layout(sz: int) -> tuple[Any, list[list[tuple[str, int]]], list[int], int]:
        font = ImageFont.truetype(str(font_path), sz)
        space_w = int(draw.textlength(" ", font=font))
        # Try single line first; wrap to 2 balanced lines if wider than max_text_w
        indexed = list(enumerate(chunk.words))
        total_w = sum(int(draw.textlength(w, font=font)) for _, w in indexed) + space_w * max(0, len(indexed) - 1)
        if total_w <= max_text_w or len(indexed) == 1:
            lines = [[(w, i) for i, w in indexed]]
        else:
            split_at = max(1, len(indexed) // 2)
            # Balance line lengths if 3+ words
            if len(indexed) >= 3:
                candidates = []
                for k in range(1, len(indexed)):
                    w1 = sum(int(draw.textlength(w, font=font)) for _, w in indexed[:k]) + space_w * (k - 1)
                    w2 = sum(int(draw.textlength(w, font=font)) for _, w in indexed[k:]) + space_w * (len(indexed) - k - 1)
                    candidates.append((max(w1, w2), k))
                split_at = min(candidates)[1]
            lines = [
                [(w, i) for i, w in indexed[:split_at]],
                [(w, i) for i, w in indexed[split_at:]],
            ]
        widths = [
            sum(int(draw.textlength(w, font=font)) for w, _ in ln) + space_w * max(0, len(ln) - 1)
            for ln in lines
        ]
        return font, lines, widths, space_w

    font, lines, line_widths, space_w = _layout(font_size)
    while max(line_widths) > max_text_w and font_size > 46:
        font_size -= 4
        font, lines, line_widths, space_w = _layout(font_size)

    ascent, descent = font.getmetrics()
    line_h = ascent + descent
    line_gap = 12
    text_block_h = line_h * len(lines) + line_gap * (len(lines) - 1)

    pad_x = 40
    pad_y = 26
    pill_w = min(860, max(line_widths) + pad_x * 2)
    pill_h = text_block_h + pad_y * 2
    pill_x0 = (VIDEO_W - pill_w) // 2
    pill_y0 = 1180 - pill_h // 2
    pill_x1 = pill_x0 + pill_w
    pill_y1 = pill_y0 + pill_h

    # Soft shadow under pill for depth
    draw.rounded_rectangle(
        [pill_x0, pill_y0 + 8, pill_x1, pill_y1 + 8],
        radius=28,
        fill=(0, 0, 0, 80),
    )
    # Dark slate-navy rounded pill with subtle warm amber border
    draw.rounded_rectangle(
        [pill_x0, pill_y0, pill_x1, pill_y1],
        radius=28,
        fill=(*SLATE_NAVY, 224),
        outline=(*AMBER, 150 if chunk.is_hook else 120),
        width=3 if chunk.is_hook else 2,
    )

    y_cursor = pill_y0 + pad_y
    for ln, lw in zip(lines, line_widths):
        x_cursor = (VIDEO_W - lw) // 2
        for word, orig_idx in ln:
            color = (*AMBER, 255) if orig_idx == chunk.highlight_index else (*WHITE, 255)
            # Crisp 2px dark stroke for readability
            draw.text(
                (x_cursor, y_cursor),
                word,
                font=font,
                fill=color,
                stroke_width=2,
                stroke_fill=(10, 18, 22, 220),
            )
            x_cursor += int(draw.textlength(word, font=font)) + space_w
        y_cursor += line_h + line_gap

    img.save(out_png, "PNG")


def _render_vignette_png(out_png: Path) -> None:
    """Create a subtle top & bottom slate-navy gradient overlay for clean contrast."""
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (VIDEO_W, VIDEO_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    for y in range(0, 340):
        alpha = int(135 * ((1 - y / 340.0) ** 1.4))
        draw.line([(0, y), (VIDEO_W, y)], fill=(*SLATE_NAVY, alpha))
    for y in range(960, VIDEO_H):
        t = (y - 960) / float(VIDEO_H - 960)
        alpha = int(160 * (t ** 1.25))
        draw.line([(0, y), (VIDEO_W, y)], fill=(*SLATE_NAVY, alpha))
    img.save(out_png, "PNG")


def _build_scene_clip(image_path: Path, out_mp4: Path, duration: float, zoom_in: bool) -> None:
    frames = max(1, int(round(duration * FPS)))
    # Render slightly oversized then zoompan to crisp 1080x1920 @ 30fps
    step = 0.08 / max(frames, 1)
    if zoom_in:
        z_expr = f"min(1.0+{step:.6f}*on,1.08)"
    else:
        z_expr = f"max(1.08-{step:.6f}*on,1.0)"
    vf = (
        f"scale=1200:2134:force_original_aspect_ratio=increase,"
        f"crop=1200:2134,"
        f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={VIDEO_W}x{VIDEO_H}:fps={FPS},"
        f"format=yuv420p"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-loop", "1", "-i", str(image_path),
            "-vf", vf,
            "-t", f"{duration:.3f}",
            "-r", str(FPS),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-an",
            str(out_mp4),
        ],
        check=True,
    )


def _build_local_clip(video_path: Path, out_mp4: Path, duration: float) -> None:
    vf = (
        f"scale={VIDEO_W}:{VIDEO_H}:force_original_aspect_ratio=increase,"
        f"crop={VIDEO_W}:{VIDEO_H},"
        f"fps={FPS},format=yuv420p"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-stream_loop", "-1", "-i", str(video_path),
            "-vf", vf,
            "-t", f"{duration:.3f}",
            "-r", str(FPS),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-an",
            str(out_mp4),
        ],
        check=True,
    )


def render_episode(
    episode: dict[str, Any],
    output_path: Path | None = None,
    local_clips: list[Path] | None = None,
    bgm_path: Path | None = None,
    disable_bgm: bool = False,
    scenes_root: Path = DEFAULT_SCENES_DIR,
    font_path: Path = DEFAULT_FONT_PATH,
) -> Path:
    ep_id = str(episode["id"]).lower()
    script = str(episode["spoken_script"]).strip()
    out_mp4 = output_path or default_output_path(episode)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    if local_clips:
        media_items = local_clips
    else:
        media_items = discover_scene_media(ep_id, scenes_root=scenes_root)
        if not media_items:
            raise FileNotFoundError(
                f"No scene media found for {ep_id} under {scenes_root / ep_id}. Pass --clips or add scene files."
            )

    if not font_path.is_file():
        raise FileNotFoundError(f"Font not found: {font_path}")

    chosen_bgm = None if disable_bgm else (bgm_path or _pick_default_bgm(ep_id))

    with tempfile.TemporaryDirectory(prefix=f"sss_{ep_id}_") as td:
        tmp = Path(td)
        voice_mp3 = tmp / "voice.mp3"
        word_events = synthesize_voice(script, voice_mp3)
        raw_dur = probe_duration(voice_mp3)
        total_dur = raw_dur + 0.35

        # 1. Build base visual track segments and concat them
        seg_files: list[Path] = []
        n_items = len(media_items)
        seg_dur = total_dur / n_items
        for idx, item in enumerate(media_items):
            seg_out = tmp / f"seg_{idx:02d}.mp4"
            dur = (total_dur - seg_dur * (n_items - 1)) if idx == n_items - 1 else seg_dur
            if item.suffix.lower() in {".mp4", ".mov", ".webm"}:
                _build_local_clip(item, seg_out, dur)
            else:
                _build_scene_clip(item, seg_out, dur, zoom_in=(idx % 2 == 0))
            seg_files.append(seg_out)

        concat_txt = tmp / "concat.txt"
        concat_txt.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in seg_files),
            encoding="utf-8",
        )
        base_mp4 = tmp / "base.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-c", "copy",
                str(base_mp4),
            ],
            check=True,
        )

        # 2. Generate vignette + kinetic caption PNG overlays
        vig_png = tmp / "vignette.png"
        _render_vignette_png(vig_png)

        chunks = build_caption_chunks(word_events, script=script)
        if not chunks:
            raise RuntimeError(f"No WordBoundary events captured for {ep_id}")

        cap_files: list[tuple[CaptionChunk, Path]] = []
        for idx, chunk in enumerate(chunks):
            cap_png = tmp / f"cap_{idx:03d}.png"
            _render_caption_png(chunk, cap_png, font_path)
            cap_files.append((chunk, cap_png))

        # 3. Compose final video: base + vignette + captions + animated amber progress bar + audio mix
        cmd: list[str] = ["ffmpeg", "-y", "-v", "error", "-i", str(base_mp4), "-i", str(vig_png)]
        for _, cap_png in cap_files:
            cmd.extend(["-i", str(cap_png)])

        voice_idx = 2 + len(cap_files)
        cmd.extend(["-i", str(voice_mp3)])

        bgm_idx = None
        if chosen_bgm and chosen_bgm.is_file():
            bgm_idx = voice_idx + 1
            cmd.extend(["-stream_loop", "-1", "-i", str(chosen_bgm)])

        filters: list[str] = []
        # Subtle vignette
        filters.append("[0:v][1:v]overlay=0:0:format=auto[v0]")
        prev_label = "v0"
        for i, (chunk, _) in enumerate(cap_files):
            inp_idx = 2 + i
            next_label = f"v{i + 1}"
            filters.append(
                f"[{prev_label}][{inp_idx}:v]overlay=0:0:enable='between(t,{chunk.start:.3f},{chunk.end:.3f})'[{next_label}]"
            )
            prev_label = next_label

        # Animated warm amber progress bar (8px tall at y=84px, safe below mobile top notch)
        filters.append(f"color=c=#E69F45:s={VIDEO_W}x8:d={total_dur:.3f}:r={FPS}[pbar]")
        filters.append(
            f"[{prev_label}]drawbox=x=0:y=84:w={VIDEO_W}:h=8:color=#0F1E25@0.55:t=fill[vtrack]"
        )
        filters.append(
            f"[vtrack][pbar]overlay=x='-{VIDEO_W}+{VIDEO_W}*min(1,t/{total_dur:.3f})':y=84:shortest=1[vout]"
        )

        # Audio mix: crisp narration + optional ducked BGM with smooth fade-out
        fade_start = max(0.0, total_dur - 0.55)
        if bgm_idx is not None:
            filters.append(f"[{voice_idx}:a]apad=pad_dur=0.35,loudnorm=I=-15:TP=-1.5:LRA=7[avoice]")
            filters.append(
                f"[{bgm_idx}:a]atrim=0:{total_dur:.3f},volume=0.10,afade=t=out:st={fade_start:.3f}:d=0.5[abgm]"
            )
            filters.append("[avoice][abgm]amix=inputs=2:duration=first:dropout_transition=0[aout]")
        else:
            filters.append(f"[{voice_idx}:a]apad=pad_dur=0.35,loudnorm=I=-15:TP=-1.5:LRA=7[aout]")

        cmd.extend(
            [
                "-filter_complex", ";".join(filters),
                "-map", "[vout]",
                "-map", "[aout]",
                "-t", f"{total_dur:.3f}",
                "-r", str(FPS),
                "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-movflags", "+faststart",
                str(out_mp4),
            ]
        )

        subprocess.run(cmd, check=True)

    return out_mp4


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render upload-ready Start Smaller Studio kinetic Shorts MP4s"
    )
    parser.add_argument("--episode", help="episode id (e.g. ep01 or 1)")
    parser.add_argument("--all-ready", action="store_true", help="render all episodes with scene images")
    parser.add_argument("--clips", help="comma-separated local POV MP4 clips")
    parser.add_argument("--bgm", help="optional BGM mp3 path")
    parser.add_argument("--no-bgm", action="store_true", help="disable background music")
    parser.add_argument("--output", help="override output MP4 path (single episode mode)")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    episodes = load_episodes()

    if args.all_ready:
        targets = [ep for ep in episodes if discover_scene_media(ep["id"])]
        if not targets:
            print("No episodes with scene media found.", file=sys.stderr)
            return 1
        for ep in targets:
            print(f"Rendering {ep['id']} — {ep['title']}...")
            out = render_episode(
                ep,
                bgm_path=Path(args.bgm) if args.bgm else None,
                disable_bgm=args.no_bgm,
            )
            dur = probe_duration(out)
            size_mb = out.stat().st_size / (1024 * 1024)
            print(f"  -> {out} ({dur:.2f}s, {size_mb:.2f} MB)")
        return 0

    if not args.episode:
        print("Error: specify --episode <id> or --all-ready.", file=sys.stderr)
        return 2

    ep = find_episode(args.episode, episodes)
    local_clips = None
    if args.clips:
        local_clips = [Path(p.strip()) for p in args.clips.split(",") if p.strip()]
    out = render_episode(
        ep,
        output_path=Path(args.output) if args.output else None,
        local_clips=local_clips,
        bgm_path=Path(args.bgm) if args.bgm else None,
        disable_bgm=args.no_bgm,
    )
    dur = probe_duration(out)
    size_mb = out.stat().st_size / (1024 * 1024)
    print(f"Rendered: {out} ({dur:.2f}s, {size_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
