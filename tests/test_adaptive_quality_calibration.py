"""Public scripted cross-environment calibration; no independent AI claim."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from forge_target_kit import prepare
from forge_target_gate import sha
from forge_workspace import capture,restore,compare
from forge_integrate import git

# Synthetic protected acceptance case: the latest-looking row does not resolve a conflict.
TESTS = """import unittest
from reconcile import reconcile
class Contract(unittest.TestCase):
    def test_same_observation(self):
        self.assertEqual(reconcile([('a',2),('a',2)]), ({'a':2},[]))
    def test_conflict_is_not_a_total(self):
        self.assertEqual(reconcile([('a',2),('a',9),('b',3)]), ({'b':3},['a']))
    def test_permutation(self):
        rows=[('a',2),('a',9),('b',3)]
        self.assertEqual(reconcile(rows),reconcile(list(reversed(rows))))
"""
BAD = """def reconcile(rows):
    return dict(rows), []
"""
GOOD = """def reconcile(rows):
    values={}
    for key,value in rows:
        values.setdefault(key,set()).add(value)
    return ({key: next(iter(v)) for key,v in sorted(values.items()) if len(v)==1},
            sorted(key for key,v in values.items() if len(v)!=1))
"""


class AdaptiveQualityCalibration(unittest.TestCase):
    def test_domain_contract_and_quality_gate_survive_transfer(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            target=base/"offline"
            target.mkdir()
            files={
                "DEVELOP.md":"Read requirements.md and method.md; verify the protected contract. Update design/status on changes.\n",
                "requirements.md":"R1: identical observations deduplicate; conflicts are excluded and reported. Input order cannot decide truth.\n",
                "method.md":"Compare last-write-wins with explicit conflict sets. No trustworthy timestamp exists. Preserve unresolved conflicts. Use duplicate, conflict, permutation tests. One implementer; self-review only.\n",
                "status.md":"Candidate: last-write-wins. Next: test the domain contract.\n",
                "reconcile.py":BAD,"test_reconcile.py":TESTS}
            for name,data in files.items():
                (target/name).write_text(data)
            plan={"format":1,"project":"synthetic-reconciliation","entrypoint":"DEVELOP.md",
                  "inputs":list(files),
                  "protected":{p:sha((target/p).read_bytes()) for p in ("requirements.md","test_reconcile.py")},
                  "checks":[{"id":"domain-contract","argv":["python","-m","unittest","discover","-s",".","-p","test_reconcile.py"],"timeout_seconds":20}]}
            p=base/"plan.json"
            p.write_text(json.dumps(plan))
            kit=base/"kit"
            meta=prepare(target,p,kit)
            for name,h in meta["files"].items():
                self.assertEqual(sha((kit/name).read_bytes()),h)
            def gate(directory):
                proc=subprocess.run([sys.executable,"-E","-s","-B",str(kit/"forge_target_gate.py"),
                     str(directory),str(kit/"quality-plan.json"),"--plan-sha256",meta["files"]["quality-plan.json"],
                     "--execute"],cwd=kit,env={**os.environ,"PATH":str(base/"no-git")},
                     capture_output=True,text=True,timeout=30)
                self.assertIn(proc.returncode,(0,2),proc.stderr)
                return proc.returncode,json.loads(proc.stdout)
            rc,bad=gate(target)
            self.assertEqual(rc,2)
            self.assertEqual(bad["checks"][0]["state"],"fail")
            # Method change changes the actual implementation, not the test conditions.
            (target/"reconcile.py").write_text(GOOD)
            (target/"status.md").write_text("Explicit conflict sets adopted after failure; contract unchanged. Next: migration.\n")
            rc,good=gate(target)
            self.assertEqual(rc,0)
            self.assertNotEqual(bad["input_revision"],good["input_revision"])
            # Transfer only explicitly selected target assets; no Forge checkout, no Git metadata.
            spec={"project":plan["project"],"forge_commit":None,"entrypoint":"DEVELOP.md",
                  "context_paths":["DEVELOP.md","requirements.md","method.md","status.md"],
                  "artifact_paths":["reconcile.py","test_reconcile.py"],
                  "next_actions":["verify migration"],"blockers":[],"parent_sha256":None}
            a=base/"a.zip"
            info=capture(target,spec,a)
            migrated=base/"migrated"
            restore(a,migrated,info["bundle_sha256"])
            git(migrated,"init","-q")
            git(migrated,"config","user.name","Calibration")
            git(migrated,"config","user.email","calibration@example.invalid")
            git(migrated,"add",".")
            git(migrated,"commit","-qm","import verified candidate")
            rc,after=gate(migrated)
            self.assertEqual(rc,0)
            self.assertEqual(after["input_revision"],good["input_revision"])
            # The product can change implementation without changing acceptance.
            (migrated/"reconcile.py").write_text(GOOD+"\n# implementation clarification\n")
            (migrated/"status.md").write_text("Migrated; rerun contract on changed inputs.\n")
            rc,after_change=gate(migrated)
            self.assertEqual(rc,0)
            self.assertNotEqual(after_change["input_revision"],good["input_revision"])
            # A deleted/weak test must not turn a bad implementation green.
            (migrated/"test_reconcile.py").write_text("pass\n")
            rc,weak=gate(migrated)
            self.assertEqual(rc,2)
            self.assertIn("protected_changed:test_reconcile.py",weak["gaps"])
            self.assertEqual(weak["checks"][0]["state"],"not_run")
            (migrated/"test_reconcile.py").write_text(TESTS)
            self.assertEqual(gate(migrated)[0],0)
            b=base/"b.zip"
            new=capture(migrated,{**spec,"parent_sha256":info["bundle_sha256"],
                        "next_actions":["review actual user needs"]},b)
            diff=compare(a,b,info["bundle_sha256"],new["bundle_sha256"])
            self.assertEqual(diff["changed"],["reconcile.py","status.md"])
            self.assertFalse(diff["approval_verified"])
            final=base/"again-offline"
            restore(b,final,new["bundle_sha256"])
            self.assertEqual(gate(final)[0],0)
            self.assertFalse((final/".git").exists())
            self.assertFalse((final/"forge.py").exists())
            print("Adaptive domain calibration: bad method rejected, protected contract preserved, local Git migration and return verified")
