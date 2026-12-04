import copy
import unittest
from forge_foundation import fingerprint,review
from forge_catalog import CORE
from forge_sources import REFERENCES


class FoundationReviewTests(unittest.TestCase):
    def setUp(self):
        self.plan={"project":"example","requirements":[
            {"id":"R1","expectation":"retain accepted data","acceptance":"recovery trial"},
            {"id":"R2","expectation":"reproducible release","acceptance":"clean rebuild"}],
            "needs":[{"id":"N1","requirements":["R1"],"capability":"recovery design",
                      "criterion":"fault injection on fixed candidate","due":"before integration","level":"used"},
                     {"id":"N2","requirements":["R2"],"capability":"build provenance",
                      "criterion":"observed release check","due":"before release","level":"enforced"}]}
        self.pin=fingerprint(self.plan)
        self.obs={"project":"example","foundation_revision":"r2","responses":[
            {"id":"N1","method":"recovery trial","basis":"failure boundary","asset":"METHOD.md, tests",
             "owner":"implementer","state":"used","revision":"r2","evidence":"run-1","blocker":""},
            {"id":"N2","method":"release admission","basis":"fixed candidate","asset":"existing CI",
             "owner":"receiver","state":"enforced","revision":"r2","evidence":"run-2","blocker":""}]}

    def test_review_candidate_never_claims_adequacy(self):
        r=review(self.plan,self.obs,self.pin)
        self.assertEqual(r["assessment"],"recorded_review_candidate")
        self.assertFalse(r["semantic_adequacy_verified"])
        self.assertFalse(r["product_acceptance_verified"])
        self.assertFalse(r["enforcement_verified"])

    def test_documents_without_use_and_stale_claims(self):
        self.obs["responses"][0]["state"]="constructed"
        self.obs["responses"][1]["revision"]="r1"
        self.obs["responses"][1]["evidence"]=""
        r=review(self.plan,self.obs,self.pin)
        self.assertEqual(r["assessment"],"review_required")
        self.assertIn("insufficient_level:N1",r["gaps"])
        self.assertIn("stale_or_unknown_revision:N2",r["gaps"])
        self.assertIn("missing_evidence:N2",r["gaps"])

    def test_unmapped_and_missing_and_weakened_plan(self):
        p=copy.deepcopy(self.plan)
        p["needs"].pop()
        with self.assertRaises(ValueError):
            review(p,self.obs,self.pin)
        self.obs["responses"].pop()
        r=review(p,self.obs,fingerprint(p))
        self.assertIn("requirement_unmapped:R2",r["gaps"])
        r=review(self.plan,self.obs,self.pin)
        self.assertIn("response_missing:N2",r["gaps"])
        self.assertEqual(r["assessment"],"review_required")

    def test_compact_alternative_and_hold(self):
        self.obs["responses"][0]["asset"]="single existing development guide and test"
        self.assertEqual(review(self.plan,self.obs,self.pin)["assessment"],"recorded_review_candidate")
        self.obs["responses"][0]["blocker"]="required environment unavailable"
        self.assertIn("blocked:N1",review(self.plan,self.obs,self.pin)["gaps"])

    def test_common_reference(self):
        for p in ("bootstrap/project-foundation.md","knowledge/practical-engineering.md"):
            self.assertIn(p,CORE)
            self.assertIn(p,REFERENCES)
        self.assertIn("bootstrap/foundation-review.md",REFERENCES)
