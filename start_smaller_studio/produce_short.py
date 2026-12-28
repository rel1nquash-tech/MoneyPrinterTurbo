#!/usr/bin/env python3
"""Start Smaller Studio CLI wrapper for MoneyPrinterTurbo.

Stdlib-only helper that maps the branded Start Smaller Studio preset,
high-retention system prompt, and 10-episode Shorts pack onto repo-root
``cli.py`` without importing optional third-party app dependencies.
"""

from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

KIT_DIR = Path(__file__).resolve().parent
REPO_ROOT = KIT_DIR.parent
DEFAULT_PRESET_PATH = KIT_DIR / "preset.json"
DEFAULT_PROMPT_PATH = KIT_DIR / "prompts" / "system_prompt.txt"
DEFAULT_EPISODES_PATH = KIT_DIR / "shorts_10_pack.json"
DEFAULT_QUEUE_PATH = KIT_DIR / "upload_queue.md"
ROOT_CLI_PATH = REPO_ROOT / "cli.py"

VALID_VIDEO_SOURCES = ("pexels", "pixabay", "coverr", "local")
VALID_STOP_AT = ("script", "terms", "audio", "subtitle", "materials", "video")


def load_preset(path: Path = DEFAULT_PRESET_PATH) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Preset file must contain a JSON object: {path}")
    return data


def load_system_prompt(path: Path = DEFAULT_PROMPT_PATH) -> str:
    return path.read_text(encoding="utf-8").strip()


def load_episodes(path: Path = DEFAULT_EPISODES_PATH) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict) and isinstance(data.get("episodes"), list):
        return data["episodes"]
    if isinstance(data, list):
        return data
    raise ValueError(f"Episodes file must contain an 'episodes' list: {path}")


def find_episode(identifier: str | int, episodes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    items = episodes if episodes is not None else load_episodes()
    raw = str(identifier).strip().lower()
    if raw.isdigit():
        normalized = f"ep{int(raw):02d}"
    elif raw.startswith("ep") and raw[2:].isdigit():
        normalized = f"ep{int(raw[2:]):02d}"
    else:
        normalized = raw

    for episode in items:
        if str(episode.get("id", "")).strip().lower() == normalized:
            return episode
    available = ", ".join(str(ep.get("id", "")) for ep in items)
    raise ValueError(f"Unknown episode {identifier!r}. Available: {available}")


def _clean_local_clips(local_clips: str | None) -> str:
    if not local_clips:
        return ""
    parts = [part.strip() for part in local_clips.split(",") if part.strip()]
    return ",".join(parts)


def _format_transition_mode(mode: str | None) -> str:
    mapping = {
        None: "none",
        "": "none",
        "none": "none",
        "Shuffle": "shuffle",
        "FadeIn": "fade-in",
        "FadeOut": "fade-out",
        "SlideIn": "slide-in",
        "SlideOut": "slide-out",
    }
    if mode in mapping:
        return mapping[mode]
    return str(mode).strip().lower()


def build_cli_args(
    preset: dict[str, Any],
    episode: dict[str, Any] | None = None,
    subject: str | None = None,
    system_prompt: str = "",
    local_clips: str | None = None,
    video_source: str | None = None,
    voice_name: str | None = None,
    stop_at: str = "video",
) -> list[str]:
    if episode is None and not (subject or "").strip():
        raise ValueError("Provide either an episode or a custom subject.")
    if stop_at not in VALID_STOP_AT:
        raise ValueError(f"Unsupported stop_at {stop_at!r}. Must be one of: {', '.join(VALID_STOP_AT)}")

    cleaned_clips = _clean_local_clips(local_clips)
    if cleaned_clips:
        resolved_source = "local"
    else:
        resolved_source = (video_source or preset.get("video_source") or "pexels").strip().lower()

    if resolved_source not in VALID_VIDEO_SOURCES:
        raise ValueError(
            f"Unsupported video_source {resolved_source!r}. Must be one of: {', '.join(VALID_VIDEO_SOURCES)}"
        )

    if resolved_source == "local" and not cleaned_clips:
        raise ValueError("--local-clips is required when --video-source is 'local'.")
    if resolved_source == "local" and stop_at == "terms":
        raise ValueError("--stop-at terms cannot be used with local video materials.")

    is_local = resolved_source == "local"
    video_subject = episode["title"] if episode is not None else str(subject).strip()

    args = [
        "--video-subject",
        video_subject,
        "--video-aspect",
        str(preset.get("video_aspect", "9:16")),
        "--video-language",
        str(preset.get("video_language", "en")),
        "--paragraph-number",
        str(int(preset.get("paragraph_number", 1))),
        "--video-source",
        resolved_source,
        "--stop-at",
        stop_at,
    ]

    if episode is not None:
        args.extend(["--video-script", str(episode["spoken_script"]).strip()])
        if not is_local and episode.get("broll_search_terms"):
            terms = ",".join(str(term).strip() for term in episode["broll_search_terms"] if str(term).strip())
            if terms:
                args.extend(["--video-terms", terms])
    elif system_prompt.strip():
        args.extend(["--custom-system-prompt", system_prompt.strip()])

    if is_local:
        args.extend(["--video-materials", cleaned_clips])

    concat_mode = preset.get("video_concat_mode")
    if concat_mode:
        args.extend(["--video-concat-mode", str(concat_mode)])

    if preset.get("match_materials_to_script") and not is_local:
        args.append("--match-materials-to-script")

    if preset.get("video_clip_duration") is not None:
        args.extend(["--video-clip-duration", str(int(preset["video_clip_duration"]))])

    transition = _format_transition_mode(preset.get("video_transition_mode"))
    args.extend(["--video-transition-mode", transition])

    resolved_voice = (voice_name or preset.get("voice_name") or "").strip()
    if resolved_voice:
        args.extend(["--voice-name", resolved_voice])

    if preset.get("voice_volume") is not None:
        args.extend(["--voice-volume", str(preset["voice_volume"])])
    if preset.get("voice_rate") is not None:
        args.extend(["--voice-rate", str(preset["voice_rate"])])

    bgm_type = preset.get("bgm_type")
    if bgm_type is not None:
        args.extend(["--bgm-type", str(bgm_type) if str(bgm_type).strip() else "none"])
    if preset.get("bgm_volume") is not None:
        args.extend(["--bgm-volume", str(preset["bgm_volume"])])

    if preset.get("subtitle_enabled", True):
        args.append("--subtitle-enabled")
        if preset.get("font_name"):
            args.extend(["--font-name", str(preset["font_name"])])
        if preset.get("subtitle_position"):
            args.extend(["--subtitle-position", str(preset["subtitle_position"])])
        if preset.get("subtitle_position") == "custom" and preset.get("custom_position") is not None:
            args.extend(["--custom-position", str(preset["custom_position"])])
        if preset.get("text_fore_color"):
            args.extend(["--text-fore-color", str(preset["text_fore_color"])])
        if preset.get("font_size") is not None:
            args.extend(["--font-size", str(int(preset["font_size"]))])
        if preset.get("stroke_color"):
            args.extend(["--stroke-color", str(preset["stroke_color"])])
        if preset.get("stroke_width") is not None:
            args.extend(["--stroke-width", str(int(preset["stroke_width"]))])

        if preset.get("subtitle_background_enabled"):
            args.append("--subtitle-background-enabled")
            if preset.get("subtitle_background_color"):
                args.extend(["--subtitle-background-color", str(preset["subtitle_background_color"])])
            if preset.get("rounded_subtitle_background"):
                args.append("--rounded-subtitle-background")
            else:
                args.append("--no-rounded-subtitle-background")
        else:
            args.append("--no-subtitle-background-enabled")
    else:
        args.append("--no-subtitle-enabled")

    return args


def _format_command(cli_args: list[str]) -> str:
    return " ".join(shlex.quote(part) for part in ["python3", "cli.py", *cli_args])


def _render_episode_card(episode: dict[str, Any], cli_args: list[str]) -> str:
    shots = "\n".join(f"  - {shot}" for shot in episode.get("original_pov_shots", []))
    word_count = len(str(episode.get("spoken_script", "")).split())
    return (
        f"=== {episode['id'].upper()} | {episode.get('recommended_day', '')} ===\n"
        f"Title ({len(episode['title'])} chars): {episode['title']}\n"
        f"Playlist: {episode.get('playlist', '')}\n"
        f"Related Video: {episode.get('related_video_url', '')}\n"
        f"Script Words: {word_count}\n"
        f"\nScript:\n{episode['spoken_script']}\n"
        f"\nDescription:\n{episode['description']}\n"
        f"\nPinned Comment:\n{episode['pinned_comment']}\n"
        f"\nOriginal POV Shot List (YPP-safe):\n{shots}\n"
        f"\nCLI Command:\n{_format_command(cli_args)}\n"
    )


def export_upload_queue(
    episodes: list[dict[str, Any]],
    output_path: Path = DEFAULT_QUEUE_PATH,
    preset: dict[str, Any] | None = None,
) -> Path:
    active_preset = preset if preset is not None else load_preset()
    lines = [
        "# Start Smaller Studio — 4-Week Shorts Upload Queue",
        "",
        "Generated automatically by `start_smaller_studio/produce_short.py --export-queue`.",
        "",
    ]

    for episode in episodes:
        stock_args = build_cli_args(active_preset, episode=episode)
        local_hint_args = build_cli_args(
            active_preset,
            episode=episode,
            local_clips="clip1.mp4,clip2.mp4,clip3.mp4,clip4.mp4",
        )
        word_count = len(str(episode.get("spoken_script", "")).split())
        lines.extend(
            [
                f"## {episode['id'].upper()} — {episode['title']}",
                f"- **Schedule:** {episode.get('recommended_day', '')}",
                f"- **Playlist:** {episode.get('playlist', '')}",
                f"- **Related Video:** {episode.get('related_video_url', '')}",
                f"- **Word Count:** {word_count} words (~{round(word_count / 2.7)}s at 1.08x)",
                "",
                "### Spoken Script",
                f"> {episode['spoken_script']}",
                "",
                "### Original POV Shots (Recommended for YPP Safety)",
            ]
        )
        for shot in episode.get("original_pov_shots", []):
            lines.append(f"- [ ] {shot}")
        lines.extend(
            [
                "",
                "### YouTube Description",
                "```text",
                episode["description"],
                "```",
                "",
                "### Pinned Comment",
                f"> {episode['pinned_comment']}",
                "",
                "### MoneyPrinterTurbo CLI (Stock B-roll Mode)",
                "```bash",
                _format_command(stock_args),
                "```",
                "",
                "### MoneyPrinterTurbo CLI (Original POV Clips Mode)",
                "```bash",
                _format_command(local_hint_args),
                "```",
                "",
                "---",
                "",
            ]
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Produce Start Smaller Studio Shorts with MoneyPrinterTurbo presets"
    )
    parser.add_argument("--list", action="store_true", help="list all episodes in shorts_10_pack.json")
    parser.add_argument("--episode", help="episode id (e.g. ep01 or 1)")
    parser.add_argument("--subject", help="custom video subject using the Start Smaller Studio system prompt")
    parser.add_argument(
        "--local-clips",
        help="comma-separated local POV video paths (switches to --video-source local and omits --video-terms)",
    )
    parser.add_argument("--video-source", choices=VALID_VIDEO_SOURCES, help="override video source")
    parser.add_argument("--voice-name", help="override TTS voice name")
    parser.add_argument("--stop-at", choices=VALID_STOP_AT, default="video", help="MoneyPrinterTurbo stop stage")
    parser.add_argument("--dry-run", action="store_true", help="print CLI command and publishing card without running cli.py")
    parser.add_argument(
        "--export-queue",
        nargs="?",
        const=str(DEFAULT_QUEUE_PATH),
        metavar="PATH",
        help="export the 4-week upload queue markdown (default: start_smaller_studio/upload_queue.md)",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    preset = load_preset()
    episodes = load_episodes()

    if args.list:
        for ep in episodes:
            words = len(str(ep.get("spoken_script", "")).split())
            print(f"{ep['id']} | {ep.get('recommended_day', ''):<18} | {words:>2}w | {ep['title']}")
        return 0

    if args.export_queue is not None:
        out_path = export_upload_queue(episodes, Path(args.export_queue), preset=preset)
        print(f"Exported upload queue to: {out_path}")
        return 0

    if bool(args.episode) == bool(args.subject):
        print("Error: specify exactly one of --episode or --subject (or use --list / --export-queue).", file=sys.stderr)
        return 2

    try:
        if args.episode:
            episode = find_episode(args.episode, episodes)
            system_prompt = ""
        else:
            episode = None
            system_prompt = load_system_prompt()

        cli_args = build_cli_args(
            preset=preset,
            episode=episode,
            subject=args.subject,
            system_prompt=system_prompt,
            local_clips=args.local_clips,
            video_source=args.video_source,
            voice_name=args.voice_name,
            stop_at=args.stop_at,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        if episode is not None:
            print(_render_episode_card(episode, cli_args))
        else:
            print(f"Custom Subject: {args.subject}")
            print(f"CLI Command:\n{_format_command(cli_args)}")
        return 0

    cmd = [sys.executable, str(ROOT_CLI_PATH), *cli_args]
    completed = subprocess.run(cmd, cwd=str(REPO_ROOT), check=False)
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
