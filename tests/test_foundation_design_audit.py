"""Public semantic-review calibration; no independent AI or production service."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from forge_sources import REFERENCES

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/foundation-shared-service"


class FoundationDesignAuditTests(unittest.TestCase):
    def test_knowledge_navigation_references_resolve(self):
        guide = ROOT/"knowledge/README.md"
        section = guide.read_text(encoding="utf-8").split("## 判断から知識を選択する",1)[1].split("## 初期知識",1)[0]
        targets = re.findall(r"\]\(([^)]+\.md)\)",section)
        self.assertGreaterEqual(len(set(targets)),10)
        for name in targets:
            target=(guide.parent/name).resolve()
            self.assertTrue(target.is_file(),name)
            self.assertIn(target.relative_to(ROOT).as_posix(), REFERENCES)
        for path in ("START.md","distribution/SKILL.md","architect-v0.5.md"):
            self.assertIn("knowledge/README.md",(ROOT/path).read_text(encoding="utf-8"))

    def test_standalone_target_contract_and_real_negative_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/"target"
            shutil.copytree(EXAMPLE,target)
            def run():
                return subprocess.run([sys.executable,"-E","-s","-B","test_service.py"],
                                      cwd=target,capture_output=True,text=True,timeout=20)
            baseline=run()
            self.assertEqual(baseline.returncode,0,baseline.stderr)
            app=target/"service.py"
            original=app.read_text(encoding="utf-8")
            # Deliberate tenant filter omission: same item exists for two owners.
            needle='WHERE owner=? AND item=?", (owner,item)).fetchone()'
            self.assertIn(needle,original)
            app.write_text(original.replace(needle,'WHERE item=?", (item,)).fetchone()',1),encoding="utf-8")
            red=run()
            self.assertNotEqual(red.returncode,0)
            self.assertIn("test_owner_boundary_before_and_after_migration",red.stderr)
            # Deliberate premature commit: DDL survives injected exception.
            needle='            if fail_after_ddl:'
            self.assertIn(needle,original)
            app.write_text(original.replace(needle,'            db.commit()\n'+needle,1),encoding="utf-8")
            red=run()
            self.assertNotEqual(red.returncode,0)
            self.assertIn("test_failure_after_ddl_restores_old_schema_and_data",red.stderr)
            app.write_text(original,encoding="utf-8")
            final=run()
            self.assertEqual(final.returncode,0,final.stderr)
            self.assertFalse((target/"forge.py").exists())
            print("Shared service foundation: isolated old/new contracts pass; omitted owner filter and premature commit detected; restored")
