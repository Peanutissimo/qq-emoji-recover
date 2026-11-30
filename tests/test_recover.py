from __future__ import annotations

import csv
from pathlib import Path
import shutil
import unittest
from uuid import uuid4

from qq_emoji_recover.detector import detect_format
from qq_emoji_recover.organizer import recover_emoji


GIF_BYTES = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR"
    b"\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
    b"\x1f\x15\xc4\x89"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)
JPG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


class RecoverEmojiTests(unittest.TestCase):
    def test_detects_real_format_from_header(self) -> None:
        self.assertEqual(detect_format(GIF_BYTES).extension, ".gif")
        self.assertEqual(detect_format(PNG_BYTES).extension, ".png")
        self.assertEqual(detect_format(JPG_BYTES).extension, ".jpg")

    def test_recovers_wrong_extension_and_deduplicates(self) -> None:
        test_tmp = Path.cwd() / ".tmp-tests"
        test_tmp.mkdir(exist_ok=True)
        root = test_tmp / uuid4().hex
        root.mkdir()
        try:
            src = root / "Emoji"
            out = root / "RecoveredEmoji"
            src.mkdir()
            (src / "gif_saved_as_jpg.jpg").write_bytes(GIF_BYTES)
            (src / "same_content.tmp").write_bytes(GIF_BYTES)
            (src / "png_saved_as_jpg.jpg").write_bytes(PNG_BYTES)
            (src / "note.txt").write_text("not media", encoding="utf-8")

            stats = recover_emoji([src], out, progress_every=0)

            self.assertEqual(stats.scanned, 4)
            self.assertEqual(stats.recovered, 2)
            self.assertEqual(stats.duplicates, 1)
            self.assertEqual(stats.skipped_unknown, 1)
            self.assertEqual(len(list(out.glob("*.gif"))), 1)
            self.assertEqual(len(list(out.glob("*.png"))), 1)

            with (out / "manifest.csv").open("r", encoding="utf-8-sig", newline="") as file:
                rows = list(csv.DictReader(file))
            statuses = {row["status"] for row in rows}
            self.assertIn("duplicate", statuses)
            self.assertIn("skipped_unknown", statuses)
            nested = src / "export"
            recover_emoji([src], nested, progress_every=0)
            rerun = recover_emoji([src], nested, progress_every=0)
            self.assertEqual(rerun.scanned, 4)
            protected = src / "gif_saved_as_jpg.jpg"
            with self.assertRaises(ValueError):
                recover_emoji([src], out, manifest_path=protected)
            self.assertEqual(protected.read_bytes(), GIF_BYTES)
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
