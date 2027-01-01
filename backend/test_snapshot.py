import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
import snapshot


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root / "source.zip"
        self.destination = self.root / "new"
        with zipfile.ZipFile(self.archive, "w") as z:
            z.writestr("paper.md", "본문")
        self.manifest = {"version": 1, "counts": {}, "sha256": snapshot.digest(self.archive)}
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))

    def test_corruption_detected_before_extraction(self):
        with self.archive.open("ab") as f:
            f.write(b"corruption")
        with self.assertRaisesRegex(ValueError, "checksum"):
            snapshot.restore(self.root, self.destination)
        self.assertFalse(self.destination.exists())

    def test_existing_destination_is_never_overwritten(self):
        self.destination.mkdir()
        with self.assertRaises(FileExistsError):
            snapshot.restore(self.root, self.destination)

    def test_incomplete_snapshot_does_not_publish(self):
        with self.assertRaises(FileNotFoundError):
            snapshot.restore(self.root, self.destination)
        self.assertFalse(self.destination.exists())

    def test_unsafe_member_is_rejected(self):
        with zipfile.ZipFile(self.archive, "w") as z:
            z.writestr("../unexpected", "no")
        self.destination.mkdir()
        with self.assertRaises(ValueError):
            snapshot.unpack(self.archive, self.destination)
        self.assertFalse((self.root / "unexpected").exists())

    def test_quota_stop_and_duplicate_preserve_prior_copy(self):
        def fake_git(repo, *args):
            if args[0] == "archive":
                snapshot.shutil.copyfile(self.archive, args[2].split("=", 1)[1])
            return "commit1"
        folder = self.root / "copies"
        with patch.object(snapshot, "git", side_effect=fake_git), patch.object(snapshot, "check", return_value={}):
            first = snapshot.backup(folder, False)
            self.assertEqual(first, snapshot.backup(folder, False))
            with patch.object(snapshot, "LIMIT", 1), patch.object(snapshot, "git", side_effect=(
                    lambda repo, *args: "commit2" if args[0] == "rev-parse" else fake_git(repo, *args))):
                with self.assertRaisesRegex(RuntimeError, "limit"):
                    snapshot.backup(folder, False)
            self.assertEqual(first, snapshot.backup(folder, False))
            self.assertFalse((folder / "commit2").exists())
