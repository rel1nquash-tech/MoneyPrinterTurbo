import sys
import unittest
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT_DIR))

import render_longform_audio as rla  # noqa: E402


class TestRenderLongformAudio(unittest.TestCase):
    def test_parse_lf01_extracts_seven_clean_chapters(self) -> None:
        chapters = rla.parse_longform_script(rla.LONGFORM_TARGETS["lf01"]["script"])
        self.assertEqual(len(chapters), 7)
        self.assertEqual(chapters[0].title, "The 7-Day Scoreboard Setup")
        self.assertEqual(chapters[-1].title, "How to Run Only the Winner Tomorrow")
        for ch in chapters:
            self.assertNotIn("[VISUAL:", ch.spoken_text)
            self.assertNotIn("[ON-SCREEN", ch.spoken_text)
            self.assertNotIn("[END SCREEN:", ch.spoken_text)
            self.assertNotIn("---", ch.spoken_text)
            self.assertGreater(len(ch.spoken_text.split()), 40)

    def test_parse_lf02_keeps_spoken_headings_and_strips_cues(self) -> None:
        chapters = rla.parse_longform_script(rla.LONGFORM_TARGETS["lf02"]["script"])
        self.assertEqual(len(chapters), 6)
        joined = " ".join(ch.spoken_text for ch in chapters)
        self.assertIn("What is actually happening?", joined)
        self.assertIn("Why does it matter right now?", joined)
        self.assertIn("What do we do next?", joined)
        self.assertNotIn("[SCREEN RECORDING:", joined)
        self.assertNotIn("[VISUAL:", joined)

    def test_timestamp_formatters(self) -> None:
        self.assertEqual(rla.format_srt_timestamp(0.0), "00:00:00,000")
        self.assertEqual(rla.format_srt_timestamp(65.432), "00:01:05,432")
        self.assertEqual(rla.format_srt_timestamp(3723.5), "01:02:03,500")
        self.assertEqual(rla.format_chapter_timestamp(0.0), "00:00")
        self.assertEqual(rla.format_chapter_timestamp(125.9), "02:05")

    def test_build_srt_groups_readable_blocks(self) -> None:
        words = [
            rla.WordEvent(0.0, 0.25, "Stop"),
            rla.WordEvent(0.25, 0.5, "staring"),
            rla.WordEvent(0.5, 0.7, "at"),
            rla.WordEvent(0.7, 0.9, "a"),
            rla.WordEvent(0.9, 1.2, "blank"),
            rla.WordEvent(1.2, 1.6, "page."),
            rla.WordEvent(1.8, 2.1, "Rename"),
            rla.WordEvent(2.1, 2.3, "it"),
            rla.WordEvent(2.3, 2.7, "today."),
        ]
        srt = rla.build_srt(words)
        self.assertIn("1\n00:00:00,000 -->", srt)
        self.assertIn("Stop staring at a blank page.", srt)
        self.assertIn("2\n00:00:01,800 -->", srt)
        self.assertIn("Rename it today.", srt)


if __name__ == "__main__":
    unittest.main()
