"""Check common delivery and entrypoint wiring, not AI compliance."""
from pathlib import Path
import unittest
from forge_sources import REFERENCES
from forge_catalog import CORE

ROOT=Path(__file__).resolve().parents[1]


class ActivationGuidanceTests(unittest.TestCase):
    def test_common_entrypoints(self):
        self.assertIn("bootstrap/activation.md",CORE)
        self.assertIn("bootstrap/activation.md",REFERENCES)
        self.assertIn("evaluation/activation-worked-example.md",REFERENCES)
        for p in ("START.md","distribution/SKILL.md","bootstrap/portable-project.md",
                  "bootstrap/adaptive-operations.md","bootstrap/operational-cycle.md",
                  ".agents/skills/architect-project/SKILL.md",".agents/skills/design-method/SKILL.md",
                  ".agents/skills/review-blueprint/SKILL.md","USAGE.md","OPERATE.md","evaluation/first-use.md"):
            with self.subTest(path=p):
                self.assertIn("activation.md",(ROOT/p).read_text(encoding="utf-8"))

    def test_examples_not_claimed_as_host_trials(self):
        text=(ROOT/"evaluation/activation-worked-example.md").read_text(encoding="utf-8")
        self.assertIn("実AI判断と再開を実行したわけではない",text)
        self.assertIn("未知案件",text)
