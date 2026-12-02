"""Local, synthetic Git integration calibration; not independent AI acceptance."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from forge_integrate import git, plan, stage


class StrategyCalibrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.name", "Calibration")
        git(self.repo, "config", "user.email", "calibration@example.invalid")
        git(self.repo, "config", "commit.gpgsign", "false")
        self.write(self.repo, "producer.py", "def produce():\n    return {'amount': 100}\n")
        self.write(self.repo, "consumer.py", "def consume(row):\n    return row['amount']\n")
        self.write(self.repo, "check.py", "from producer import produce\nfrom consumer import consume\nassert consume(produce()) == 100\n")
        self.commit(self.repo, "base")

    def write(self, repo, name, body):
        (repo / name).write_text(body, encoding="utf-8")

    def commit(self, repo, message):
        git(repo, "add", ".")
        git(repo, "commit", "-qm", message)

    def check(self, repo):
        import sys
        return subprocess.run([sys.executable, "-B", "check.py"], cwd=repo,
                              capture_output=True, text=True, timeout=15)

    def worktree(self, branch):
        dest = self.root / branch
        git(self.repo, "worktree", "add", "-b", branch, str(dest))
        return dest

    def test_semantic_conflict_after_clean_merge_and_revert(self):
        a, b = self.worktree("producer"), self.worktree("consumer")
        self.write(a, "producer.py", "def produce():\n    return {'amount': 100, 'cents': 100}\n")
        self.commit(a, "add compatible field")
        self.write(b, "consumer.py", "def consume(row):\n    return row['amount'] + row.get('cents', 0)\n")
        self.commit(b, "consumer changes fallback")
        self.assertEqual(self.check(a).returncode, 0)
        self.assertEqual(self.check(b).returncode, 0)
        git(self.repo, "merge", "--ff-only", "producer")
        self.assertEqual(self.check(self.repo).returncode, 0)
        git(self.repo, "merge", "--no-ff", "--no-edit", "consumer")
        self.assertNotEqual(self.check(self.repo).returncode, 0)
        git(self.repo, "revert", "-m", "1", "--no-edit", "HEAD")
        self.assertEqual(self.check(self.repo).returncode, 0)
        self.assertIn("cents", (self.repo / "producer.py").read_text())

    def test_text_conflict_abort_preserves_commits(self):
        a, b = self.worktree("first"), self.worktree("second")
        self.write(a, "producer.py", "def produce():\n    return {'amount': 101}\n")
        self.write(b, "producer.py", "def produce():\n    return {'amount': 102}\n")
        self.commit(a, "first edit")
        self.commit(b, "second edit")
        git(self.repo, "merge", "--ff-only", "first")
        before = git(self.repo, "rev-parse", "HEAD")
        with self.assertRaises(ValueError):
            git(self.repo, "merge", "--no-edit", "second")
        self.assertTrue(git(self.repo, "ls-files", "-u"))
        git(self.repo, "merge", "--abort")
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), before)
        self.assertFalse(git(self.repo, "status", "--porcelain"))
        self.assertIn(b"102", git(self.repo, "show", "second:producer.py"))

    def test_stale_candidate_preserves_human_worktree(self):
        candidate = self.root / "candidate"
        candidate.mkdir()
        self.write(candidate, "new.py", "VALUE = 1\n")
        proposed = plan(candidate, self.repo)
        self.write(self.repo, "consumer.py", "# uncommitted human work\n")
        before = (self.repo / "consumer.py").read_bytes()
        with self.assertRaises(ValueError):
            stage(candidate, self.repo, {}, proposed["token"], "forge/stale")
        self.assertEqual((self.repo / "consumer.py").read_bytes(), before)
        self.assertFalse(git(self.repo, "branch", "--list", "forge/stale"))
