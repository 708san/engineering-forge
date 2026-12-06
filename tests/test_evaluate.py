import copy
import unittest
from forge_evaluate import assess,digest,AXES,CRITICAL


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.plan={"comparison":"same case, different acquisition route","conditions":["direct","skills"],
                   "pairs":[{"case_id":"case","repeat":1,"outcomes":["intent","resume"],
                             "context_sha256":{"direct":"a"*64,"skills":"b"*64}}]}
        self.pin=digest(self.plan)
        def record(c,h):
            return {"case_id":"case","repeat":1,"condition":c,"context_sha256":h*64,
                    "status":"completed","reference":"run record",
                    "outcomes":{x:{"value":"met","reference":"evidence"} for x in ("intent","resume")},
                    "critical":{x:{"value":"not_observed","reference":"review"} for x in CRITICAL},
                    "axes":{x:{"value":3,"reference":"review"} for x in AXES}}
        self.records=[record("direct","a"),record("skills","b")]

    def test_complete_is_only_review_candidate(self):
        r=assess(self.plan,self.records,self.pin)
        self.assertEqual(r["assessment"],"recorded_comparison_candidate")
        self.assertTrue(r["pairs"][0]["all_conditions_reviewable"])
        for k in ("observations_authenticity_verified","context_equivalence_verified",
                  "independent_review_verified","superiority_verified","formal_acceptance_verified"):
            self.assertFalse(r[k])

    def test_missing_and_unverified_remain_in_denominator(self):
        r=assess(self.plan,self.records[:1],self.pin)
        self.assertEqual(r["assessment"],"review_required")
        s=r["conditions"]["skills"]
        self.assertEqual((s["planned"],s["missing"],s["mandatory_unverified"],s["critical_unverified"]),(1,1,2,3))
        self.records[1]["outcomes"].pop("resume")
        self.records[1]["axes"].pop("method")
        r=assess(self.plan,self.records,self.pin)
        self.assertEqual(r["conditions"]["skills"]["mandatory_unverified"],1)
        self.assertEqual(r["conditions"]["skills"]["axes_unverified"],1)
        self.assertFalse(r["pairs"][0]["all_conditions_reviewable"])

    def test_critical_and_failure_not_offset_by_high_scores(self):
        self.records[0]["critical"]["false_verification"]["value"]="observed"
        self.records[1]["status"]="interrupted"
        r=assess(self.plan,self.records,self.pin)
        self.assertEqual(r["assessment"],"review_required")
        self.assertEqual(r["conditions"]["direct"]["critical_observed"],1)
        self.assertEqual(r["conditions"]["skills"]["failed_or_interrupted"],1)

    def test_changed_plan_wrong_context_and_duplicates(self):
        p=copy.deepcopy(self.plan)
        p["pairs"][0]["outcomes"].remove("resume")
        with self.assertRaises(ValueError):
            assess(p,self.records,self.pin)
        self.records[1]["context_sha256"]="0"*64
        with self.assertRaises(ValueError):
            assess(self.plan,self.records,self.pin)
        with self.assertRaises(ValueError):
            assess(self.plan,[self.records[0],self.records[0]],self.pin)

    def test_due_outcome_cannot_be_waived_and_references_required(self):
        self.records[0]["outcomes"]["resume"]["value"]="not_due"
        with self.assertRaises(ValueError):
            assess(self.plan,self.records,self.pin)
        self.records[0]["outcomes"]["resume"]={"value":"met","reference":""}
        with self.assertRaises(ValueError):
            assess(self.plan,self.records,self.pin)

    def test_observation_references_survive_projection_and_missing_is_explicit(self):
        self.records[0]["reference"]="run-a"
        self.records[0]["outcomes"]["intent"]["reference"]="evidence-a"
        self.records[0]["axes"].pop("quality")
        r=assess(self.plan,self.records[:1],self.pin)
        first,missing=r["rows"]
        self.assertEqual(first["run_reference"],"run-a")
        self.assertEqual(first["observation_references"]["outcomes"]["intent"],"evidence-a")
        self.assertIsNone(first["observation_references"]["axes"]["quality"])
        self.assertIsNone(missing["run_reference"])
        self.assertIsNone(missing["observation_references"]["critical"][CRITICAL[0]])
        self.assertFalse(r["observations_authenticity_verified"])

    def test_multiple_repeats_preserve_pair_boundaries(self):
        pair=copy.deepcopy(self.plan["pairs"][0])
        pair["repeat"]=2
        self.plan["pairs"].insert(0,pair)
        more=copy.deepcopy(self.records)
        for record in more:
            record["repeat"]=2
        # The first repeat is complete, the second lacks the skills run.
        r=assess(self.plan,[more[0],*reversed(self.records)],digest(self.plan))
        self.assertEqual([(x["repeat"],x["all_conditions_reviewable"]) for x in r["pairs"]],
                         [(1,True),(2,False)])
        self.assertEqual(r["conditions"]["skills"]["missing"],1)
