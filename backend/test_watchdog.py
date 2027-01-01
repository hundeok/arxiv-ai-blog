import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import watchdog as w


class WatchdogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.now = datetime.now(timezone.utc)

    def test_backup_age_and_bytes(self):
        sha = "a" * 40
        folder = self.root / sha
        folder.mkdir()
        archive = folder / "source.zip"
        archive.write_bytes(b"ok")
        data = dict(commit=sha, bytes=2, sha256=hashlib.sha256(b"ok").hexdigest())
        (folder / "manifest.json").write_text(json.dumps(data))
        (self.root / "check.log").write_text(json.dumps(dict(data, checked_at=self.now.isoformat())))
        self.assertTrue(w.backup_ok(self.root, self.now))
        for hours in (-1, 31):
            self.assertFalse(w.backup_ok(self.root, self.now + timedelta(hours=hours)))
        archive.write_bytes(b"no")
        self.assertFalse(w.backup_ok(self.root, self.now))

    @patch.object(w, "fetch", side_effect=OSError())
    def test_independent(self, fetch):
        self.assertEqual(set(w.check(self.root, self.now)), {"GitHub", "운영 사이트", "백업"})
        self.assertEqual(fetch.call_count, 2)

    @patch.object(w, "notify", side_effect=[OSError(), None, None])
    def test_retry_deduplicate_recover(self, notify):
        for problems in ([], ["GitHub"], ["GitHub"], ["GitHub"], [], []):
            w.record(self.root, self.now, problems)
        self.assertEqual(notify.call_count, 3)
        notify.assert_called_with("전체 정상 복구")
