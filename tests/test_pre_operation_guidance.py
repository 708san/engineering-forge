"""Traceability checks; no claim of semantic or independent acceptance."""
from pathlib import Path
import re
import unittest
from forge_pack import REFERENCES

ROOT = Path(__file__).resolve().parents[1]

class PreOperationGuidanceTests(unittest.TestCase):
    def test_guidance_available_in_both_entrypoints(self):
        for name in ("engineering-depth", "git-strategy", "integrated-strategy", "release-and-evaluation"):
            path = "knowledge/" + name + ".md"
            self.assertIn(path, REFERENCES)
            self.assertTrue((ROOT / path).is_file())
            self.assertIn(path, (ROOT / "START.md").read_text(encoding="utf-8"))
            self.assertIn("references/" + path, (ROOT / "distribution/SKILL.md").read_text(encoding="utf-8"))

    def test_eight_skills_reference_packaged_guidance(self):
        skills = [p for p in REFERENCES if p.startswith(".agents/skills/")]
        self.assertEqual(len(skills), 8)
        for skill in skills:
            path = ROOT / skill
            refs = re.findall(r"\x60(\.\./\.\./\.\./knowledge/(?:engineering-depth|git-strategy|integrated-strategy|release-and-evaluation)\.md)\x60",
                              path.read_text(encoding="utf-8"))
            self.assertTrue(refs, skill)
            for ref in refs:
                target = (path.parent / ref).resolve()
                self.assertTrue(target.is_file())
                self.assertIn(target.relative_to(ROOT).as_posix(), REFERENCES)

    def test_coverage_matrix_all_cases_and_real_paths(self):
        text = (ROOT / "evaluation/pre-operation-coverage.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| (U\d\d) \| ([^|]+) \|", text, re.M)
        self.assertEqual([i for i, _ in rows], [f"U{i:02d}" for i in range(1, 19)])
        for _, path in rows:
            self.assertTrue((ROOT / path.strip()).is_file(), path)
        self.assertIn("正式受入の状態は変更しない", text)

    def test_operational_scope_and_evidence_packaged(self):
        for path in ('evaluation/pre-operation-coverage.md', 'evaluation/domain-calibration.md', 'evaluation/operational-readiness.md'):
            self.assertIn(path, REFERENCES)
            self.assertTrue((ROOT / path).is_file())
        text = (ROOT / 'evaluation/operational-readiness.md').read_text(encoding='utf-8')
        self.assertEqual(re.findall(r'^\| (G\d) \|', text, re.M), [f'G{i}' for i in range(1, 8)])
        self.assertIn('独立審査ではない', text)
