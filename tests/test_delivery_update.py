import json
from pathlib import Path
import tempfile
import unittest
from forge_delivery import prepare, check_directory, update_status, PACKAGE, DESCRIPTOR
from forge_catalog import Catalog, PackageCatalog

ROOT = Path(__file__).resolve().parents[1]


class DeliveryUpdateTests(unittest.TestCase):
    def test_prepare_verify_and_read_without_git(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "candidate"
            meta = prepare(ROOT, "HEAD", dest)
            commit, digest = meta["source_commit"], meta["package_sha256"]
            result = check_directory(dest, commit, digest)
            self.assertEqual(result["content_check"], "match")
            self.assertFalse(result["installed"])
            p = PackageCatalog(dest / PACKAGE, commit, digest)
            g = Catalog(ROOT, commit)
            self.assertEqual(p.list(commit), g.list(commit))
            self.assertEqual(p.read(commit, "START.md"), g.read(commit, "START.md"))
            self.assertEqual(p.version()["delivery"], "verified_package_snapshot")
            with self.assertRaises(FileExistsError):
                prepare(ROOT, "HEAD", dest)
            with self.assertRaises(ValueError):
                PackageCatalog(dest / PACKAGE, commit, "0"*64)
            with self.assertRaises(ValueError):
                p.read("0"*40, "START.md")
            with self.assertRaises(ValueError):
                p.read(commit, "../secret")
            desc = json.loads((dest / DESCRIPTOR).read_text())
            desc["package"] = "../secret"
            (dest / DESCRIPTOR).write_text(json.dumps(desc))
            with self.assertRaises(ValueError):
                check_directory(dest, commit, digest)

    def test_descriptor_read_boundary(self):
        import os
        from forge_json import MAX_INPUT
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "candidate"
            meta = prepare(ROOT, "HEAD", dest)
            args = (dest, meta["source_commit"], meta["package_sha256"])
            descriptor = dest / DESCRIPTOR
            raw = descriptor.read_bytes()
            outside = Path(d) / "outside.json"
            outside.write_bytes(raw)
            descriptor.unlink()
            descriptor.symlink_to(outside)
            with self.assertRaisesRegex(ValueError, "regular file"):
                check_directory(*args)
            descriptor.unlink()
            descriptor.write_bytes(b"x" * (MAX_INPUT + 1))
            with self.assertRaisesRegex(ValueError, "size limit"):
                check_directory(*args)
            descriptor.unlink()
            if hasattr(os, "mkfifo"):
                os.mkfifo(descriptor)
                with self.assertRaisesRegex(ValueError, "regular file"):
                    check_directory(*args)
                descriptor.unlink()
            descriptor.write_bytes(raw)
            self.assertEqual(check_directory(*args)["content_check"], "match")

    def test_version_comparison_keeps_existing_pin(self):
        a, b = "a"*40, "b"*40
        result = update_status(a, b, a)
        self.assertEqual(result["new_project_candidate"], b)
        self.assertEqual(result["existing_project_version"], a)
        self.assertTrue(result["existing_project_update_requires_review"])
        self.assertFalse(result["remote_current_observed"])
        self.assertFalse(result["project_changed"])
        self.assertEqual(update_status(b, b)["status"], "match")
        with self.assertRaises(ValueError):
            update_status("current", b)


class CurrentObserverTests(unittest.TestCase):
    def test_fixed_endpoint_and_no_credentials(self):
        from forge_delivery import observe_current, CURRENT_URL
        from unittest.mock import MagicMock
        opener = MagicMock()
        response = opener.open.return_value.__enter__.return_value
        response.status = 200
        response.geturl.return_value = CURRENT_URL
        response.headers = {"Date": "test-date"}
        response.read.return_value = json.dumps({"name": "current", "commit": {"sha": "b"*40}}).encode()
        result = observe_current(opener=opener)
        self.assertTrue(result["remote_current_observed"])
        self.assertEqual(result["observed_commit"], "b"*40)
        self.assertFalse(result["release_approval_verified"])
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, CURRENT_URL)
        self.assertNotIn("Authorization", request.headers)
        self.assertNotIn("Cookie", request.headers)
        for bad in ({"name": "main", "commit": {"sha":"b"*40}},
                    {"name": "current", "commit": {"sha":"bad"}}):
            response.read.return_value = json.dumps(bad).encode()
            self.assertFalse(observe_current(opener=opener)["remote_current_observed"])
        response.geturl.return_value = "https://example.invalid"
        self.assertFalse(observe_current(opener=opener)["remote_current_observed"])
        opener.open.side_effect = OSError("network unavailable")
        result = observe_current(opener=opener)
        self.assertFalse(result["remote_current_observed"])
        self.assertIsNone(result["observed_commit"])
