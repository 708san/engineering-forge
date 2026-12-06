import hashlib
from pathlib import Path
import tempfile
import unittest
from forge_release_candidate import build_candidate, check_candidate, runtime_entries, RUNTIME, RUNTIME_FILES, MANIFEST

ROOT = Path(__file__).resolve().parents[1]


class ReleaseCandidateTests(unittest.TestCase):
    def test_fixed_assets_and_determinism(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a", Path(d) / "b"
            first = build_candidate(ROOT, "HEAD", a)
            second = build_candidate(ROOT, first["source_commit"], b)
            self.assertEqual(first, second)
            self.assertEqual(check_candidate(a, first["source_commit"], first["manifest_sha256"])["content_check"], "match")
            runtime = runtime_entries((a / RUNTIME).read_bytes(), first["source_commit"])
            self.assertEqual(set(runtime), set(RUNTIME_FILES))
            self.assertNotIn("forge_integrate.py", runtime)
            self.assertNotIn("forge_delivery.py", runtime)
            self.assertNotIn("forge_local_checks.py", runtime)
            with self.assertRaises(ValueError):
                check_candidate(a, "0"*40, first["manifest_sha256"])
            with self.assertRaises(ValueError):
                check_candidate(a, first["source_commit"], "0"*64)
            with self.assertRaises(FileExistsError):
                build_candidate(ROOT, "HEAD", a)
            (a / RUNTIME).write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                check_candidate(a, first["source_commit"], first["manifest_sha256"])

    def test_candidate_asset_uses_same_read_boundary(self):
        import os
        from forge_release_candidate import bounded_read, LIMIT
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            regular = root / "data"
            regular.write_bytes(b"data")
            self.assertEqual(bounded_read(regular), b"data")
            alias = root / "alias"
            alias.symlink_to(regular)
            with self.assertRaisesRegex(ValueError, "regular file"):
                bounded_read(alias)
            with regular.open("wb") as f:
                f.truncate(LIMIT + 1)
            with self.assertRaisesRegex(ValueError, "size limit"):
                bounded_read(regular)
            if hasattr(os, "mkfifo"):
                fifo = root / "fifo"
                os.mkfifo(fifo)
                with self.assertRaisesRegex(ValueError, "regular file"):
                    bounded_read(fifo)
