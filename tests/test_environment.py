import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from forge_environment import probe

ROOT=Path(__file__).resolve().parents[1]


class EnvironmentTests(unittest.TestCase):
    def test_real_scratch_observation_and_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            keep=base/"existing.txt"
            keep.write_text("human")
            result=probe(base)
            self.assertTrue(result["local_roundtrip_observed"])
            self.assertTrue(all(x=="observed" for x in result["observations"].values()))
            self.assertEqual(list(base.iterdir()),[keep])
            self.assertEqual(keep.read_text(),"human")
            for k in ("host_persistence_verified","cross_session_verified","operation_authority_verified",
                      "remote_write_verified","native_loading_verified","enforcement_verified","readiness_verified"):
                self.assertFalse(result[k])

    def test_cli_requires_scratch_permission(self):
        with tempfile.TemporaryDirectory() as d:
            args=[sys.executable,"-B",str(ROOT/"forge.py"),"environment","--scratch",d]
            r=subprocess.run(args,capture_output=True,text=True,timeout=20)
            self.assertNotEqual(r.returncode,0)
            self.assertEqual(list(Path(d).iterdir()),[])
            r=subprocess.run(args+["--confirm"],capture_output=True,text=True,timeout=20)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertTrue(json.loads(r.stdout)["local_roundtrip_observed"])
            self.assertEqual(list(Path(d).iterdir()),[])

    def test_linked_or_missing_scratch_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            target=base/"real"
            target.mkdir()
            link=base/"link"
            link.symlink_to(target,target_is_directory=True)
            for path in (link,base/"missing"):
                with self.assertRaises(ValueError):
                    probe(path)
            self.assertEqual(list(target.iterdir()),[])
