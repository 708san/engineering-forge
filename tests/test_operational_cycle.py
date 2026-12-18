import copy
from pathlib import Path
import unittest
from forge_cycle import inspect, CAPABILITIES, start_digest
from forge_sources import REFERENCES
from forge_catalog import CORE

ROOT = Path(__file__).resolve().parents[1]


def observed():
    return {
        "capabilities": {k: {"state":"observed", "reference":"fixture/" + k} for k in CAPABILITIES},
        "start": {"revision":"r1", "task":"task-1", "requirements":"req-1", "method":"method-1",
                  "quality":"criterion-1", "authority":"permission-observation",
                  "check_ids":["test-1"], "impact_ids":["design-1"]},
        "close": {"revision":"r2", "result":"commit-r2", "continuity":"resume-r2",
                  "checks":[{"id":"test-1", "state":"pass", "revision":"r2", "reference":"test-log-r2"}],
                  "impact":[{"id":"design-1", "state":"updated", "reference":"design-diff-r2"}],
                  "improvement":{"state":"no_issue", "reference":"cycle-review-r2"}}
    }


class OperationalCycleTests(unittest.TestCase):
    def test_good_record_not_approval(self):
        r = inspect(observed())
        self.assertEqual(r["close_assessment"], "recorded_candidate")
        self.assertFalse(r["evidence_authenticity_verified"])
        self.assertFalse(r["authority_verified"])
        self.assertTrue(r["semantic_review_required"])

    def test_product_only_or_declaration_does_not_pass(self):
        x = observed()
        x["capabilities"]["method"] = {"state":"declared", "reference":"research execution manual"}
        x["capabilities"]["improvement"] = {"state":"missing", "reference":""}
        x["start"]["method"] = ""
        r = inspect(x)
        self.assertEqual(r["start_assessment"], "review_required")
        self.assertEqual(r["close_assessment"], "review_required")
        self.assertIn("method", r["start_gaps"])
        self.assertEqual(len(r["capability_gaps"]), 2)

    def test_stale_test_and_design(self):
        x = observed()
        x["close"]["checks"][0]["revision"] = "r1"
        x["close"]["impact"][0]["state"] = "unresolved"
        self.assertEqual(inspect(x)["close_gaps"], ["check_unresolved:test-1", "impact_unresolved:design-1"])

    def test_missing_required_and_no_continuity(self):
        x = observed()
        x["close"]["checks"] = []
        x["close"]["impact"] = []
        x["close"]["continuity"] = ""
        self.assertEqual(inspect(x)["close_gaps"], ["close_missing:continuity", "missing_check:test-1", "missing_impact:design-1"])

    def test_repeat_problem_is_followup_not_invented_product_failure(self):
        x = observed()
        x["close"]["improvement"]["state"] = "action_needed"
        r = inspect(x)
        self.assertEqual(r["close_assessment"], "recorded_candidate")
        self.assertEqual(r["improvement_followup"], ["development_system_followup"])

    def test_no_claim_on_incomplete_or_duplicate(self):
        x = observed()
        x["close"] = None
        self.assertEqual(inspect(x)["close_assessment"], "not_submitted")
        x = observed()
        x["start"]["check_ids"].append("test-1")
        with self.assertRaises(ValueError):
            inspect(x)
        x = observed()
        x["close"]["checks"].append(copy.deepcopy(x["close"]["checks"][0]))
        with self.assertRaises(ValueError):
            inspect(x)

    def test_common_guidance_is_required_in_all_delivery_routes(self):
        path = "bootstrap/operational-cycle.md"
        self.assertIn(path, CORE)
        self.assertIn(path, REFERENCES)
        for entry in ("START.md", "distribution/SKILL.md", "bootstrap/portable-project.md", "bootstrap/engineering-cycle.md"):
            self.assertIn("operational-cycle.md", (ROOT / entry).read_text(encoding="utf-8"))
        self.assertIn("evaluation/operational-parity.md", REFERENCES)

    def test_retained_contract_blocks_silent_removal(self):
        x = observed()
        retained = copy.deepcopy(x["start"])
        x["start"]["check_ids"] = []
        x["close"]["checks"] = []
        self.assertEqual(inspect(x)["close_assessment"], "review_required")
        r = inspect(x, retained)
        self.assertTrue(r["retained_start_compared"])
        self.assertEqual(r["close_assessment"], "review_required")
        self.assertEqual(r["start_contract_gaps"], ["start_obligation_removed:check_ids:test-1"])

    def test_retained_contract_allows_new_obligations(self):
        x = observed()
        retained = copy.deepcopy(x["start"])
        x["start"]["impact_ids"].append("design-2")
        x["close"]["impact"].append({"id":"design-2","state":"unchanged","reference":"review-r2"})
        self.assertEqual(inspect(x, retained)["close_assessment"], "recorded_candidate")

    def test_independent_start_pin_rejects_mutated_observation_and_baseline(self):
        x = observed()
        retained = copy.deepcopy(x["start"])
        pin = start_digest(retained)
        x["start"]["authority"] = "expanded authority"
        retained["authority"] = "expanded authority"
        self.assertEqual(inspect(x, retained)["close_assessment"], "recorded_candidate")
        with self.assertRaisesRegex(ValueError, "retained start digest"):
            inspect(x, retained, expected_start_digest=pin)

    def test_pinned_start_allows_additional_checks_without_authority_claim(self):
        x = observed()
        retained = copy.deepcopy(x["start"])
        pin = start_digest(retained)
        x["start"]["check_ids"].append("test-2")
        x["close"]["checks"].append({"id":"test-2","state":"pass","revision":"r2","reference":"log-2"})
        r = inspect(x, retained, expected_start_digest=pin)
        self.assertEqual(r["close_assessment"], "recorded_candidate")
        self.assertTrue(r["retained_start_digest_matched"])
        self.assertEqual(r["retained_start_sha256"], pin)
        self.assertNotEqual(r["start_sha256"], pin)
        self.assertFalse(r["authority_verified"])
        self.assertFalse(r["formal_acceptance_verified"])

    def test_pin_requires_baseline_and_valid_digest(self):
        x = observed()
        retained = copy.deepcopy(x["start"])
        pin = start_digest(retained)
        with self.assertRaises(ValueError):
            inspect(x, expected_start_digest=pin)
        with self.assertRaises(ValueError):
            inspect(x, retained, expected_start_digest="")
        self.assertFalse(inspect(x, retained)["retained_start_digest_matched"])

    def test_start_pin_cli(self):
        import json
        import subprocess
        import sys
        import tempfile
        x = observed()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            observation, retained = base/"cycle.json", base/"start.json"
            observation.write_text(json.dumps(x), encoding="utf-8")
            retained.write_text(json.dumps(x["start"]), encoding="utf-8")
            cmd = [sys.executable, "-B", str(ROOT/"forge.py"), "cycle", str(observation),
                   "--retained-start", str(retained), "--expect-start"]
            ok = subprocess.run([*cmd, start_digest(x["start"])], capture_output=True, text=True, timeout=20)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertTrue(json.loads(ok.stdout)["retained_start_digest_matched"])
            bad = subprocess.run([*cmd, "0"*64], capture_output=True, text=True, timeout=20)
            self.assertEqual(bad.returncode, 1)

    def test_empty_checks_cannot_close_even_when_pinned(self):
        x = observed()
        x["start"]["check_ids"] = []
        x["close"]["checks"] = []
        retained = copy.deepcopy(x["start"])
        r = inspect(x, retained, expected_start_digest=start_digest(retained))
        self.assertEqual(r["close_assessment"], "review_required")
        self.assertIn("check_ids", r["start_gaps"])
