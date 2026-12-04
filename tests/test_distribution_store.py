from pathlib import Path
import sys
import tempfile
import tomllib
import unittest

from forge_distribution_store import stage, inspect_version, launch_config, codex_toml, select_version, MARKER
from forge_release_candidate import build_candidate, RUNTIME_FILES, PACKAGE
from forge_sources import SOURCE_FILES
from forge_integrate import git

ROOT = Path(__file__).resolve().parents[1]


def two_candidates(root):
    repo = root / "source"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    for name in set(SOURCE_FILES) | set(RUNTIME_FILES):
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "fixture 1")
    a = build_candidate(repo, "HEAD", root / "candidate-a")
    with (repo / "START.md").open("a", encoding="utf-8") as f:
        f.write("\nSynthetic second version.\n")
    git(repo, "add", "START.md")
    git(repo, "commit", "-qm", "fixture 2")
    b = build_candidate(repo, "HEAD", root / "candidate-b")
    return a, b


class StoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.a, cls.b = two_candidates(cls.root)

    def new_store(self):
        tmp = tempfile.TemporaryDirectory(dir=self.root)
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def add(self, store, which):
        meta = self.a if which == "a" else self.b
        commit, digest = meta["source_commit"], meta["manifest_sha256"]
        stage(store, self.root / ("candidate-" + which), commit, digest)
        return commit, digest

    def test_parallel_versions_and_config(self):
        store = self.new_store()
        a, ad = self.add(store, "a")
        b, bd = self.add(store, "b")
        self.assertNotEqual(a, b)
        self.assertEqual(select_version(b, a), a)
        self.assertEqual(select_version(b), b)
        configs = []
        for commit, digest in [(a, ad), (b, bd)]:
            config = launch_config(store, commit, digest, sys.executable)
            parsed = tomllib.loads(codex_toml(config, commit))["mcp_servers"]
            self.assertIn(commit, next(iter(parsed)))
            self.assertEqual(next(iter(parsed.values()))["args"], config["args"])
            self.assertIn(commit, config["args"])
            configs.append(config)
        self.assertNotEqual(configs[0]["cwd"], configs[1]["cwd"])
        with self.assertRaises(FileExistsError):
            stage(store, self.root / "candidate-a", a, ad)
        with self.assertRaises(ValueError):
            launch_config(store, a, bd, sys.executable)
        with self.assertRaises(ValueError):
            launch_config(store, a, ad, "python")
        with self.assertRaises(ValueError):
            select_version("current", a)

    def test_tamper_or_incomplete_blocks_configuration(self):
        store = self.new_store()
        a, ad = self.add(store, "a")
        p = store / a / "runtime" / "forge_mcp.py"
        p.write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            launch_config(store, a, ad, sys.executable)
        b, bd = self.add(store, "b")
        (store / b / MARKER).unlink()
        with self.assertRaises(ValueError):
            inspect_version(store, b, bd)

    def test_symlink_and_extra_entry(self):
        store = self.new_store()
        a, ad = self.add(store, "a")
        p = store / a / "runtime" / "forge_mcp.py"
        data = p.read_bytes()
        target = store / "outside.py"
        target.write_bytes(data)
        p.unlink()
        p.symlink_to(target)
        with self.assertRaises(ValueError):
            inspect_version(store, a, ad)
        p.unlink()
        p.write_bytes(data)
        (store / a / "runtime" / "extra.py").write_bytes(b"extra")
        with self.assertRaises(ValueError):
            inspect_version(store, a, ad)
