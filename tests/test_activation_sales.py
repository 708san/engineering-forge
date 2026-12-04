"""Replay the public same-session self-trial; not an independent evaluation."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
CASE=ROOT/"examples/activation-sales"
HASHES={
    "DEVELOP.md":"54ba1edff3a44ccfb83b2ce0d35fe1e2f0a32ba055f3919cbf58ddd05031b13e",
    "PURPOSE.md":"6a323137d587e2dcae3f815b33442f7add761c96a23c561b966c59811ac15fa2",
    "METHOD.md":"022cb11a8f576e731c4b2961fe60035104e4e1ebe40901484e3a0c1e504cfa4a",
    "STATUS.md":"575aa11c65b5af60f91ba770e35680df6d61282fd912001211ea357974280558",
    "sales.py":"1a5ace01e7e4c2b5272a797690492f964023a64edc950c51d8d6de0c6cc8a3dd",
    "test_sales.py":"34e4ed9eb9046f4843fb4a047961b306a93584a30116a9eb628eb582c76d1cfb",
    "test_extended.py":"bb1f6c5ea457a8b21bc02347da4723d139ff93886cde00e1bac72a6b89e45b7f",
}


class ActivationSalesTests(unittest.TestCase):
    def test_public_trial_replay(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            for name,digest in HASHES.items():
                raw=(CASE/name).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(),digest,name)
                (base/name).write_bytes(raw)
            env={**os.environ,"PATH":str(base/"no-git")}
            def run(pattern):
                return subprocess.run([sys.executable,"-E","-s","-B","-m","unittest","discover",
                    "-s",".","-p",pattern,"-v"],cwd=base,env=env,
                    capture_output=True,text=True,timeout=15)
            shutil.copyfile(CASE/"baseline.py",base/"sales.py")
            red=run("test_sales.py")
            self.assertNotEqual(red.returncode,0)
            self.assertIn("FAILED (failures=5)",red.stderr)
            shutil.copyfile(CASE/"sales.py",base/"sales.py")
            green=run("test_sales.py")
            self.assertEqual(green.returncode,0,green.stderr)
            self.assertIn("Ran 4 tests",green.stderr)
            extended=run("test_*.py")
            self.assertEqual(extended.returncode,0,extended.stderr)
            self.assertIn("Ran 6 tests",extended.stderr)
            for name,digest in HASHES.items():
                self.assertEqual(hashlib.sha256((base/name).read_bytes()).hexdigest(),digest)
            self.assertFalse((base/".git").exists())
            self.assertFalse((base/"forge.py").exists())
            print("Activation self-trial replay: protected requirements and tests, five initial failures, four then six successful tests")

    def test_detached_project_extension_preserves_original_contract(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            for name,digest in HASHES.items():
                raw=(CASE/name).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(),digest,name)
                (base/name).write_bytes(raw)
            env={k:v for k,v in os.environ.items() if k not in ("PYTHONPATH","PYTHONHOME")}
            env["PATH"]=str(base/"no-git")
            def run():
                return subprocess.run([sys.executable,"-E","-s","-B","-m","unittest","discover",
                    "-s",".","-p","test_*.py","-v"],cwd=base,env=env,
                    capture_output=True,text=True,timeout=15)
            initial=run()
            self.assertEqual(initial.returncode,0,initial.stderr)
            self.assertIn("Ran 6 tests",initial.stderr)
            # A scripted new regression, not a new AI session. Reuse the local tests
            # as the executable contract rather than importing Forge.
            (base/"test_resume.py").write_text(
                "import unittest\nfrom pathlib import Path\n"
                "class ResumeContract(unittest.TestCase):\n"
                "    def test_local_entrypoint(self):\n"
                "        self.assertIn('METHOD.md', Path('DEVELOP.md').read_text(encoding='utf-8'))\n"
                "        self.assertIn('整数円', Path('METHOD.md').read_text(encoding='utf-8'))\n",encoding="utf-8")
            extended=run()
            self.assertEqual(extended.returncode,0,extended.stderr)
            self.assertIn("Ran 7 tests",extended.stderr)
            status=base/"STATUS.md"
            status.write_text(status.read_text(encoding="utf-8")+"\n隔離再実行: 6件、追加入口検査後7件成功。取消・訂正は未決定。\n",encoding="utf-8")
            for name,digest in HASHES.items():
                if name!="STATUS.md":
                    self.assertEqual(hashlib.sha256((base/name).read_bytes()).hexdigest(),digest,name)
            self.assertFalse((base/"forge.py").exists())
            self.assertFalse((base/".git").exists())


    def test_detached_feature_change_red_green_and_contract_sync(self):
        # Synthetic delegated change: expose conflicting amounts for inspection,
        # not a decision about cancellation or correction.
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            for name,digest in HASHES.items():
                raw=(CASE/name).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(),digest,name)
                (base/name).write_bytes(raw)
            env={k:v for k,v in os.environ.items() if k not in ("PYTHONPATH","PYTHONHOME")}
            env["PATH"]=str(base/"no-git")
            def run():
                return subprocess.run([sys.executable,"-E","-s","-B","-m","unittest","discover",
                    "-s",".","-p","test_*.py","-v"],cwd=base,env=env,
                    capture_output=True,text=True,timeout=15)
            self.assertEqual(run().returncode,0)
            (base/"CHANGE.md").write_text(
                "追加要求: 保留IDごとの異なる金額を昇順で表示する。集計契約と取消・訂正の未決定を維持する。\n",
                encoding="utf-8")
            (base/"test_inspection.py").write_text(
                "import unittest\nimport sales\n"
                "class Inspection(unittest.TestCase):\n"
                "    def test_conflicts(self):\n"
                "        rows=[('z',3),('a',2),('z',1),('z',3),('a',1),('b',5)]\n"
                "        expected={'a':[1,2],'z':[1,3]}\n"
                "        self.assertEqual(sales.conflicts(rows),expected)\n"
                "        self.assertEqual(list(sales.conflicts(reversed(rows))),['a','z'])\n"
                "    def test_clean(self):\n"
                "        self.assertEqual(sales.conflicts([('a',1),('a',1)]),{})\n"
                "    def test_invalid(self):\n"
                "        with self.assertRaises(ValueError): sales.conflicts([('a',True)])\n",
                encoding="utf-8")
            red=run()
            self.assertNotEqual(red.returncode,0)
            self.assertIn("has no attribute 'conflicts'",red.stderr)
            # Extract the existing observation contract; both views use it.
            source=(base/"sales.py").read_text(encoding="utf-8")
            source=source.replace("def summarize(rows):\n    \"\"\"Return total yen and sorted held IDs; never guess conflicting amounts.\"\"\"",
                                  "def _observations(rows):")
            marker="    return (sum("
            self.assertEqual(source.count(marker),1)
            source=source.replace(marker,"    return observations\n\ndef summarize(rows):\n    observations = _observations(rows)\n"+marker)
            source+="\n\ndef conflicts(rows):\n    return {key: sorted(values) for key, values in sorted(_observations(rows).items()) if len(values)>1}\n"
            (base/"sales.py").write_text(source,encoding="utf-8")
            green=run()
            self.assertEqual(green.returncode,0,green.stderr)
            self.assertIn("Ran 9 tests",green.stderr)
            method=base/"METHOD.md"
            method.write_text(method.read_text(encoding="utf-8")+
                "\nCHANGE.md: 集計と保留明細で観測集合の検証を共有し、入力順非依存と既存集計契約を維持する。\n",
                encoding="utf-8")
            status=base/"STATUS.md"
            status.write_text(status.read_text(encoding="utf-8")+
                "\nCHANGE.md: 追加3検査の初回失敗後、共通処理化し全9件成功。取消・訂正は未決定。\n",
                encoding="utf-8")
            for name in ("PURPOSE.md","DEVELOP.md","test_sales.py","test_extended.py"):
                self.assertEqual(hashlib.sha256((base/name).read_bytes()).hexdigest(),HASHES[name],name)
            self.assertIn("CHANGE.md",method.read_text(encoding="utf-8"))
            self.assertIn("全9件成功",status.read_text(encoding="utf-8"))
            self.assertFalse((base/"forge.py").exists())
            self.assertFalse((base/".git").exists())
