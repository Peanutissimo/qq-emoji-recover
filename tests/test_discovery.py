from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch
from uuid import uuid4

from qq_emoji_recover.cli import main


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path.cwd() / ".tmp-tests" / uuid4().hex
        self.accounts = self.root / "Tencent Files"
        self.emoji = self.accounts / "123" / "nt_qq" / "nt_data" / "Emoji"
        self.received = self.emoji / "emoji-recv"
        self.received.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.root)
        self.out = self.root / "export"

    def test_list_default_paths_without_prompt_or_export(self):
        legacy = self.accounts / "456" / "Image"
        legacy.mkdir(parents=True)
        (self.accounts / "other" / "Image").mkdir(parents=True)
        with patch("qq_emoji_recover.cli.documents_dir", return_value=self.root), redirect_stdout(StringIO()) as output:
            self.assertEqual(main(["--list-paths", "-o", str(self.out)]), 0)
        self.assertEqual(output.getvalue().splitlines(), [str(self.emoji), str(legacy)])
        self.assertFalse(self.out.exists())

    def test_select_and_export_only_received(self):
        payload = b"GIF89a" + b"example"
        (self.received / "wrong.jpg").write_bytes(payload)
        (self.emoji / "other.gif").write_bytes(payload + b"other")
        with patch("builtins.input", side_effect=["invalid", "1", "2", "y"]), redirect_stdout(StringIO()):
            self.assertEqual(main(["--qq-root", str(self.accounts), "-o", str(self.out)]), 0)
        self.assertEqual([p.read_bytes() for p in self.out.glob("*.gif")], [payload])

    def test_manual_path_and_cancel(self):
        args = ["--qq-root", str(self.root / "missing"), "-o", str(self.out)]
        with patch("builtins.input", side_effect=["1", str(self.received), "n"]), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(main(args), 0)
        self.assertFalse(self.out.exists())
