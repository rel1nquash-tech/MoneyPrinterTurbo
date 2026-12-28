import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
REPO_ROOT = KIT_DIR.parent
sys.path.insert(0, str(KIT_DIR))

import produce_short  # noqa: E402


def _flag_value(args: list[str], flag: str) -> str:
    idx = args.index(flag)
    return args[idx + 1]


class TestStartSmallerStudioKit(unittest.TestCase):
    def setUp(self) -> None:
        self.preset = produce_short.load_preset()
        self.episodes = produce_short.load_episodes()
        self.system_prompt = produce_short.load_system_prompt()

    def test_preset_references_valid_font_voice_and_settings(self) -> None:
        font_path = REPO_ROOT / "resource" / "fonts" / self.preset["font_name"]
        self.assertTrue(font_path.is_file(), f"Missing font file: {font_path}")

        voices_path = REPO_ROOT / "app" / "services" / "data" / "azure_voices.json"
        voices = json.loads(voices_path.read_text(encoding="utf-8"))
        voice_name = self.preset["voice_name"]
        base_name, gender = voice_name.rsplit("-", 1)
        self.assertTrue(
            any(v["name"] == base_name and v["gender"] == gender for v in voices),
            f"Voice {voice_name!r} not found in azure_voices.json",
        )

        self.assertEqual(self.preset["video_clip_duration"], 2)
        self.assertIsInstance(self.preset["stroke_width"], int)
        self.assertTrue(self.preset["match_materials_to_script"])
        self.assertTrue(self.preset["rounded_subtitle_background"])
        self.assertTrue(self.system_prompt)

    def test_shorts_pack_quality_invariants(self) -> None:
        self.assertEqual(len(self.episodes), 10)
        ids = [ep["id"] for ep in self.episodes]
        self.assertEqual(len(set(ids)), 10)

        for ep in self.episodes:
            title = ep["title"]
            self.assertLessEqual(len(title), 65, f"Title too long: {title}")
            self.assertNotIn("#shorts", title.lower(), f"Avoid #Shorts in title: {title}")

            script = ep["spoken_script"]
            words = script.split()
            self.assertGreaterEqual(len(words), 45, f"Script too short ({ep['id']}): {len(words)}")
            self.assertLessEqual(len(words), 80, f"Script too long ({ep['id']}): {len(words)}")
            for forbidden in ("*", "#", "[", "]"):
                self.assertNotIn(forbidden, script, f"Forbidden char {forbidden!r} in {ep['id']}")

            self.assertGreaterEqual(len(ep["original_pov_shots"]), 4)
            self.assertGreaterEqual(len(ep["broll_search_terms"]), 4)
            self.assertIn("RLKxsX7w5yc", ep["description"])
            hashtags = [tok for tok in ep["description"].split() if tok.startswith("#")]
            self.assertEqual(len(hashtags), 3, f"Expected 3 hashtags in {ep['id']}: {hashtags}")
            self.assertTrue(ep["pinned_comment"].strip())

    def test_build_cli_args_stock_mode(self) -> None:
        ep = produce_short.find_episode("ep01", self.episodes)
        args = produce_short.build_cli_args(self.preset, episode=ep)

        self.assertEqual(_flag_value(args, "--video-source"), "pexels")
        self.assertEqual(_flag_value(args, "--video-aspect"), "9:16")
        self.assertEqual(_flag_value(args, "--video-clip-duration"), "2")
        self.assertEqual(_flag_value(args, "--stroke-width"), "2")
        self.assertEqual(_flag_value(args, "--font-name"), "BeVietnamPro-Bold.ttf")
        self.assertEqual(_flag_value(args, "--subtitle-background-color"), "#0F1E25")
        self.assertIn("--match-materials-to-script", args)
        self.assertIn("--video-terms", args)
        self.assertIn("--subtitle-background-enabled", args)
        self.assertIn("--rounded-subtitle-background", args)
        self.assertNotIn("--video-materials", args)
        self.assertNotIn("--custom-system-prompt", args)

    def test_build_cli_args_local_clips_mode(self) -> None:
        ep = produce_short.find_episode(1, self.episodes)
        args = produce_short.build_cli_args(
            self.preset,
            episode=ep,
            local_clips=" shot1.mp4 , shot2.mp4 ",
        )

        self.assertEqual(_flag_value(args, "--video-source"), "local")
        self.assertEqual(_flag_value(args, "--video-materials"), "shot1.mp4,shot2.mp4")
        self.assertNotIn("--video-terms", args)
        self.assertNotIn("--match-materials-to-script", args)

        with self.assertRaises(ValueError):
            produce_short.build_cli_args(
                self.preset,
                episode=ep,
                local_clips="shot1.mp4",
                stop_at="terms",
            )

        with self.assertRaises(ValueError):
            produce_short.build_cli_args(
                self.preset,
                episode=ep,
                video_source="local",
            )

    def test_build_cli_args_custom_subject_mode(self) -> None:
        args = produce_short.build_cli_args(
            self.preset,
            subject="Why opening your notebook counts as progress",
            system_prompt=self.system_prompt,
        )
        self.assertEqual(
            _flag_value(args, "--video-subject"),
            "Why opening your notebook counts as progress",
        )
        self.assertEqual(_flag_value(args, "--custom-system-prompt"), self.system_prompt)
        self.assertNotIn("--video-script", args)

    def test_cli_smoke_list_dry_run_and_export_queue(self) -> None:
        list_proc = subprocess.run(
            [sys.executable, str(KIT_DIR / "produce_short.py"), "--list"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(list_proc.returncode, 0, list_proc.stderr)
        self.assertEqual(len(list_proc.stdout.strip().splitlines()), 10)
        self.assertIn("ep01", list_proc.stdout)
        self.assertIn("ep10", list_proc.stdout)

        dry_proc = subprocess.run(
            [sys.executable, str(KIT_DIR / "produce_short.py"), "--episode", "1", "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(dry_proc.returncode, 0, dry_proc.stderr)
        self.assertIn("python3 cli.py", dry_proc.stdout)
        self.assertIn("Your To-Do List Is Why You Can't Start", dry_proc.stdout)
        self.assertIn("RLKxsX7w5yc", dry_proc.stdout)

        with tempfile.TemporaryDirectory() as tmpdir:
            out_file = Path(tmpdir) / "queue.md"
            export_proc = subprocess.run(
                [sys.executable, str(KIT_DIR / "produce_short.py"), "--export-queue", str(out_file)],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(export_proc.returncode, 0, export_proc.stderr)
            content = out_file.read_text(encoding="utf-8")
            self.assertIn("EP01", content)
            self.assertIn("EP10", content)
            self.assertIn("python3 cli.py", content)


if __name__ == "__main__":
    unittest.main()
