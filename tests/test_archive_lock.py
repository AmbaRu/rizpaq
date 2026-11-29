                       

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from core import archive_lock


class TestArchiveLock(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="archive_lock_")
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.base = str(self.dir / "arc.zpaq")
        self.mask = str(self.dir / "arc_????????.zpaq")
        self.part = str(self.dir / "arc_00000001.zpaq")

    def test_base_part_and_mask_share_one_lock_path(self):
        self.assertEqual(
            archive_lock.lock_path_for(self.base),
            archive_lock.lock_path_for(self.mask),
        )
        self.assertEqual(
            archive_lock.lock_path_for(self.base),
            archive_lock.lock_path_for(self.part),
        )

    def test_lock_is_visible_through_another_name(self):
        with archive_lock.archive_lock(self.base):
            self.assertTrue(archive_lock.archive_is_locked(self.mask))
        self.assertFalse(archive_lock.archive_is_locked(self.part))


if __name__ == "__main__":
    unittest.main(verbosity=2)
