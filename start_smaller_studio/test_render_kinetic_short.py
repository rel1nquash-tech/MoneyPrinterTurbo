import sys
import unittest
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT_DIR))

import render_kinetic_short as rks  # noqa: E402


class TestRenderKineticShort(unittest.TestCase):
    def test_discover_scene_images_for_week_1(self) -> None:
        for ep_id in ("ep01", "ep02", "ep03"):
            images = rks.discover_scene_images(ep_id)
            self.assertEqual(len(images), 4, f"Expected 4 scenes for {ep_id}, got {images}")
            self.assertTrue(all(p.is_file() for p in images))

    def test_pick_highlight_index_prefers_content_and_numbers(self) -> None:
        self.assertEqual(rks.pick_highlight_index(["the", "60-second", "rule"]), 1)
        self.assertEqual(rks.pick_highlight_index(["your", "to-do", "list"]), 1)
        self.assertEqual(rks.pick_highlight_index(["Comment", "UGLY", "today"]), 1)

    def test_build_caption_chunks_respects_punctuation_limits_and_hook(self) -> None:
        script = "Your to-do list isn't motivating you. It's freezing you! Drop it below."
        events = [
            rks.WordEvent(0.1, 0.3, "Your"),
            rks.WordEvent(0.3, 0.6, "to-do"),
            rks.WordEvent(0.6, 0.9, "list"),
            rks.WordEvent(0.9, 1.2, "isn't"),
            rks.WordEvent(1.2, 1.7, "motivating"),
            rks.WordEvent(1.7, 2.0, "you"),
            rks.WordEvent(2.2, 2.4, "It's"),
            rks.WordEvent(2.4, 2.8, "freezing"),
            rks.WordEvent(2.8, 3.1, "you"),
            rks.WordEvent(3.4, 3.7, "Drop"),
            rks.WordEvent(3.7, 3.9, "it"),
            rks.WordEvent(3.9, 4.3, "below"),
        ]
        chunks = rks.build_caption_chunks(events, script=script)
        self.assertGreaterEqual(len(chunks), 3)
        self.assertTrue(chunks[0].is_hook)
        self.assertFalse(chunks[-1].is_hook)
        for ch in chunks:
            self.assertGreaterEqual(len(ch.words), 1)
            self.assertLessEqual(len(ch.words), 4)
            self.assertLess(ch.start, ch.end)
            self.assertGreaterEqual(ch.highlight_index, 0)
            self.assertLess(ch.highlight_index, len(ch.words))
        # Ensure trailing sentence punctuation was aligned
        joined = " ".join(" ".join(c.words) for c in chunks)
        self.assertIn("you.", joined)
        self.assertIn("you!", joined)
        self.assertIn("below.", joined)

    def test_progress_bar_width_clamps_correctly(self) -> None:
        self.assertEqual(rks.progress_bar_width(-1.0, 20.0, 1080), 0)
        self.assertEqual(rks.progress_bar_width(0.0, 20.0, 1080), 0)
        self.assertEqual(rks.progress_bar_width(10.0, 20.0, 1080), 540)
        self.assertEqual(rks.progress_bar_width(25.0, 20.0, 1080), 1080)
        self.assertEqual(rks.progress_bar_width(5.0, 0.0, 1080), 0)

    def test_normalize_episode_id_and_default_output(self) -> None:
        self.assertEqual(rks.normalize_episode_id(1), "ep01")
        self.assertEqual(rks.normalize_episode_id("EP3"), "ep03")
        ep = rks.find_episode(1)
        self.assertEqual(rks.default_output_path(ep).name, "ep01_your_todo_list_is_why_you_cant_start.mp4")

    def test_discover_scene_media_for_week_2(self) -> None:
        for ep_id in ("ep04", "ep05", "ep06"):
            media = rks.discover_scene_media(ep_id)
            self.assertEqual(len(media), 4, f"Expected 4 MP4 clips for {ep_id}, got {media}")
            self.assertTrue(all(p.is_file() and p.suffix.lower() == ".mp4" for p in media))

    def test_discover_scene_media_for_weeks_3_and_4(self) -> None:
        for ep_id in ("ep07", "ep08", "ep09", "ep10"):
            media = rks.discover_scene_media(ep_id)
            self.assertEqual(len(media), 4, f"Expected 4 MP4 clips for {ep_id}, got {media}")
            self.assertTrue(all(p.is_file() and p.suffix.lower() == ".mp4" for p in media))

    def test_default_output_slugs_for_ep04_to_ep10(self) -> None:
        expected = {
            4: "ep04_delete_your_morning_routine.mp4",
            5: "ep05_stop_cleaning_your_desk.mp4",
            6: "ep06_the_3_word_file_name.mp4",
            7: "ep07_why_you_doomscroll_before_hard_tasks.mp4",
            8: "ep08_never_end_workday_on_finished_task.mp4",
            9: "ep09_close_every_tab_except_one.mp4",
            10: "ep10_i_timed_how_long_starting_takes.mp4",
        }
        for num, filename in expected.items():
            ep = rks.find_episode(num)
            self.assertEqual(rks.default_output_path(ep).name, filename)


if __name__ == "__main__":
    unittest.main()
