"""Actual local integration of two synthetic contributors, not independent AI work."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from forge_integrate import git
from forge_target_gate import inspect, sha
from forge_sources import REFERENCES

ROOT = Path(__file__).resolve().parents[1]


class CollaborationCalibration(unittest.TestCase):
    def test_shared_guidance_wiring(self):
        self.assertIn("knowledge/collaborative-engineering.md", REFERENCES)
        self.assertIn("evaluation/collaboration-calibration.md", REFERENCES)
        for p in ("bootstrap/project-foundation.md", "bootstrap/design-assurance.md",
                  "knowledge/integrated-strategy.md", "knowledge/git-strategy.md",
                  ".agents/skills/design-organization/SKILL.md",
                  ".agents/skills/design-operations/SKILL.md",
                  ".agents/skills/review-blueprint/SKILL.md"):
            self.assertIn("collaborative-engineering.md", (ROOT/p).read_text(encoding="utf-8"))

    def test_conflict_free_merge_can_fail_product_acceptance(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)
            git(target, "init", "-q", "-b", "main")
            git(target, "config", "user.name", "Calibration")
            git(target, "config", "user.email", "calibration@example.invalid")

            def put(name, content):
                (target/name).write_text(content, encoding="utf-8")

            def ref(name):
                return git(target, "rev-parse", name).decode().strip()

            def commit(message):
                git(target, "add", ".")
                git(target, "commit", "-qm", message)
                return ref("HEAD")

            def run(name):
                return subprocess.run([sys.executable, "-E", "-s", "-B", name], cwd=target,
                                      capture_output=True, text=True, timeout=15)

            # A pipeline context tracks whether a unit adjustment already occurred.
            # Baseline functions preserve the value, with a shared mutable context.
            put("PURPOSE.md", "Every integer must emerge from the full pipeline unchanged.\n")
            put("DEVELOP.md", "Read PURPOSE.md, run test_value.py on the candidate before integration.\n")
            put("METHOD.md", "Initial method: separate input and output implementation; shared context.\n")
            put("STATUS.md", "Current: original pipeline.\n")
            put("incoming.py", "def incoming(value, state): return value\n")
            put("outgoing.py", "def outgoing(value, state): return value\n")
            put("pipeline.py", "from incoming import incoming\nfrom outgoing import outgoing\n"
                "def pipeline(value):\n    state={}\n    return outgoing(incoming(value,state),state)\n")
            put("test_value.py", "from pipeline import pipeline\n"
                "for n in (-5,0,3,101): assert pipeline(n)==n\n")
            base = commit("baseline")
            protected = {p: sha((target/p).read_bytes()) for p in ("PURPOSE.md", "test_value.py")}
            self.assertEqual(run("test_value.py").returncode, 0)

            # Each participant introduces a reversible adjustment using a shared flag.
            # On the baseline the adjustment is locally reversible.
            git(target, "checkout", "-qb", "worker-a", base)
            put("incoming.py", "def incoming(value,state):\n    state['adjusted']=True\n"
                "    return (value+10)-10\n")
            put("test_a.py", "from incoming import incoming\nassert incoming(3,{})==3\n")
            a = commit("input optimization")
            self.assertEqual(run("test_a.py").returncode, 0)
            self.assertEqual(run("test_value.py").returncode, 0)

            git(target, "checkout", "-qb", "worker-b", base)
            put("outgoing.py", "def outgoing(value,state):\n"
                "    if state.get('adjusted'): return value-10\n"
                "    return (value+10)-10\n")
            put("test_b.py", "from outgoing import outgoing\nassert outgoing(3,{})==3\n")
            b = commit("output optimization")
            self.assertEqual(run("test_b.py").returncode, 0)
            self.assertEqual(run("test_value.py").returncode, 0)

            git(target, "checkout", "-qb", "integration", a)
            git(target, "merge", "--no-ff", "-m", "combine independent files", b)
            bad = ref("HEAD")
            self.assertEqual(git(target, "status", "--porcelain"), b"")
            self.assertEqual(run("test_a.py").returncode, 0)
            self.assertEqual(run("test_b.py").returncode, 0)
            self.assertNotEqual(run("test_value.py").returncode, 0)
            self.assertEqual(ref("main"), base)

            # Resolve meaning, not text conflicts. Retain both participant tests,
            # remove the implicit flag protocol and establish a shared invariant.
            put("incoming.py", "def incoming(value,state):\n    return (value+10)-10\n")
            put("outgoing.py", "def outgoing(value,state):\n    return (value+10)-10\n")
            put("METHOD.md", "Shared contract: input and output preserve the integer independently. "
                "Do not communicate hidden unit adjustments through state. Review contract changes together. "
                "Run both local checks and full product acceptance on the combined candidate.\n")
            put("DEVELOP.md", "Read PURPOSE.md and METHOD.md; local checks test_a.py/test_b.py; "
                "run test_value.py on the integrated candidate before updating main.\n")
            put("STATUS.md", "Current candidate: shared-state conflict resolved; next: integration review.\n")
            good = commit("repair shared contract and foundation")
            self.assertNotEqual(bad, good)
            plan = {"format":1,"project":"synthetic-collaboration","entrypoint":"DEVELOP.md",
                    "inputs":["PURPOSE.md","DEVELOP.md","METHOD.md","STATUS.md","incoming.py",
                              "outgoing.py","pipeline.py","test_a.py","test_b.py","test_value.py"],
                    "protected":protected,
                    "checks":[{"id":name,"argv":["python",name],"timeout_seconds":15}
                              for name in ("test_a.py","test_b.py","test_value.py")]}
            result = inspect(target,plan,execute=True)
            self.assertEqual(result["assessment"],"checks_passed")
            self.assertEqual(git(target,"status","--porcelain"),b"")
            self.assertEqual(ref("HEAD"),good)
            git(target,"update-ref","refs/heads/main",good,base)
            self.assertEqual(ref("main"),good)
            self.assertFalse(result["enforcement_verified"])
            self.assertFalse((target/"forge.py").exists())
            print("Collaboration calibration: both candidates green, clean merge red; shared contract and integrated acceptance restored")
