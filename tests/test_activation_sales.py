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
