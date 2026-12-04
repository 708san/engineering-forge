import copy
import json
from pathlib import Path
import tempfile
import unittest

from forge_skills import render
from forge_preview import preview
from forge_sources import REFERENCES

ROOT=Path(__file__).resolve().parents[1]


class SkillAdapterTests(unittest.TestCase):
    def setUp(self):
        self.blueprint=json.loads((ROOT/"examples/portable-candidate/blueprint.json").read_text())
        self.spec={"project_id":self.blueprint["project_id"],"skills":[{
            "method_id":"METHOD-REPLAY","name":"forge-replay-review",
            "description":"再現試行の設計と検証",
            "trigger":"観測と再生の契約を変更するとき",
            "role_ids":["ROLE-DESIGN"],"instructions":"入力の時間条件を読み、反例と計測試験を設計。閾値は未決定。",
            "references":["docs/requirements.md","docs/design.md"]}]}

    def test_method_links_and_portable_route(self):
        r=render(self.blueprint,self.spec)
        path=".agents/skills/forge-replay-review/SKILL.md"
        self.assertIn("OUT-SYNC",r["skill_files"][path])
        self.assertIn("ART-MAP",r["skill_files"][path])
        self.assertIn("ROLE-DESIGN",r["skill_files"][path])
        self.assertIn("閾値は未決定",r["skill_files"][path])
        self.assertEqual(r["portable_skills"][0]["content"],r["skill_files"][path])
        self.assertEqual(r["entry_routes"][0]["read"],path)
        self.assertEqual(r["entry_routes"][0]["method_status"],"proposed")
        self.assertFalse(r["applied"])
        self.assertFalse(r["native_loaded"])
        self.assertFalse(r["coverage_verified"])

    def test_candidate_does_not_replace_existing_human_skill(self):
        r=render(self.blueprint,self.spec)
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            candidate=base/"candidate"
            target=base/"target"
            candidate.mkdir()
            target.mkdir()
            for path,content in r["skill_files"].items():
                p=candidate/path
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_text(content,encoding="utf-8")
                q=target/path
                q.parent.mkdir(parents=True,exist_ok=True)
                q.write_text("human-owned original",encoding="utf-8")
            report=preview(candidate,target)
            self.assertEqual(report["conflicts"],1)
            self.assertEqual(q.read_text(),"human-owned original")

    def test_reject_unsafe_or_unknown_inputs(self):
        for field,value in (("method_id","METHOD-UNKNOWN"),("name","../outside"),
                            ("references",["../outside"]),("references",[".git/config"]),
                            ("references",["Docs/a","docs/A"]),("role_ids",["ROLE-UNKNOWN"]),
                            ("description","line one\nline two")):
            with self.subTest(field=field,value=value):
                spec=copy.deepcopy(self.spec)
                spec["skills"][0][field]=value
                with self.assertRaises(ValueError):
                    render(self.blueprint,spec)

    def test_no_extra_skill_required(self):
        r=render(self.blueprint,{**self.spec,"skills":[]})
        self.assertEqual(r["skill_files"],{})
        self.assertEqual(r["entry_routes"],[])
        self.assertIn("bootstrap/skill-adapters.md",REFERENCES)
