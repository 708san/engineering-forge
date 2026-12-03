import json
from pathlib import Path
import unittest
from forge_catalog import Catalog
from forge_local_checks import blueprint, progress, parse, runtime_matches, MAX_INPUT

ROOT = Path(__file__).resolve().parents[1]


class LocalCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT, 'HEAD')
        cls.commit = cls.catalog.commit
        cls.candidate = (ROOT / 'examples/portable-candidate/blueprint.json').read_text(encoding='utf-8')
        cls.baseline = (ROOT / 'examples/portable-candidate/baseline.example.json').read_text(encoding='utf-8')

    def test_runtime_observation(self):
        self.assertTrue(runtime_matches(ROOT, self.commit))
        self.assertFalse(runtime_matches(ROOT, '0'*40))

    def test_validate_baseline_and_protected_change(self):
        result = blueprint(self.catalog, self.commit, self.candidate, 'compare_baseline', self.baseline)
        self.assertEqual(result['structural_check'], 'pass')
        self.assertFalse(result['approval_verified'])
        changed = json.loads(self.candidate)
        changed['outcomes'][0]['mandatory'] = False
        result = blueprint(self.catalog, self.commit, json.dumps(changed), 'compare_baseline', self.baseline)
        self.assertEqual(result['structural_check'], 'fail')

    def test_reject_bad_json_and_modes(self):
        for x in ('{"a": 1, "a": 2}', '{"a": NaN}', 'x'*(MAX_INPUT+1)):
            with self.assertRaises(ValueError):
                parse(x)
        for mode, base in [('compare_baseline', None), ('new_proposal', self.baseline), ('unknown', None), ('compare_baseline', 'null')]:
            with self.assertRaises(ValueError):
                blueprint(self.catalog, self.commit, self.candidate, mode, base)
        with self.assertRaises(ValueError):
            blueprint(self.catalog, '0'*40, self.candidate, 'new_proposal')

    def test_progress_not_observed(self):
        result = progress(self.catalog, self.commit, (ROOT / 'examples/progress-ledger.json').read_text(), 'synthetic-r1')
        self.assertFalse(result['project_revision_observed'])
        self.assertFalse(result['approval_verified'])
