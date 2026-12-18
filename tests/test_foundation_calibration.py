"""Scripted product/foundation distinction; not independent AI acceptance."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from forge_catalog import CORE
from forge_sources import REFERENCES
from forge_foundation import review,fingerprint
from forge_target_gate import inspect,sha

ROOT=Path(__file__).resolve().parents[1]


class FoundationCalibration(unittest.TestCase):
    def test_common_entrypoints(self):
        for p in ("bootstrap/project-foundation.md","knowledge/practical-engineering.md"):
            self.assertIn(p,CORE)
            self.assertIn(p,REFERENCES)
        for p in ("START.md","distribution/SKILL.md","bootstrap/design-assurance.md",
                  "bootstrap/portable-project.md","bootstrap/operational-cycle.md","USAGE.md","OPERATE.md",
                  *(".agents/skills/"+s+"/SKILL.md" for s in
                    ("architect-project","discover-intent","research-knowledge","design-method","review-blueprint"))):
            with self.subTest(path=p):
                self.assertIn("project-foundation.md",(ROOT/p).read_text(encoding="utf-8"))

    def test_product_success_does_not_establish_foundation(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)
            def put(name,value):
                (target/name).write_text(value,encoding="utf-8")
            put("app.py","def convert(rows): return list(rows)\n")
            put("test_app.py","from app import convert\nassert convert([0,1,0]) == [0,1,0]\n")
            r=subprocess.run([sys.executable,"-E","-s","-B","test_app.py"],cwd=target,
                             capture_output=True,timeout=15)
            self.assertEqual(r.returncode,0)
            plan={"project":"synthetic","requirements":[
                {"id":"R1","expectation":"preserve every row","acceptance":"ordered round-trip"}],
                "needs":[{"id":"N1","requirements":["R1"],"capability":"invariant-based development",
                          "criterion":"protected invariant and regression actually used",
                          "due":"integration","level":"used"}]}
            baseline=fingerprint(plan)
            obs={"project":"synthetic","foundation_revision":"initial","responses":[]}
            self.assertIn("response_missing:N1",review(plan,obs,baseline)["gaps"])
            put("DEVELOP.md","Read PURPOSE.md and METHOD.md. Run the protected acceptance before integration.\n")
            put("PURPOSE.md","Preserve every row, including zeros and duplicate rows, in input order.\n")
            put("METHOD.md","Ordered sequence; do not deduplicate. Test boundary values and repeated rows. One implementer, self-review only.\n")
            protected={n:sha((target/n).read_bytes()) for n in ("PURPOSE.md","test_app.py")}
            gate={"format":1,"project":"synthetic","entrypoint":"DEVELOP.md",
                  "inputs":["DEVELOP.md","PURPOSE.md","METHOD.md","app.py","test_app.py"],
                  "protected":protected,"checks":[{"id":"value","argv":["python","test_app.py"],"timeout_seconds":15}]}
            # The scripted actor reads the constructed target-only method and runs its test.
            self.assertIn("protected acceptance",(target/"DEVELOP.md").read_text())
            self.assertIn("do not deduplicate",(target/"METHOD.md").read_text())
            observed=inspect(target,gate,execute=True)
            self.assertEqual(observed["assessment"],"checks_passed")
            rev=observed["input_revision"]
            obs={"project":"synthetic","foundation_revision":rev,"responses":[
                {"id":"N1","method":"ordered round-trip","basis":"sequence invariant",
                 "asset":"DEVELOP.md; METHOD.md; test_app.py","owner":"scripted actor",
                 "state":"used","revision":rev,"evidence":observed["checks"][0]["output_sha256"],"blocker":""}]}
            self.assertEqual(review(plan,obs,baseline)["assessment"],"recorded_review_candidate")
            # New product requirement: persist already accepted results after interruption.
            expanded={**plan,"requirements":[*plan["requirements"],
                {"id":"R2","expectation":"retain accepted rows after interruption","acceptance":"failure and recovery trial"}],
                "needs":[*plan["needs"],{"id":"N2","requirements":["R2"],"capability":"persistence and fault recovery design",
                    "criterion":"recovery contract and failure trial actually used","due":"integration","level":"used"}]}
            with self.assertRaises(ValueError):
                review(expanded,obs,baseline)
            missing=review(expanded,obs,fingerprint(expanded))
            self.assertIn("response_missing:N2",missing["gaps"])
            self.assertFalse(missing["product_acceptance_verified"])
            self.assertEqual(missing["assessment"],"review_required")
            self.assertFalse((target/"forge.py").exists())
            print("Foundation calibration: product green without foundation rejected; target method used; new requirement exposes missing capability")
