"""Synthetic design/operation calibration, not an independent AI trial."""
from pathlib import Path
import subprocess
import shlex
import sys
import tempfile
import unittest

from forge_catalog import CORE
from forge_sources import REFERENCES
from forge_integrate import git
from forge_target_gate import inspect, sha

ROOT = Path(__file__).resolve().parents[1]


class DesignEffectivenessTests(unittest.TestCase):
    def test_common_guidance_wiring(self):
        path = "bootstrap/design-assurance.md"
        self.assertIn(path, CORE)
        for p in (path, "knowledge/decision-to-operation.md", "evaluation/design-effectiveness.md"):
            self.assertIn(p, REFERENCES)
            self.assertTrue((ROOT / p).is_file())
        for p in ("START.md", "distribution/SKILL.md", "bootstrap/activation.md",
                  "bootstrap/operational-cycle.md", "bootstrap/portable-project.md",
                  "bootstrap/engineering-cycle.md", "USAGE.md", "OPERATE.md",
                  *(".agents/skills/" + s + "/SKILL.md" for s in
                    ("architect-project", "design-method", "design-organization",
                     "design-operations", "review-blueprint"))):
            with self.subTest(path=p):
                self.assertIn("design-assurance.md", (ROOT / p).read_text(encoding="utf-8"))

    def test_core_value_and_preintegration_calibration(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)
            git(target, "init", "-q", "-b", "main")
            git(target, "config", "user.name", "Calibration")
            git(target, "config", "user.email", "calibration@example.invalid")

            def put(name, value):
                (target / name).write_text(value, encoding="utf-8")

            def ref(name):
                return git(target, "rev-parse", name).decode().strip()

            def commit(message):
                git(target, "add", ".")
                git(target, "commit", "-qm", message)
                return ref("HEAD")

            def run_unit():
                return subprocess.run([sys.executable, "-E", "-s", "-B", "test_unit.py"],
                                      cwd=target, capture_output=True, timeout=20)

            # Product's purpose is a lossless export; row-count and zero-value preservation
            # must be checked on the complete output, not just a normal helper call.
            put("DEVELOP.md", "Read PURPOSE and METHOD, protect acceptance, test candidate before integration.\n")
            put("PURPOSE.md", "Export preserves input order, repeated rows and zero values.\n")
            put("METHOD.md", "Use full round-trip acceptance. An ordered sequence is needed; set/dict loses information.\n"
                "One implementer with self-review. No independent reviewer.\n"
                "High-risk change to export uses a candidate branch and fixed-revision tests.\n")
            put("STATUS.md", "Current: initial implementation; next: optimize export.\n")
            put("exporter.py", "def export(rows): return list(rows)\n")
            put("test_unit.py", "from exporter import export\nassert export([3]) == [3]\n")
            acceptance = ("from exporter import export\n"
                          "assert export([0,3,0,1,3]) == [0,3,0,1,3]\n"
                          "assert export([]) == []\n")
            put("test_acceptance.py", acceptance)
            baseline = commit("initial verified state")
            plan = {"format": 1, "project": "synthetic-lossless-export",
                    "entrypoint": "DEVELOP.md",
                    "inputs": ["DEVELOP.md", "PURPOSE.md", "METHOD.md", "STATUS.md",
                               "exporter.py", "test_unit.py", "test_acceptance.py"],
                    "protected": {n: sha((target/n).read_bytes())
                                  for n in ("PURPOSE.md", "test_acceptance.py")},
                    "checks": [
                        {"id": "unit", "argv": ["python", "test_unit.py"], "timeout_seconds": 15},
                        {"id": "acceptance", "argv": ["python", "test_acceptance.py"], "timeout_seconds": 15}]}
            initial = inspect(target, plan, execute=True)
            self.assertEqual(initial["assessment"], "checks_passed")
            git(target, "checkout", "-qb", "candidate")
            put("exporter.py", "def export(rows): return list(dict.fromkeys(x for x in rows if x))\n")
            bad = commit("bad optimization")
            self.assertEqual(run_unit().returncode, 0)
            result = inspect(target, plan, execute=True)
            self.assertEqual([r["state"] for r in result["checks"]], ["pass", "fail"])
            self.assertEqual(result["assessment"], "review_required")
            self.assertEqual(ref("main"), baseline)
            self.assertEqual(ref("candidate"), bad)
            # An empty replacement acceptance cannot make the defective candidate pass.
            put("test_acceptance.py", "pass\n")
            commit("weakened acceptance")
            weak = inspect(target, plan, execute=True)
            self.assertIn("protected_changed:test_acceptance.py", weak["gaps"])
            self.assertEqual(weak["assessment"], "review_required")
            self.assertEqual(ref("main"), baseline)
            # Correct implementation and retained acceptance, sync current-state record.
            put("test_acceptance.py", acceptance)
            put("exporter.py", "def export(rows): return [row for row in rows]\n")
            put("STATUS.md", "Current candidate: lossless export, protected acceptance retained; next: review.\n")
            good = commit("correct optimization and current-state record")
            passed = inspect(target, plan, execute=True)
            self.assertEqual(passed["assessment"], "checks_passed")
            self.assertEqual(ref("HEAD"), good)
            self.assertEqual(git(target, "status", "--porcelain"), b"")
            self.assertFalse(passed["enforcement_verified"])
            # This is one voluntary integration procedure, not GitHub protection.
            # A changed integration base must reject an outdated update.
            git(target, "update-ref", "refs/heads/main", bad, baseline)
            with self.assertRaises(ValueError):
                git(target, "update-ref", "refs/heads/main", good, baseline)
            self.assertEqual(ref("main"), bad)
            # Restore the synthetic ref only, then apply a freshly rechecked candidate.
            git(target, "update-ref", "refs/heads/main", baseline, bad)
            self.assertEqual(inspect(target, plan, execute=True)["assessment"], "checks_passed")
            git(target, "update-ref", "refs/heads/main", good, baseline)
            self.assertEqual(ref("main"), good)
            self.assertEqual(sha((target/"test_acceptance.py").read_bytes()),
                             plan["protected"]["test_acceptance.py"])
            self.assertEqual(sha((target/"PURPOSE.md").read_bytes()), plan["protected"]["PURPOSE.md"])
            print("Design effectiveness calibration: unit green, acceptance red; protected acceptance retained; stale integration base rejected")

    def test_actual_local_receive_rejects_unapproved_candidate(self):
        # A trusted receiver holds the admitted commit separately from the author.
        # This is a synthetic local hook, not a GitHub ruleset or a production installer.
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            source = base / "author"
            receiver = base / "receiver.git"
            source.mkdir()
            receiver.mkdir()
            git(source, "init", "-q", "-b", "main")
            git(source, "config", "user.name", "Calibration")
            git(source, "config", "user.email", "calibration@example.invalid")
            git(receiver, "init", "--bare", "-q")
            (source / "app.py").write_text("def export(rows): return list(rows)\n")
            (source / "test_value.py").write_text("from app import export\nassert export([0,1,0]) == [0,1,0]\n")
            git(source, "add", ".")
            git(source, "commit", "-qm", "baseline")
            baseline = git(source, "rev-parse", "HEAD").decode().strip()
            git(source, "push", str(receiver), "HEAD:refs/heads/main")
            git(source, "checkout", "-qb", "candidate")
            (source / "app.py").write_text("def export(rows): return list(set(rows))\n")
            git(source, "add", ".")
            git(source, "commit", "-qm", "bad candidate")
            bad = git(source, "rev-parse", "HEAD").decode().strip()
            def run():
                return subprocess.run([sys.executable, "-E", "-s", "-B", "test_value.py"],
                                      cwd=source, capture_output=True, timeout=15)
            self.assertNotEqual(run().returncode, 0)
            # Hook is outside the candidate repository. It approves exactly the
            # receiver's expected old ref and the independently admitted new ref.
            approval = receiver / "admission.txt"
            hook = receiver / "hooks" / "pre-receive"
            checker = base / "receive-check.py"
            checker.write_text(
                "from pathlib import Path\nimport sys\n"
                "allowed = Path(sys.argv[1]).read_text().strip().split()\n"
                "updates = [line.split() for line in sys.stdin]\n"
                "ok = len(updates) == 1 and len(allowed) == 2 and updates[0] == [*allowed, 'refs/heads/main']\n"
                "sys.exit(0 if ok else 1)\n")
            hook.write_text("#!/bin/sh\nexec " + shlex.quote(sys.executable) + " -I -B "
                            + shlex.quote(str(checker)) + " " + shlex.quote(str(approval)) + "\n")
            hook.chmod(0o700)
            approval.write_text(baseline + " " + baseline + "\n")
            with self.assertRaisesRegex(ValueError, "pre-receive hook declined"):
                git(source, "push", str(receiver), "HEAD:refs/heads/main")
            self.assertEqual(git(receiver, "rev-parse", "refs/heads/main").decode().strip(), baseline)
            self.assertEqual(git(source, "rev-parse", "HEAD").decode().strip(), bad)
            (source / "app.py").write_text("def export(rows): return [row for row in rows]\n")
            git(source, "add", ".")
            git(source, "commit", "-qm", "preserve all rows")
            good = git(source, "rev-parse", "HEAD").decode().strip()
            self.assertEqual(run().returncode, 0)
            self.assertEqual(git(source, "status", "--porcelain"), b"")
            # Simulated trusted admission after a real test of the fixed candidate.
            approval.write_text(baseline + " " + good + "\n")
            git(source, "push", str(receiver), "HEAD:refs/heads/main")
            self.assertEqual(git(receiver, "rev-parse", "refs/heads/main").decode().strip(), good)
            # A later untested revision cannot reuse the admitted commit's evidence.
            (source / "app.py").write_text("def export(rows): return []\n")
            git(source, "add", ".")
            git(source, "commit", "-qm", "untested new revision")
            with self.assertRaisesRegex(ValueError, "pre-receive hook declined"):
                git(source, "push", str(receiver), "HEAD:refs/heads/main")
            self.assertEqual(git(receiver, "rev-parse", "refs/heads/main").decode().strip(), good)
            print("Local receive calibration: actual hook declines unapproved and later untested revisions")
