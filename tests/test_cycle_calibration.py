"""Scripted multi-revision calibration, not an independent AI evaluation."""
import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from forge_cycle import inspect, CAPABILITIES
from forge_integrate import git


class CycleCalibration(unittest.TestCase):
    def test_project_can_develop_and_resume_without_forge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git(root, "init", "-q")
            git(root, "config", "user.name", "Calibration")
            git(root, "config", "user.email", "calibration@example.invalid")

            def put(name, text):
                (root / name).write_text(text, encoding="utf-8")

            def commit(message):
                git(root, "add", ".")
                git(root, "commit", "-qm", message)
                return git(root, "rev-parse", "HEAD").decode().strip()

            def run():
                # Product test has no imports from Forge and runs in an independent process.
                return subprocess.run([sys.executable, "-E", "-s", "-B", "-m", "unittest",
                                       "discover", "-s", ".", "-p", "test_dispatch.py"],
                                      cwd=root, capture_output=True, text=True, timeout=20)

            put("AGENTS.md", "Development: read development.md, run product tests, update affected design and resume record.\n")
            put("development.md", "R1: at most 2 items; preserve first-in order; reject negative limits.\n"
                "Design: slice after validating the limit. Development method: boundary tests, "
                "test before changing implementation; review requirement and design together.\n"
                "Responsibility: one implementer and self-review; no independent reviewer.\n"
                "Change: git commit; test exact revision before integration. Resume: next task R2.\n")
            put("dispatch.py", "def dispatch(items, limit=2):\n    if limit < 0:\n        raise ValueError('limit')\n    return items[:limit]\n")
            put("test_dispatch.py", "import unittest\nfrom dispatch import dispatch\n"
                "class Tests(unittest.TestCase):\n"
                "    def test_order(self): self.assertEqual(dispatch([3,1,2]), [3,1])\n"
                "    def test_negative(self):\n        with self.assertRaises(ValueError): dispatch([1], -1)\n")
            r1 = commit("initial project")
            first = run()
            self.assertEqual(first.returncode, 0, first.stderr)

            # Explicit requirement change: default capacity 3. First change test, observe failure.
            put("test_dispatch.py", (root/"test_dispatch.py").read_text().replace("[3,1])", "[3,1,2])"))
            red = commit("R2 acceptance test before implementation")
            failure = run()
            self.assertNotEqual(failure.returncode, 0)
            self.assertIn("AssertionError", failure.stderr)
            put("dispatch.py", (root/"dispatch.py").read_text().replace("limit=2", "limit=3"))
            stale = commit("implementation without synchronized design")
            self.assertEqual(run().returncode, 0)
            self.assertIn("at most 2", (root/"development.md").read_text())

            caps = {name: {"state":"unknown","reference":""} for name in CAPABILITIES}
            # Only observations actually made by this scripted calibration are marked observed.
            for name, ref in {"intent":"development.md:R1/R2", "architecture":"development.md:Design",
                              "method":red+":failing boundary test", "change":stale,
                              "quality":stale+":test_dispatch.py", "continuity":r1+":AGENTS.md"}.items():
                caps[name] = {"state":"observed", "reference":ref}
            start = {"revision":r1, "task":"R2 capacity change", "requirements":"R2:default=3",
                     "method":"boundary tests", "quality":"test_dispatch.py", "authority":"isolated fixture only",
                     "check_ids":["boundary"], "impact_ids":["design"]}
            record = {"capabilities":caps, "start":copy.deepcopy(start), "close":{
                "revision":stale, "result":stale, "checks":[{"id":"boundary","state":"pass",
                    "revision":stale,"reference":"subprocess exit 0"}],
                "impact":[{"id":"design","state":"unresolved","reference":"development.md still R1"}],
                "continuity":"", "improvement":{"state":"action_needed","reference":"stale design observed"}}}
            result = inspect(record, start)
            self.assertIn("impact_unresolved:design", result["close_gaps"])
            self.assertIn("close_missing:continuity", result["close_gaps"])
            self.assertEqual(result["close_assessment"], "review_required")

            # A corrective revision retains the design and records the next work. Re-run product tests.
            put("development.md", (root/"development.md").read_text().replace("at most 2","default at most 3")
                .replace("next task R2","R2 implemented; next task check empty input") +
                "Improvement: include design synchronization in completion review after stale design was observed.\n")
            r2 = commit("synchronize design and improve close review")
            self.assertEqual(run().returncode, 0)
            record["close"].update(revision=r2,result=r2,continuity=r2+":development.md",
                checks=[{"id":"boundary","state":"pass","revision":r2,"reference":"subprocess exit 0"}],
                impact=[{"id":"design","state":"updated","reference":r2+":development.md"}],
                improvement={"state":"action_taken","reference":r2+":development.md"})
            caps["improvement"]={"state":"observed","reference":r2+":development.md"}
            result=inspect(record,start)
            self.assertEqual(result["close_gaps"], [])
            # No real AI role or authorization observation: do not claim complete conformance.
            self.assertIn("coordination:unknown:no_reference", result["capability_gaps"])
            self.assertEqual(result["close_assessment"],"review_required")
            # New subprocess, only target-side source and development entry retained.
            self.assertIn("next task check empty input",(root/"development.md").read_text())
            self.assertEqual(run().returncode,0)
            self.assertFalse((root/"forge.py").exists())
            print("Cycle calibration: red/green, stale design detected, synchronized revision, portable product tests; AI resumption unverified")
