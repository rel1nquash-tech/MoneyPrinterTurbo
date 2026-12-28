#!/usr/bin/env python3
"""Unit tests for start_smaller_studio/render_longform_video.py."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT_DIR))

import render_longform_video as rlv  # noqa: E402


class TestRenderLongformVideo(unittest.TestCase):
    def test_lf01_beats_monotonic_and_full_coverage(self) -> None:
        beats = rlv.build_lf01_beats()
        spans = rlv.validate_beats(beats, rlv.LF01_DURATION)
        self.assertGreaterEqual(len(spans), 25)
        total = sum(d for _, d in spans)
        self.assertAlmostEqual(total, rlv.LF01_DURATION, places=3)
        # All chapter indices covered in non-decreasing order
        ch_indices = [b.chapter_idx for b in beats]
        self.assertEqual(ch_indices, sorted(ch_indices))
        self.assertEqual(set(ch_indices), set(range(len(rlv.LF01_CHAPTERS))))

    def test_lf02_beats_monotonic_and_full_coverage(self) -> None:
        beats = rlv.build_lf02_beats()
        spans = rlv.validate_beats(beats, rlv.LF02_DURATION)
        self.assertGreaterEqual(len(spans), 20)
        total = sum(d for _, d in spans)
        self.assertAlmostEqual(total, rlv.LF02_DURATION, places=3)
        ch_indices = [b.chapter_idx for b in beats]
        self.assertEqual(ch_indices, sorted(ch_indices))
        self.assertEqual(set(ch_indices), set(range(len(rlv.LF02_CHAPTERS))))

    def test_write_ffconcat_repeats_final_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "beat_000.png"
            p2 = Path(td) / "beat_001.png"
            p1.touch()
            p2.touch()
            out = Path(td) / "beats.ffconcat"
            rlv.write_ffconcat([(p1, 12.5), (p2, 7.25)], out)
            lines = out.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(lines[0], "ffconcat version 1.0")
            self.assertEqual(lines[-1], f"file '{p2.resolve()}'")
            self.assertIn("duration 12.500", lines)
            self.assertIn("duration 7.250", lines)

    def test_sample_lf01_and_lf02_frames_render_rgb_1080p(self) -> None:
        lf01_final = rlv.build_lf01_beats()[-3].renderer()
        self.assertEqual(lf01_final.size, (1920, 1080))
        self.assertEqual(lf01_final.mode, "RGB")
        extrema1 = lf01_final.getextrema()
        self.assertTrue(any(hi - lo > 100 for lo, hi in extrema1))

        lf02_doc = rlv.build_lf02_beats()[5].renderer()
        self.assertEqual(lf02_doc.size, (1920, 1080))
        self.assertEqual(lf02_doc.mode, "RGB")
        extrema2 = lf02_doc.getextrema()
        self.assertTrue(any(hi - lo > 100 for lo, hi in extrema2))


if __name__ == "__main__":
    unittest.main()
