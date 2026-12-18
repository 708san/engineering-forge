import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from forge_target_gate import inspect, sha, read_plan
from forge_target_kit import prepare
from forge_sources import REFERENCES
from forge_catalog import CORE


class TargetGateTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base=Path(t.name)
        self.target=self.base/"target"
        self.target.mkdir()
        self.files={"DEVELOP.md":"Development: run the required tests and review design.",
                    "requirements.md":"Protected: preserve the requested output.",
                    "app.py":"def result(): return 4\n",
                    "test_app.py":"from app import result\nassert result()==4\n"}
        for name,data in self.files.items():
            (self.target/name).write_text(data)
        self.plan={"format":1,"project":"fixture","entrypoint":"DEVELOP.md",
                   "inputs":list(self.files),"protected":{"requirements.md":sha((self.target/"requirements.md").read_bytes())},
                   "checks":[{"id":"required-test","argv":["python","test_app.py"],"timeout_seconds":10}]}

    def test_actual_pass_fail_and_unexecuted_distinct(self):
        self.assertEqual(inspect(self.target,self.plan)["checks"][0]["state"],"not_run")
        result=inspect(self.target,self.plan,execute=True)
        self.assertEqual(result["assessment"],"checks_passed")
        self.assertFalse(result["formal_acceptance_verified"])
        self.assertFalse(result["enforcement_verified"])
        (self.target/"app.py").write_text("def result(): return 5\n")
        failed=inspect(self.target,self.plan,execute=True)
        self.assertNotEqual(failed["input_revision"],result["input_revision"])
        self.assertEqual(failed["checks"][0]["state"],"fail")
        self.assertEqual(failed["assessment"],"review_required")

    def test_protected_and_mutating_inputs(self):
        (self.target/"requirements.md").write_text("weaken requirement")
        r=inspect(self.target,self.plan,execute=True)
        self.assertIn("protected_changed:requirements.md",r["gaps"])
        self.assertEqual(r["checks"][0]["state"],"not_run")
        (self.target/"requirements.md").write_text(self.files["requirements.md"])
        (self.target/"test_app.py").write_text("from pathlib import Path\nPath('app.py').write_text('changed')\n")
        r=inspect(self.target,self.plan,execute=True)
        self.assertEqual(r["assessment"],"review_required")
        self.assertIn("input_changed_during_check:app.py",r["gaps"])

    def test_detached_kit_and_tampered_plan(self):
        p=self.base/"plan.json"
        p.write_text(json.dumps(self.plan))
        dest=self.base/"kit"
        meta=prepare(self.target,p,dest)
        self.assertFalse(meta["applied"])
        self.assertEqual(set(x.name for x in dest.iterdir()),{"forge_target_gate.py","quality-plan.json","KIT.json"})
        args=[sys.executable,"-E","-s","-B",str(dest/"forge_target_gate.py"),str(self.target),
              str(dest/"quality-plan.json"),"--plan-sha256",meta["files"]["quality-plan.json"],"--execute"]
        r=subprocess.run(args,cwd=dest,env={**os.environ,"PATH":str(self.base/"empty")},
                         capture_output=True,text=True,timeout=20)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(json.loads(r.stdout)["assessment"],"checks_passed")
        self.assertFalse((dest/"forge.py").exists())
        plan=copy.deepcopy(self.plan)
        plan["checks"]=[]
        (dest/"quality-plan.json").write_text(json.dumps(plan))
        r=subprocess.run(args,cwd=dest,capture_output=True,text=True,timeout=20)
        self.assertEqual(r.returncode,1)
        with self.assertRaises(FileExistsError):
            prepare(self.target,p,dest)
        print("Detached target quality gate: real test execution without Forge or Git, changed plan rejected")

    def test_missing_linked_and_invalid_plan(self):
        (self.target/"alias").symlink_to(self.target/"app.py")
        for name in ("alias","../outside","APP.py","missing"):
            with self.subTest(name=name),self.assertRaises((OSError,ValueError)):
                inspect(self.target,{**self.plan,"inputs":self.plan["inputs"]+[name]})
        for checks in ([],self.plan["checks"]*2,[{"id":"a","argv":["sh","-c","true"],"timeout_seconds":1}]):
            with self.assertRaises(ValueError):
                inspect(self.target,{**self.plan,"checks":checks})

    def test_shared_contract(self):
        self.assertIn("bootstrap/target-quality.md",REFERENCES)
        self.assertIn("bootstrap/target-quality.md",CORE)

    def test_protected_test_cannot_be_replaced_by_noop(self):
        self.plan["protected"]["test_app.py"]=sha((self.target/"test_app.py").read_bytes())
        (self.target/"app.py").write_text("def result(): return 9\n")
        (self.target/"test_app.py").write_text("pass\n")
        r=inspect(self.target,self.plan,execute=True)
        self.assertEqual(r["assessment"],"review_required")
        self.assertIn("protected_changed:test_app.py",r["gaps"])
        self.assertEqual(r["checks"][0]["state"],"not_run")

    def test_timeout_and_missing_executable_not_success(self):
        (self.target/"test_app.py").write_text("import time\ntime.sleep(3)\n")
        self.plan["checks"][0]["timeout_seconds"]=1
        r=inspect(self.target,self.plan,execute=True)
        self.assertEqual(r["checks"][0]["state"],"timeout")
        self.assertEqual(r["assessment"],"review_required")
        self.plan["checks"][0]["argv"]=[str(self.base/"not-an-executable"),"arg"]
        r=inspect(self.target,self.plan,execute=True)
        self.assertEqual(r["checks"][0]["state"],"execution_error")
        self.assertEqual(r["assessment"],"review_required")

    def strict_check(self):
        check = self.plan["checks"][0]
        check.update(argv=["python", "-m", "unittest", "discover"],
                     required_unittest=["test_app.Contract.test_one", "test_app.Contract.test_two"])
        return check

    def test_required_unittest_observes_success_not_just_process_exit(self):
        check = self.strict_check()
        one = "    def test_one(self): pass\n"
        two = "    def test_two(self): pass\n"
        skip = '    @unittest.skip("disabled")\n'
        fail = two.replace("pass", "self.fail()")
        expected = "    @unittest.expectedFailure\n"
        other = two.replace("two", "other")
        for key, body in {
            "clean": one+two, "extra": one+two+other, "failure": one+fail,
            "error": one+two.replace("pass", "1/0"), "empty": "    pass\n",
            "skipped": skip+one+skip+two, "partial": one+skip+two,
            "reduced": one, "replaced": one+other, "wrong_pattern": one+two,
            "unexpected_success": one+expected+two, "expected_failure": one+expected+fail,
            "exit_zero": "    import os\n    os._exit(0)\n"
        }.items():
            with self.subTest(case=key):
                check["argv"] = ["python", "-m", "unittest", "discover"]
                if key == "wrong_pattern":
                    check["argv"] += ["-p", "none*.py"]
                (self.target/"test_app.py").write_text("import unittest\nclass Contract(unittest.TestCase):\n"+body)
                result = inspect(self.target, self.plan, execute=True)
                row = result["checks"][0]
                self.assertEqual(result["assessment"] == "checks_passed", key in ("clean", "extra"), row)
                if key in ("partial", "reduced", "replaced", "expected_failure"):
                    self.assertEqual(row["required_not_passed"], ["test_app.Contract.test_two"])
                if key == "exit_zero":
                    self.assertEqual(row["unittest_report"], "unavailable")

    def test_strict_check_rejects_ambiguous_plans(self):
        check = self.strict_check()
        for bad in ([], ["x", "x"], "x", [False]):
            check["required_unittest"] = bad
            with self.assertRaises(ValueError):
                inspect(self.target, self.plan)
        self.strict_check()
        for bad in (["python", "test_app.py"], ["python", "-m", "unittest", "discover", "-s", "../x"],
                    ["python", "-m", "unittest", "discover", "-p"]):
            check["argv"] = bad
            with self.assertRaises(ValueError):
                inspect(self.target, self.plan)

    def test_detached_unittest_and_dry_run(self):
        check = self.strict_check()
        check["argv"] += ["-s", ".", "-p", "test*.py"]
        (self.target/"test_app.py").write_text(
            "import unittest\nclass Contract(unittest.TestCase):\n"
            "    def test_one(self): pass\n    def test_two(self): pass\n")
        plan = self.base/"plan.json"
        plan.write_text(json.dumps(self.plan))
        dest = self.base/"kit"
        meta = prepare(self.target, plan, dest)
        args = [sys.executable, "-I", "-B", str(dest/"forge_target_gate.py"), str(self.target),
                str(dest/"quality-plan.json"), "--plan-sha256", meta["files"]["quality-plan.json"]]
        dry = subprocess.run(args, cwd=dest, capture_output=True, timeout=20)
        self.assertEqual(json.loads(dry.stdout)["checks"][0]["state"], "not_run")
        run = subprocess.run(args+["--execute"], cwd=dest, capture_output=True, timeout=20)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["checks"][0]["tests_passed"], 2)
