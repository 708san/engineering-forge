"""Public calibration, not independent AI evaluation."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class AllocationCalibrationTests(unittest.TestCase):
    def test_standalone_candidate_and_restore(self):
        source = Path(__file__).resolve().parents[1] / "examples/calibration-allocation"
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "standalone"
            shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__"))
            env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
            def run(*args):
                return subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", *args],
                                      cwd=destination, env=env, capture_output=True, text=True, timeout=30)
            path = destination / "allocation.py"
            candidate = path.read_bytes()
            fingerprint = hashlib.sha256(candidate).digest()
            result = run("test_allocation")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            path.write_bytes((destination / "baseline.py").read_bytes())
            legacy = run("test_allocation.ReservationTests.test_normal_legacy")
            self.assertEqual(legacy.returncode, 0, legacy.stdout + legacy.stderr)
            failure = run("test_allocation.ReservationTests.test_atomicity_discriminates_baseline")
            self.assertNotEqual(failure.returncode, 0)
            self.assertIn("AssertionError", failure.stderr)
            path.write_bytes(candidate)
            self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), fingerprint)
            restored = run("test_allocation")
            self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)
