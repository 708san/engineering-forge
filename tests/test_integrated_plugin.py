import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from forge_plugin import integrated, remote_config, INNER, META
from forge_release_candidate import build_candidate, PACKAGE, INTEGRATED, check_candidate
from forge_sources import PREFIX, committed_blob

ROOT = Path(__file__).resolve().parents[1]


class PluginTests(unittest.TestCase):
    def test_identical_skills_and_explicit_local_configuration(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "candidate"
            meta = build_candidate(ROOT, "HEAD", dest)
            commit = meta["source_commit"]
            check_candidate(dest, commit, meta["manifest_sha256"])
            with zipfile.ZipFile(dest / PACKAGE) as source, zipfile.ZipFile(dest / INTEGRATED) as local:
                for name in source.namelist():
                    if name.startswith(PREFIX):
                        self.assertEqual(source.read(name), local.read(name))
                self.assertEqual(local.read(INNER), (dest / PACKAGE).read_bytes())
                self.assertEqual(json.loads(local.read("plugin.json"))["version"], json.loads(source.read("plugin.json"))["version"])
                # Compare against the pinned source, not an obsolete release literal.
                # The separate release identity test checks the public tag and entrypoints.
                expected = json.loads(committed_blob(ROOT, commit, "distribution/plugin.json"))["version"]
                self.assertEqual(json.loads(source.read("plugin.json"))["version"], expected)
                cfg = json.loads(local.read("mcp.json"))["mcpServers"]["engineering_forge"]
                self.assertEqual(cfg["type"], "stdio")
                self.assertIn(commit, cfg["args"])
                self.assertIn(meta["files"][PACKAGE], cfg["args"])
                self.assertNotIn("env", cfg)
                self.assertFalse(json.loads(local.read(META))["host_verified"])
                self.assertNotIn("server/forge_delivery.py", local.namelist())
            data = integrated(dest / PACKAGE, commit, meta["files"][PACKAGE],
                              remote_url="https://forge.example.invalid/v1/mcp")
            with zipfile.ZipFile(io.BytesIO(data)) as remote, zipfile.ZipFile(dest / PACKAGE) as source:
                for name in source.namelist():
                    if name.startswith(PREFIX):
                        self.assertEqual(source.read(name), remote.read(name))
                self.assertFalse(any(p.startswith("server/") for p in remote.namelist()))
                self.assertFalse(json.loads(remote.read(META))["endpoint_verified"])
                self.assertEqual(json.loads(remote.read("mcp.json"))["mcpServers"]["engineering_forge"]
                                 ["extensions"]["com.openai"]["auth"], {"type":"oauth"})

    def test_invalid_remote_url_rejected(self):
        for url in ("http://example.invalid/mcp", "https://user:pass@example.invalid/mcp",
                    "https://example.invalid/mcp?secret=a", "https://example.invalid/mcp#x",
                    "https://example.invalid/foo", "https://{tenant}.example.invalid/mcp"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                remote_config(url)
