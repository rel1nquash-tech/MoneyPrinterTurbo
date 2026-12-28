#!/usr/bin/env python3
"""Unit tests for start_smaller_studio/youtube_studio_sync.py."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime, timezone
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT_DIR))

import youtube_studio_sync as yss  # noqa: E402


class TestYouTubeStudioSync(unittest.TestCase):
    def test_exact_7_unlist_video_ids(self) -> None:
        ids = [v["id"] for v in yss.UNLIST_VIDEOS]
        self.assertEqual(
            ids,
            [
                "TCc3Ms0h_8U",
                "W6VqBSLMchM",
                "uH2-EfYMkIM",
                "X1_W89bVP_U",
                "jinNJEuVOgQ",
                "ZHTGIhVcnrU",
                "MnSLmozpakc",
            ],
        )

    def test_core_upgrade_payload_and_chapters(self) -> None:
        c = yss.CORE_VIDEO_UPGRADE
        self.assertEqual(c["id"], "RLKxsX7w5yc")
        self.assertEqual(c["title"], "The 60-Second Reset That Breaks Procrastination")
        self.assertIn("00:00 The project update you keep putting off", c["description"])
        self.assertIn("03:56 Recap", c["description"])
        self.assertTrue(Path(c["thumbnail"]).exists(), f"missing thumb: {c['thumbnail']}")

    def test_12_existing_shorts_have_no_shorts_hashtag(self) -> None:
        self.assertEqual(len(yss.EXISTING_CORE_SHORTS), 12)
        ids = {s["id"] for s in yss.EXISTING_CORE_SHORTS}
        self.assertEqual(len(ids), 12)
        for s in yss.EXISTING_CORE_SHORTS:
            self.assertNotIn("#shorts", s["title"].lower())
            self.assertLessEqual(len(s["title"]), 100)

    def test_playlists_have_exact_expected_counts(self) -> None:
        self.assertEqual(len(yss.PLAYLIST_SPECS), 2)
        self.assertEqual(yss.PLAYLIST_SPECS[0]["title"], "Break Procrastination (60-Second Resets)")
        self.assertEqual(len(yss.PLAYLIST_SPECS[0]["video_ids"]), 10)
        self.assertEqual(yss.PLAYLIST_SPECS[1]["title"], "Beat the Blank Page (Writing & Focus)")
        self.assertEqual(len(yss.PLAYLIST_SPECS[1]["video_ids"]), 4)

    def test_mwf_schedule_strictly_increasing_utc_iso(self) -> None:
        sched = yss.generate_mwf_schedule(date(2026, 12, 21), 10, publish_hour_utc=14)
        self.assertEqual(len(sched), 10)
        parsed = [datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ") for ts in sched]
        self.assertEqual(parsed, sorted(parsed))
        self.assertEqual(len(set(parsed)), 10)
        for dt in parsed:
            self.assertIn(dt.weekday(), (0, 2, 4))
            self.assertEqual(dt.hour, 14)

    def test_default_upload_privacy_is_private_and_assets_exist(self) -> None:
        plan = yss.build_execution_plan()
        self.assertEqual(len(plan["upload_shorts"]), 10)
        self.assertEqual(len(plan["upload_longform"]), 2)
        for item in plan["upload_shorts"]:
            self.assertEqual(item["status"]["privacyStatus"], "private")
            self.assertTrue(item["exists"], f"missing short mp4: {item['mp4']}")
            self.assertNotIn("#shorts", item["title"].lower())
        for item in plan["upload_longform"]:
            self.assertEqual(item["status"]["privacyStatus"], "private")
            self.assertTrue(item["mp4_exists"], f"missing lf mp4: {item['mp4']}")
            self.assertTrue(item["thumbnail_exists"], f"missing lf thumb: {item['thumbnail']}")
            self.assertTrue(item["captions_exists"], f"missing lf srt: {item['captions_srt']}")

        # Verify LF01 & LF02 verified chapters are embedded in descriptions
        self.assertIn("05:15 How to Run Only the Winner Tomorrow", plan["upload_longform"][0]["description"])
        self.assertIn("02:59 Before vs. After + Your 5-Minute Challenge", plan["upload_longform"][1]["description"])

    def test_cli_dry_run_exits_zero_and_exports_json(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_json = Path(td) / "plan.json"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = yss.main(["--schedule-start", "2026-12-21", "--export-plan", str(out_json)])
            self.assertEqual(rc, 0)
            self.assertTrue(out_json.exists())
            exported = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(len(exported["cleanup_unlist"]), 7)
            self.assertEqual(len(exported["upload_shorts"]), 10)
            self.assertIn("publishAt", exported["upload_shorts"][0]["status"])
            self.assertIn("DRY-RUN", buf.getvalue())

    def test_only_filter_preserves_mwf_slots_and_detects_past_dates(self) -> None:
        full_plan = yss.build_execution_plan(step="upload-shorts", schedule_start=date(2026, 12, 30))
        batch2_plan = yss.build_execution_plan(
            step="upload-shorts",
            schedule_start=date(2026, 12, 30),
            only_ids={"ep06", "ep07", "ep08", "ep09", "ep10"},
        )
        self.assertEqual([x["id"] for x in batch2_plan["upload_shorts"]], ["ep06", "ep07", "ep08", "ep09", "ep10"])
        self.assertEqual(
            batch2_plan["upload_shorts"][0]["status"]["publishAt"],
            full_plan["upload_shorts"][5]["status"]["publishAt"],
        )
        ref = datetime(2026, 12, 28, 22, 0, tzinfo=timezone.utc)
        self.assertEqual(yss.find_past_publish_timestamps(batch2_plan, now_utc=ref), [])
        old_plan = yss.build_execution_plan(
            step="upload-shorts",
            schedule_start=date(2026, 12, 21),
            only_ids={"ep01"},
        )
        self.assertEqual(len(yss.find_past_publish_timestamps(old_plan, now_utc=ref)), 1)


if __name__ == "__main__":
    unittest.main()
