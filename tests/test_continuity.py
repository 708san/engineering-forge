"""Check transport-neutral file handoff and packaged guidance, not host behavior."""
from pathlib import Path
import shutil
import tempfile
import unittest
from forge_handoff import snapshot, verify
from forge_pack import REFERENCES

ROOT = Path(__file__).resolve().parents[1]

class ContinuityTests(unittest.TestCase):
    def test_guidance_reachable_and_packaged(self):
        self.assertIn('bootstrap/continuity.md', REFERENCES)
        for path in ('START.md', 'USAGE.md', 'bootstrap/contract.md',
                     '.agents/skills/architect-project/SKILL.md',
                     '.agents/skills/design-operations/SKILL.md',
                     '.agents/skills/review-blueprint/SKILL.md',
                     'distribution/SKILL.md'):
            with self.subTest(path=path):
                self.assertIn('continuity.md', (ROOT/path).read_text(encoding='utf-8'))

    def test_non_git_copy_and_human_edit(self):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d)/'source'
            source.mkdir()
            for name, body in {'entry.md':'Read purpose and quality.',
                               'purpose.md':'Keep original data.',
                               'quality.md':'Check output and input unchanged.',
                               'state.md':'Test pending.'}.items():
                (source/name).write_text(body, encoding='utf-8')
            spec = dict(project='synthetic file handoff', forge_commit=None,
                        target_commit=None, entrypoint='entry.md',
                        context=['entry.md','purpose.md','quality.md','state.md'],
                        next_actions=['test'], blockers=[])
            manifest = snapshot(source, spec)
            target = Path(d)/'restored'
            shutil.copytree(source, target)
            self.assertFalse((target/'.git').exists())
            result = verify(target, manifest)
            self.assertEqual(result['context_check'], 'match')
            self.assertFalse(result['git_revision_verified'])
            self.assertFalse(result['authority_verified'])
            (target/'quality.md').write_text('Check malformed input too.', encoding='utf-8')
            self.assertEqual(verify(target, manifest)['changed'], ['quality.md'])
            self.assertEqual((source/'quality.md').read_text(encoding='utf-8'),
                             'Check output and input unchanged.')

    def test_missing_required_context_is_not_match(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base/'entry.md').write_text('Read quality.', encoding='utf-8')
            (base/'quality.md').write_text('Test actual result.', encoding='utf-8')
            spec = dict(project='synthetic', forge_commit=None, target_commit=None,
                        entrypoint='entry.md', context=['entry.md','quality.md'],
                        next_actions=[], blockers=[])
            manifest = snapshot(base, spec)
            (base/'quality.md').unlink()
            with self.assertRaises(ValueError):
                verify(base, manifest)
