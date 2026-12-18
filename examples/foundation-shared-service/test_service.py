import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from service import create_v1, version, migrate, v1_read, v1_write, v2_read, v2_write


class ProductContract(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "local.db"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(lambda: self.db.close())
        create_v1(self.db)
        v1_write(self.db, "alice", "same", "a")
        v1_write(self.db, "bob", "same", "b")

    def test_owner_boundary_before_and_after_migration(self):
        for migrated in (False, True):
            if migrated:
                migrate(self.db)
            self.assertEqual(v1_read(self.db, "alice", "same"), "a")
            self.assertEqual(v1_read(self.db, "bob", "same"), "b")
            self.assertIsNone(v1_read(self.db, "unknown", "same"))
            v1_write(self.db, "alice", "same", "a2")
            self.assertEqual(v1_read(self.db, "bob", "same"), "b")
            v1_write(self.db, "alice", "same", "a")
        self.assertIsNone(v2_read(self.db, "unknown", "same"))
        v2_write(self.db, "alice", "same", "a3", "new")
        self.assertEqual(v2_read(self.db, "bob", "same"), ("b", ""))

    def test_old_and_new_clients_and_repeated_migration(self):
        migrate(self.db)
        self.assertEqual(version(self.db), 2)
        self.assertEqual(v2_read(self.db, "alice", "same"), ("a", ""))
        v2_write(self.db, "alice", "same", "new", "label")
        self.assertEqual(v1_read(self.db, "alice", "same"), "new")
        v1_write(self.db, "alice", "same", "old-update")
        self.assertEqual(v2_read(self.db, "alice", "same"), ("old-update", "label"))
        v1_write(self.db, "alice", "another", "old-insert")
        self.assertEqual(v2_read(self.db, "alice", "another"), ("old-insert", ""))
        migrate(self.db)
        self.assertEqual(v2_read(self.db, "alice", "same"), ("old-update", "label"))

    def test_failure_after_ddl_restores_old_schema_and_data(self):
        with self.assertRaisesRegex(RuntimeError, "injected failure"):
            migrate(self.db, fail_after_ddl=True)
        self.db.close()
        self.db = sqlite3.connect(self.path)
        self.assertEqual(version(self.db), 1)
        self.assertEqual([r[1] for r in self.db.execute("PRAGMA table_info(items)")],
                         ["owner", "item", "body"])
        self.assertEqual(v1_read(self.db, "alice", "same"), "a")
        self.assertEqual(v1_read(self.db, "bob", "same"), "b")
        migrate(self.db)
        self.assertEqual(v2_read(self.db, "alice", "same"), ("a", ""))


if __name__ == "__main__":
    unittest.main()
