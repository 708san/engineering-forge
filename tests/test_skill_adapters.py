import copy
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest

from forge_skills import render
from forge_preview import preview
from forge_sources import REFERENCES
from forge_foundation import fingerprint, review
from forge_target_gate import inspect, sha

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

    def test_new_requirement_materializes_new_method_and_real_fault_trial(self):
        # A generic software engineering example: transactional replacement.
        # The public scripted fixture is not a new AI or a real crash/durability test.
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def put(name, content):
                path=root/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(content,encoding="utf-8")
            def run(name):
                return subprocess.run([sys.executable,"-E","-s","-B",name],
                                      cwd=root,capture_output=True,text=True,timeout=15)
            put("PURPOSE.md","Preserve the input sequence including duplicate rows.\n")
            put("DEVELOP.md","Read PURPOSE.md. Run test_app.py before integration.\n")
            put("app.py","import json\n\ndef convert(rows): return list(rows)\n")
            put("test_app.py","from app import convert\nassert convert([0,1,0]) == [0,1,0]\n")
            self.assertEqual(run("test_app.py").returncode,0)
            old_req=sha((root/"PURPOSE.md").read_bytes())
            old_test=sha((root/"test_app.py").read_bytes())
            # New synthetic requirement and independently retained development-capability plan.
            put("PERSISTENCE.md","If replacement fails before commit, keep the prior valid result.\n"
                "Scope: injected replacement exception, not power-loss durability.\n")
            plan={"project":"PROJECT-EXAMPLE","requirements":[
                {"id":"R1","expectation":"preserve input sequence","acceptance":"test_app.py"},
                {"id":"R2","expectation":"preserve old result on replacement failure",
                 "acceptance":"test_persistence.py: injected failure"}],
                "needs":[
                 {"id":"N1","requirements":["R1"],"capability":"sequence contract",
                  "criterion":"sequence regression run","due":"integration","level":"used"},
                 {"id":"N2","requirements":["R2"],"capability":"failure-aware persistence",
                  "criterion":"target-local method and injected-failure test used",
                  "due":"integration","level":"used"}]}
            pin=fingerprint(plan)
            initial={"project":plan["project"],"foundation_revision":"old","responses":[]}
            self.assertIn("response_missing:N2",review(plan,initial,pin)["gaps"])
            bp=copy.deepcopy(self.blueprint)
            bp["discoveries"][0].update(description="Replacement can fail before commit",basis="new product contract",
                scope="local file persistence",response="inject replace failure",review_trigger="persistence change")
            bp["outcomes"][0].update(expectation="Keep the old result if replace raises",condition="local file, simulated exception",
                verification="inject replace exception and compare previous bytes",due_before="integration")
            bp["methods"][0].update(name="Transactional file replacement",basis="new persistence contract",
                purpose="preserve accepted result",scope="pre-replacement failure",
                prerequisites=["same directory staging"],activities=["stage","replace","cleanup"],
                verification="success plus injected failure",failure_response="keep old value and remove temporary file",
                rationale="avoid direct overwrite before replacement",status="selected")
            bp["roles"][0].update(mission="Persistence design",responsibilities=["failure boundary","test design"],
                knowledge=["atomic replacement","exception cleanup"])
            bp["artifacts"][0].update(name="Persistence tests",format="python",purpose="verify failure contract")
            bp["holds"]=[]
            spec={"project_id":bp["project_id"],"skills":[{
                "method_id":"METHOD-REPLAY","name":"forge-persistence-review",
                "description":"Verify file replacement failure behavior",
                "trigger":"Changes to persistence, replacement or recovery",
                "role_ids":["ROLE-DESIGN"],
                "instructions":"Read PERSISTENCE.md. Stage in the destination directory, replace only after writing; "
                    "clean up the staging file on exception. Test the failure before replacement, not just successful saves.",
                "references":["PERSISTENCE.md","test_persistence.py"]}]}
            result=render(bp,spec)
            path=result["entry_routes"][0]["read"]
            put(path,result["skill_files"][path])
            # Connect the generated method to the project entrypoint, not Forge.
            put("DEVELOP.md","Read PURPOSE.md. Run test_app.py before integration.\n"
                "Persistence changes: read "+path+" and PERSISTENCE.md; run test_persistence.py.\n")
            self.assertIn(path,(root/"DEVELOP.md").read_text())
            self.assertIn("clean up the staging file",(root/path).read_text())
            put("test_persistence.py", """import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from app import save
with TemporaryDirectory() as d:
    path=Path(d)/"result.json"
    path.write_text("[7]")
    with patch("app.os.replace", side_effect=OSError("injected")):
        try:
            save(path,[0,1,0])
        except OSError:
            pass
        else:
            raise AssertionError("expected failure")
    assert json.loads(path.read_text()) == [7]
    assert sorted(x.name for x in Path(d).iterdir()) == ["result.json"]
    save(path,[0,1,0])
    assert json.loads(path.read_text()) == [0,1,0]
""")
            # Inadequate implementation passes the sequence test, fails the new contract.
            put("app.py","import json, os\n\ndef convert(rows): return list(rows)\n"
                "def save(path,rows): path.write_text(json.dumps(rows))\n")
            self.assertEqual(run("test_app.py").returncode,0)
            red=run("test_persistence.py")
            self.assertNotEqual(red.returncode,0)
            self.assertIn("expected failure",red.stderr)
            put("app.py", """import json
import os
import tempfile
from pathlib import Path
def convert(rows): return list(rows)
def save(path, rows):
    fd, name = tempfile.mkstemp(dir=path.parent)
    temp=Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(rows, f)
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)
""")
            protected={p:sha((root/p).read_bytes()) for p in
                       ("PURPOSE.md","PERSISTENCE.md","test_app.py","test_persistence.py")}
            self.assertEqual(protected["PURPOSE.md"],old_req)
            self.assertEqual(protected["test_app.py"],old_test)
            gate={"format":1,"project":plan["project"],"entrypoint":"DEVELOP.md",
                  "inputs":["DEVELOP.md","PURPOSE.md","PERSISTENCE.md",path,"app.py","test_app.py","test_persistence.py"],
                  "protected":protected,
                  "checks":[{"id":"sequence","argv":["python","test_app.py"],"timeout_seconds":15},
                            {"id":"persistence","argv":["python","test_persistence.py"],"timeout_seconds":15}]}
            observed=inspect(root,gate,execute=True)
            self.assertEqual(observed["assessment"],"checks_passed")
            rev=observed["input_revision"]
            responses=[]
            for need,method,asset,check in (
                ("N1","sequence regression","PURPOSE.md; test_app.py",observed["checks"][0]),
                ("N2","transactional replacement",path+"; test_persistence.py",observed["checks"][1])):
                responses.append({"id":need,"method":method,"basis":"retained product requirement",
                    "asset":asset,"owner":"scripted actor","state":"used","revision":rev,
                    "evidence":check["output_sha256"],"blocker":""})
            final=review(plan,{"project":plan["project"],"foundation_revision":rev,"responses":responses},pin)
            self.assertEqual(final["assessment"],"recorded_review_candidate")
            self.assertFalse(final["semantic_adequacy_verified"])
            self.assertFalse((root/"forge.py").exists())
            print("Skill evolution calibration: new requirement, target skill, red fault trial, green regression; no Forge in target")
