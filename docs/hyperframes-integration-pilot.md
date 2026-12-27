# HyperFrames integration pilot

Status: design checkpoint only. No runtime integration is enabled by this document.

## Goals

- Keep MoneyPrinterTurbo's current MoviePy/FFmpeg pipeline as the default and fallback.
- Add HyperFrames as an opt-in visual layer for animated titles, section labels, callouts, charts, and end cards.
- Make the first pilot reproducible on Windows and in CI without requiring a HeyGen account or paid cloud rendering.
- Never upload or publish automatically during the pilot.

## Verified current pipeline

The existing task flow in `app/services/task.py` generates the script, search terms, narration, subtitles, downloads/prepares footage, then calls `video.combine_videos(...)` and `video.generate_video(...)`. The current renderer is MoviePy-based and writes the final MP4. The repository's CI compiles the Python sources and runs deterministic unittest modules.

## Proposed integration boundary

1. Leave `generate_final_videos` and `video.generate_video` unchanged for the default path.
2. Add a small isolated HyperFrames service that:
   - checks that Node.js and the HyperFrames CLI are available;
   - creates a task-local HTML composition and data file (never writes into shared project assets);
   - invokes the CLI with an argument array (no shell interpolation), bounded timeout, captured logs, and task-local working directory;
   - validates the produced overlay file before it can be used.
3. Render a transparent WebM overlay (RGBA) containing only the new motion graphics. Keep the existing footage, narration, music, and subtitle path intact for the first iteration.
4. Composite the overlay over the existing MP4 with FFmpeg into a new output file. Do not overwrite the original `final-N.mp4`; retain it as the fallback and comparison artifact.
5. If HyperFrames is disabled, unavailable, times out, or returns an invalid artifact, preserve the existing successful MPT output and record a clear warning. Do not fail the base video task solely because the optional layer failed.

## Configuration proposal

- `hyperframes_enabled = false` by default.
- Optional executable override for the HyperFrames CLI.
- Explicit render timeout and quality settings with conservative defaults.
- No API keys, HeyGen authentication, cloud render, or network upload required for local rendering.

Configuration names and placement must be checked against the complete config schema before implementation.

## Pilot implementation sequence

1. Inspect the full task model, config handling, FFmpeg helpers, and task output/state conventions.
2. Add unit tests for disabled mode, missing CLI, subprocess failure/timeout, invalid output, and successful output validation. Mock subprocess and filesystem boundaries.
3. Add the isolated adapter and task-local HTML template.
4. Add a guarded post-render stage that writes to a distinct filename and never destroys the base MP4.
5. Add an integration smoke test that is skipped unless Node, HyperFrames, and FFmpeg are installed.
6. Run the existing CI command unchanged, then run a small local 9:16 sample and inspect duration, frame size, alpha overlay, audio preservation, and visual alignment.
7. Compare base and enhanced outputs before enabling the option for the first channel pilot.

## Acceptance criteria

- Default configuration produces the same output path and behavior as before.
- Missing HyperFrames never blocks ordinary video generation.
- No task can write outside its task directory through generated paths.
- The original MP4 remains available after every optional-render failure.
- Enhanced output has the expected dimensions, frame rate, duration, and audio stream.
- Logs identify whether the enhanced output was produced or the base output was retained.

## Explicitly out of scope for the first pilot

- Replacing MoviePy or the current footage pipeline.
- Replacing the existing TTS, BGM, or subtitle providers.
- Cloud rendering, HeyGen account integration, automatic publishing, or scheduled uploads.
- Changing the channel's content strategy or publishing without final human approval.
