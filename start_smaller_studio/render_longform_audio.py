#!/usr/bin/env python3
"""Synthesize broadcast-ready narration MP3, ducked BGM mix, YouTube SRT captions,
and audio-verified chapter timestamps for Start Smaller Studio long-form videos.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

KIT_DIR = Path(__file__).resolve().parent
REPO_ROOT = KIT_DIR.parent
SCRIPTS_DIR = KIT_DIR / "longform_scripts"
OUTPUT_DIR = KIT_DIR / "longform_audio"
SONGS_DIR = REPO_ROOT / "resource" / "songs"

VOICE_DEFAULT = "en-US-AndrewMultilingualNeural"
VOICE_RATE_DEFAULT = "+4%"
CHAPTER_GAP_S = 0.75
BGM_VOLUME = 0.07

CHAPTER_HEADER_RE = re.compile(
    r"^###\s+`\[(?:\d{1,2}:\d{2})\]`\s+Chapter\s+\d+\s+[—-]\s+(.+?)\s*$"
)


@dataclass(frozen=True)
class ChapterScript:
    index: int
    title: str
    spoken_text: str


@dataclass(frozen=True)
class WordEvent:
    start: float
    end: float
    text: str


LONGFORM_TARGETS = {
    "lf01": {
        "script": SCRIPTS_DIR / "lf01_tested_5_anti_procrastination_rules.md",
        "bgm": SONGS_DIR / "output004.mp3",
    },
    "lf02": {
        "script": SCRIPTS_DIR / "lf02_the_blank_page_cure.md",
        "bgm": SONGS_DIR / "output005.mp3",
    },
}


def _clean_spoken_line(line: str) -> str:
    text = line.strip()
    if text.startswith("- "):
        text = text[2:].strip()
    # Strip backticks and simple markdown italics/bold markers for clean TTS
    text = text.replace("`", "").replace("*", "")
    # Remove literal bracketed placeholders inside spoken text only if standalone cue
    return re.sub(r"\s+", " ", text).strip()


def parse_longform_script(md_path: Path) -> list[ChapterScript]:
    """Extract ordered chapter titles and clean spoken text from long-form script markdown."""
    raw_lines = md_path.read_text(encoding="utf-8").splitlines()
    chapters: list[ChapterScript] = []
    cur_title: str | None = None
    cur_lines: list[str] = []

    def _flush() -> None:
        nonlocal cur_title, cur_lines
        if cur_title is not None:
            joined = " ".join(part for part in cur_lines if part).strip()
            if joined:
                chapters.append(
                    ChapterScript(
                        index=len(chapters) + 1,
                        title=cur_title,
                        spoken_text=joined,
                    )
                )
        cur_title = None
        cur_lines = []

    for raw in raw_lines:
        stripped = raw.strip()
        m = CHAPTER_HEADER_RE.match(stripped)
        if m:
            _flush()
            cur_title = m.group(1).strip()
            continue
        if cur_title is None:
            continue
        if not stripped or stripped == "---":
            continue
        if stripped.startswith("`[") or stripped.startswith("## "):
            continue
        cleaned = _clean_spoken_line(stripped)
        if cleaned:
            cur_lines.append(cleaned)

    _flush()
    return chapters


def format_srt_timestamp(seconds: float) -> str:
    total_ms = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(total_ms, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def format_chapter_timestamp(seconds: float) -> str:
    total_s = max(0, int(seconds))
    mins, secs = divmod(total_s, 60)
    return f"{mins:02d}:{secs:02d}"


def _clean_word_key(word: str) -> str:
    return re.sub(r"[^a-zA-Z0-9']", "", word).lower()


def _align_punctuation(script: str, word_events: Sequence[WordEvent]) -> list[WordEvent]:
    tokens = script.split()
    aligned: list[WordEvent] = []
    t_idx = 0
    for ev in word_events:
        key = _clean_word_key(ev.text)
        text = ev.text
        for look in range(t_idx, min(t_idx + 5, len(tokens))):
            cand = tokens[look]
            if _clean_word_key(cand) == key:
                text = cand
                t_idx = look + 1
                break
        aligned.append(WordEvent(start=ev.start, end=ev.end, text=text))
    return aligned


def build_srt(
    word_events: Sequence[WordEvent],
    min_words: int = 6,
    max_words: int = 9,
) -> str:
    """Group word timestamps into readable YouTube closed-caption SRT blocks."""
    if not word_events:
        return ""
    blocks: list[list[WordEvent]] = []
    cur: list[WordEvent] = []

    for ev in word_events:
        cur.append(ev)
        has_sentence_end = bool(re.search(r"[.?!]$", ev.text))
        has_pause_punct = bool(re.search(r"[,;:\u2014]$", ev.text))
        if len(cur) >= max_words or (has_sentence_end and len(cur) >= 3) or (has_pause_punct and len(cur) >= min_words):
            blocks.append(cur)
            cur = []

    if cur:
        if len(cur) <= 2 and blocks and len(blocks[-1]) + len(cur) <= max_words + 2:
            blocks[-1].extend(cur)
        else:
            blocks.append(cur)

    lines: list[str] = []
    for idx, grp in enumerate(blocks, start=1):
        start_s = grp[0].start
        end_s = max(start_s + 0.4, grp[-1].end + 0.12)
        if idx < len(blocks):
            end_s = min(end_s, blocks[idx][0].start)
        text = " ".join(w.text for w in grp)
        lines.extend(
            [
                str(idx),
                f"{format_srt_timestamp(start_s)} --> {format_srt_timestamp(end_s)}",
                text,
                "",
            ]
        )
    return "\n".join(lines).strip() + "\n"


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


def synthesize_chapter_audio(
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
                    st = chunk["offset"] / 1e7
                    dur = max(0.05, chunk["duration"] / 1e7)
                    events.append(WordEvent(start=st, end=st + dur, text=chunk["text"]))
        return events

    return asyncio.run(_run())


def render_longform_kit(
    key: str,
    script_path: Path,
    bgm_path: Path,
    output_dir: Path = OUTPUT_DIR,
) -> dict[str, Path]:
    chapters = parse_longform_script(script_path)
    if not chapters:
        raise ValueError(f"No chapters parsed from {script_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    clean_mp3 = output_dir / f"{key}_voice_clean.mp3"
    bgm_mp3 = output_dir / f"{key}_voice_with_bgm.mp3"
    srt_path = output_dir / f"{key}_captions.srt"
    chap_path = output_dir / f"{key}_verified_chapters.txt"

    with tempfile.TemporaryDirectory(prefix=f"sss_{key}_") as td:
        tmp = Path(td)
        silence_mp3 = tmp / "silence.mp3"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=mono",
                "-t", f"{CHAPTER_GAP_S:.2f}",
                "-c:a", "libmp3lame", "-b:a", "192k",
                str(silence_mp3),
            ],
            check=True,
        )

        concat_entries: list[Path] = []
        all_words: list[WordEvent] = []
        chapter_lines: list[str] = []
        cursor = 0.0

        for idx, ch in enumerate(chapters):
            ch_mp3 = tmp / f"ch_{idx + 1:02d}.mp3"
            raw_events = synthesize_chapter_audio(ch.spoken_text, ch_mp3)
            aligned = _align_punctuation(ch.spoken_text, raw_events)
            dur = probe_duration(ch_mp3)

            chapter_lines.append(f"{format_chapter_timestamp(cursor)} {ch.title}")
            for ev in aligned:
                all_words.append(WordEvent(start=cursor + ev.start, end=cursor + ev.end, text=ev.text))

            concat_entries.append(ch_mp3)
            cursor += dur
            if idx + 1 < len(chapters):
                concat_entries.append(silence_mp3)
                cursor += CHAPTER_GAP_S

        concat_txt = tmp / "concat.txt"
        concat_txt.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in concat_entries),
            encoding="utf-8",
        )
        raw_voice = tmp / "raw_voice.mp3"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-c:a", "libmp3lame", "-ar", "48000", "-ac", "1", "-b:a", "192k",
                str(raw_voice),
            ],
            check=True,
        )

        # Broadcast loudness-normalized clean voice track
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(raw_voice),
                "-af", "loudnorm=I=-15:TP=-1.5:LRA=7",
                "-c:a", "libmp3lame", "-ar", "48000", "-ac", "1", "-b:a", "192k",
                str(clean_mp3),
            ],
            check=True,
        )

        total_dur = probe_duration(clean_mp3)
        fade_start = max(0.0, total_dur - 2.0)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(clean_mp3),
                "-stream_loop", "-1", "-i", str(bgm_path),
                "-filter_complex",
                f"[1:a]atrim=0:{total_dur:.3f},volume={BGM_VOLUME},afade=t=out:st={fade_start:.3f}:d=2.0[bgm];"
                "[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=0[aout]",
                "-map", "[aout]",
                "-c:a", "libmp3lame", "-ar", "48000", "-b:a", "192k",
                str(bgm_mp3),
            ],
            check=True,
        )

    srt_path.write_text(build_srt(all_words), encoding="utf-8")
    chap_path.write_text("\n".join(chapter_lines) + "\n", encoding="utf-8")
    return {
        "clean_mp3": clean_mp3,
        "bgm_mp3": bgm_mp3,
        "srt": srt_path,
        "chapters": chap_path,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Produce long-form voice, BGM mix, SRT, and verified chapters.")
    parser.add_argument("--target", choices=tuple(LONGFORM_TARGETS.keys()), help="single target (lf01 or lf02)")
    parser.add_argument("--all", action="store_true", help="render both lf01 and lf02")
    args = parser.parse_args(argv)

    keys = list(LONGFORM_TARGETS.keys()) if args.all else ([args.target] if args.target else [])
    if not keys:
        print("Error: specify --target lf01|lf02 or --all", file=sys.stderr)
        return 2

    for key in keys:
        cfg = LONGFORM_TARGETS[key]
        print(f"Rendering {key.upper()} audio kit from {cfg['script'].name}...")
        outputs = render_longform_kit(key, cfg["script"], cfg["bgm"])
        dur = probe_duration(outputs["bgm_mp3"])
        print(f"  -> {outputs['bgm_mp3'].name} ({dur:.2f}s / {dur / 60:.2f} min)")
        print(f"  -> {outputs['srt'].name}, {outputs['chapters'].name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
