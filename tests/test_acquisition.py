"""Structural regression checks; not proof of anonymous network access."""
from pathlib import Path
import unittest
from forge_index import render, tracked
from forge_pack import REFERENCES

ROOT = Path(__file__).resolve().parents[1]


class AcquisitionTests(unittest.TestCase):
    def test_source_index_matches_tracked_paths(self):
        index = (ROOT / "INDEX.md").read_text(encoding="utf-8")
        self.assertEqual(index, render(tracked(ROOT)))
        self.assertIn("- `INDEX.md`", index)

    def test_index_includes_core_and_non_markdown(self):
        index = (ROOT / "INDEX.md").read_text(encoding="utf-8")
        for path in ("START.md", "requirements.md", "bootstrap/acquisition.md",
                     ".agents/skills/architect-project/SKILL.md", "forge.py",
                     "distribution/plugin.json", ".github/workflows/tests.yml"):
            self.assertIn("- `" + path + "`", index)
            self.assertTrue((ROOT / path).is_file())

    def test_acquisition_packaged_and_linked(self):
        for path in ("INDEX.md", "bootstrap/acquisition.md"):
            self.assertIn(path, REFERENCES)
        for path in ("START.md", "USAGE.md", "bootstrap/current.md",
                     "bootstrap/quickstart.md", "bootstrap/distribution.md",
                     "distribution/SKILL.md"):
            self.assertIn("acquisition.md", (ROOT / path).read_text(encoding="utf-8"))

    def test_prompt_contains_fallback_without_reading_entry(self):
        guide = (ROOT / "USAGE.md").read_text(encoding="utf-8")
        first = guide.split("```text\n", 1)[1].split("```", 1)[0]
        self.assertIn("https://api.github.com/repos/708san/engineering-forge/branches/current", first)
        self.assertIn("https://raw.githubusercontent.com/708san/engineering-forge/current/START.md", first)
        self.assertLessEqual(len(first.strip().splitlines()), 4)

    def test_documented_pin_and_failure_boundaries(self):
        doc = (ROOT / "bootstrap/acquisition.md").read_text(encoding="utf-8")
        for phrase in ("commit.sha", "object.sha", "<COMMIT>/<PATH>", "truncated=true",
                       "適用済みと報告しない", "通信制限や認証を迂回しない",
                       "ダウンロード・外部サービス・公開サイト・連携の追加を必須としない"):
            self.assertIn(phrase, doc)
