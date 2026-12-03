import copy
import json
from pathlib import Path
import unittest

from forge_catalog import Catalog
from forge_pack import build
from forge_local_checks import handoff, change_impact
from forge_handoff import snapshot, verify

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "examples" / "portable-candidate"


class DeliveryIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT, "HEAD")
        cls.commit = cls.catalog.commit
        _, cls.meta = build(ROOT, cls.commit)

    def test_manifest_matches_all_expected_hashes(self):
        result = self.catalog.compare_package(self.commit, self.meta)
        self.assertTrue(result["manifest_match"])
        self.assertFalse(result["package_bytes_verified"])
        changed = copy.deepcopy(self.meta)
        changed["source_commit"] = "0"*40
        self.assertFalse(self.catalog.compare_package(self.commit, changed)["manifest_match"])
        changed = copy.deepcopy(self.meta)
        changed["sha256"]["plugin.json"] = "0"*64
        self.assertEqual(self.catalog.compare_package(self.commit, changed)["changed"], ["plugin.json"])
        changed = copy.deepcopy(self.meta)
        changed["sha256"].pop("plugin.json")
        self.assertEqual(self.catalog.compare_package(self.commit, changed)["missing"], ["plugin.json"])
        changed = copy.deepcopy(self.meta)
        changed["sha256"]["secret"] = "0"*64
        self.assertEqual(self.catalog.compare_package(self.commit, changed)["extra"], ["secret"])

    def spec(self):
        return {"project": "fixture", "forge_commit": self.commit, "target_commit": None,
                "entrypoint": "blueprint.json", "context": ["blueprint.json"],
                "next_actions": ["review"], "blockers": []}

    def test_handoff_matches_existing_verifier(self):
        manifest = snapshot(FIXTURE, self.spec())
        result = handoff(self.catalog, self.commit, json.dumps(manifest), json.dumps(manifest["sha256"]))
        self.assertEqual(result["result"], verify(FIXTURE, manifest))
        self.assertFalse(result["project_files_observed"])
        with self.assertRaises(ValueError):
            handoff(self.catalog, self.commit, json.dumps(manifest), "{}")
        broken = copy.deepcopy(manifest)
        broken["spec"]["context"] = ["../secret"]
        broken["spec"]["entrypoint"] = "../secret"
        broken["sha256"] = {"../secret": "0"*64}
        with self.assertRaises(ValueError):
            handoff(self.catalog, self.commit, json.dumps(broken), json.dumps(broken["sha256"]))

    def test_impact_transitive_and_not_observed(self):
        manifest = snapshot(FIXTURE, self.spec())
        graph = {"records": [
            {"id":"R1", "kind":"requirement", "files":["blueprint.json"], "depends_on":[]},
            {"id":"T1", "kind":"test", "files":[], "depends_on":["R1"]}
        ]}
        result = change_impact(self.catalog, self.commit, json.dumps(manifest),
                               json.dumps({"blueprint.json":"0"*64}), json.dumps(graph))
        self.assertEqual([x["id"] for x in result["result"]["affected"]], ["R1","T1"])
        self.assertFalse(result["result"]["coverage_complete"])
        self.assertFalse(result["project_files_observed"])
        with self.assertRaises(ValueError):
            change_impact(self.catalog, "0"*40, json.dumps(manifest), json.dumps(manifest["sha256"]), json.dumps(graph))
