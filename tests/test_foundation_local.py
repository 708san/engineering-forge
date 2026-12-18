"""Real target observations joined to a retained review plan; no semantic certification."""
import copy
from pathlib import Path
import tempfile
import unittest

from forge_foundation import fingerprint, observe_local
from forge_target_gate import inspect,sha,canonical


class FoundationLocalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.target=Path(self.temp.name)
        self.put("DEVELOP.md","Read the sequence contract and test before integration.\n")
        self.put("PURPOSE.md","Preserve every input including repeated zeros.\n")
        self.put("app.py","def export(rows): return list(rows)\n")
        self.put("test_app.py","from app import export\nassert export([0,1,0]) == [0,1,0]\n")
        self.plan={"project":"example","requirements":[
            {"id":"R1","expectation":"preserve sequence","acceptance":"round-trip"}],
            "needs":[{"id":"N1","requirements":["R1"],"capability":"invariant-based development",
                      "criterion":"use protected acceptance","due":"integration","level":"used"}]}
        self.pin=fingerprint(self.plan)
        self.gate={"format":1,"project":"example","entrypoint":"DEVELOP.md",
                   "inputs":["DEVELOP.md","PURPOSE.md","app.py","test_app.py"],
                   "protected":{p:sha((self.target/p).read_bytes()) for p in ("PURPOSE.md","test_app.py")},
                   "checks":[{"id":"value","argv":["python","test_app.py"],"timeout_seconds":15}]}
        self.binding={"plan_sha256":self.pin,"quality_plan_sha256":sha(canonical(self.gate)),
                      "mappings":[{"id":"N1","assets":["DEVELOP.md","PURPOSE.md","test_app.py"],"checks":["value"]}]}
        self.binding_pin=fingerprint(self.binding)
        rev=inspect(self.target,self.gate)["input_revision"]
        self.obs={"project":"example","foundation_revision":rev,"responses":[
            {"id":"N1","method":"sequence test","basis":"protected invariant","asset":"DEVELOP.md",
             "owner":"scripted actor","state":"used","revision":rev,"evidence":"declared run","blocker":""}]}

    def put(self,p,value):
        (self.target/p).write_text(value,encoding="utf-8")

    def check(self,execute=False):
        return observe_local(self.plan,self.obs,self.pin,self.target,self.gate,
                             self.binding,self.binding_pin,execute=execute)

    def test_fresh_checks_and_actual_assets_but_no_semantic_claim(self):
        r=self.check(execute=True)
        self.assertEqual(r["assessment"],"local_review_candidate")
        self.assertEqual(r["local_mappings"][0]["asset_hashes"]["DEVELOP.md"],
                         sha((self.target/"DEVELOP.md").read_bytes()))
        self.assertEqual(r["local_mappings"][0]["checks"][0]["state"],"pass")
        self.assertFalse(r["local_mappings"][0]["semantic_use_verified"])
        for k in ("semantic_adequacy_verified","product_acceptance_verified",
                  "native_use_verified","enforcement_verified","approval_verified"):
            self.assertFalse(r[k])

    def test_no_execution_is_not_success(self):
        r=self.check()
        self.assertEqual(r["assessment"],"review_required")
        self.assertIn("local_check_unresolved:N1:value",r["gaps"])
        self.assertEqual(r["local_observation"]["checks"][0]["state"],"not_run")

    def test_stale_declaration_even_when_current_product_passes(self):
        self.put("DEVELOP.md","Changed human development instructions.\n")
        r=self.check(execute=True)
        self.assertEqual(r["local_observation"]["assessment"],"checks_passed")
        self.assertIn("declared_revision_differs_from_local_inputs",r["gaps"])
        self.assertEqual(r["assessment"],"review_required")
        self.assertIn("Changed human",(self.target/"DEVELOP.md").read_text())

    def test_actual_regression_and_protected_test_weakening(self):
        self.put("app.py","def export(rows): return list(set(rows))\n")
        r=self.check(execute=True)
        self.assertIn("local_check_unresolved:N1:value",r["gaps"])
        self.assertEqual(r["local_observation"]["checks"][0]["state"],"fail")
        self.put("test_app.py","pass\n")
        r=self.check(execute=True)
        self.assertIn("local_gate:protected_changed:test_app.py",r["gaps"])
        self.assertEqual(r["local_observation"]["checks"][0]["state"],"not_run")

    def test_missing_asset_and_rewritten_binding_rejected(self):
        (self.target/"DEVELOP.md").unlink()
        with self.assertRaises(ValueError):
            self.check()
        self.binding["mappings"][0]["checks"]=[]
        with self.assertRaisesRegex(ValueError,"binding fingerprint"):
            self.check()
        self.binding_pin=fingerprint(self.binding)
        with self.assertRaisesRegex(ValueError,"requires local check"):
            self.check()

    def test_gate_change_rejected_before_execution(self):
        self.gate["checks"][0]["argv"]=["python","-c","pass"]
        with self.assertRaisesRegex(ValueError,"quality plan differs"):
            self.check(execute=True)

    def test_local_success_cannot_establish_enforcement(self):
        self.plan["needs"][0]["level"]="enforced"
        self.pin=fingerprint(self.plan)
        self.binding["plan_sha256"]=self.pin
        self.binding_pin=fingerprint(self.binding)
        self.obs["responses"][0]["state"]="enforced"
        r=self.check(execute=True)
        self.assertEqual(r["local_observation"]["assessment"],"checks_passed")
        self.assertIn("enforcement_not_observed_locally:N1",r["gaps"])
        self.assertEqual(r["assessment"],"review_required")

    def test_unmapped_asset_claim_does_not_inherit_a_passing_check(self):
        self.obs["responses"][0]["asset"] = "other-method.md"
        r = self.check(execute=True)
        self.assertIn("asset_not_in_binding:N1", r["gaps"])
        self.assertEqual(r["assessment"], "review_required")
