"""Regression checks for the public user guide, not AI reasoning quality."""
from pathlib import Path
import re
import unittest
from forge_pack import REFERENCES

ROOT = Path(__file__).resolve().parents[1]


class UsageDocsTests(unittest.TestCase):
    def test_usage_is_packaged_and_linked(self):
        self.assertIn('USAGE.md', REFERENCES)
        self.assertIn('(USAGE.md)', (ROOT/'README.md').read_text(encoding='utf-8'))
        self.assertIn('(../USAGE.md)', (ROOT/'bootstrap/use-cases.md').read_text(encoding='utf-8'))

    def test_all_eight_entry_examples_use_current(self):
        doc = (ROOT/'USAGE.md').read_text(encoding='utf-8')
        cases = doc.split('## 1. 既存プロジェクトに導入する',1)[1].split('## 5. 導入後の日常開発',1)[0]
        prompts = re.findall(r'```text\n(.*?)\n```', cases, re.S)
        self.assertEqual(len(prompts), 8)
        for prompt in prompts:
            self.assertIn('https://github.com/708san/engineering-forge/tree/current', prompt)
            self.assertNotIn('/tree/v0.', prompt)

    def test_relative_guide_links_exist(self):
        doc = (ROOT/'USAGE.md').read_text(encoding='utf-8')
        for target in re.findall(r'\]\(([^)]+)\)', doc):
            if not target.startswith(('https://','http://','#')):
                self.assertTrue((ROOT/target).is_file(), target)

    def test_short_prompt_and_existing_project_resume(self):
        url = 'https://github.com/708san/engineering-forge/tree/current'
        doc = (ROOT/'USAGE.md').read_text(encoding='utf-8')
        first = re.findall(r'```text\n(.*?)\n```', doc, re.S)[0]
        self.assertIn(url, first)
        self.assertLessEqual(len(first.splitlines()), 4)
        start = (ROOT/'START.md').read_text(encoding='utf-8')
        self.assertIn('基盤を無断更新しない', start)
        self.assertIn('対象側の入口・現行正本', start)
        self.assertIn('evaluation/calibration-allocation-observation.md', REFERENCES)
