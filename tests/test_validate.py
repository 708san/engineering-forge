import copy
import tempfile
import unittest
from pathlib import Path
from forge_validate import load, validate, trace_validated

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/portable-candidate'


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.c = load(EXAMPLE / 'blueprint.json')
        self.b = load(EXAMPLE / 'baseline.example.json')

    def test_example(self):
        self.assertEqual(validate(self.c, self.b), [])

    def test_new_proposal(self):
        self.assertEqual(validate(self.c), [])

    def test_novel_method(self):
        self.c['methods'][0]['name'] = '光と素材の新しい比較法'
        self.c['artifacts'][0]['format'] = 'unregistered-format'
        self.assertEqual(validate(self.c, self.b), [])

    def test_duplicate_id(self):
        self.c['roles'].append(copy.deepcopy(self.c['roles'][0]))
        self.assertIn('duplicate record ID', validate(self.c))

    def test_bad_reference(self):
        self.c['methods'][0]['artifact_ids'] = ['ART-ABSENT']
        self.assertTrue(validate(self.c))

    def test_unaddressed(self):
        self.c['methods'] = self.c['holds'] = []
        self.assertTrue(validate(self.c))

    def test_removed_requirement(self):
        self.c['outcomes'] = self.c['methods'] = self.c['holds'] = []
        self.assertTrue(validate(self.c, self.b))

    def test_downgrade(self):
        self.c['outcomes'][0]['mandatory'] = False
        self.assertTrue(validate(self.c, self.b))

    def test_other_project(self):
        self.b['project_id'] = 'PROJECT-OTHER'
        self.assertTrue(validate(self.c, self.b))

    def test_malformed_baseline(self):
        self.assertTrue(validate(self.c, []))

    def test_malformed_candidate(self):
        self.assertTrue(validate({}, self.b))

    def test_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'bad.json'
            p.write_text('{"id": 1, "id": 2}')
            with self.assertRaises(ValueError):
                load(p)

    def test_valid_collaboration(self):
        rid = self.c['roles'][0]['id']
        self.c['collaborations'] = [{'from_role': rid, 'to_role': rid, 'contract': 'self-review'}]
        self.assertEqual(validate(self.c, self.b), [])

    def test_unknown_collaboration_role(self):
        self.c['collaborations'] = [{'from_role': self.c['roles'][0]['id'],
                                    'to_role': 'ROLE-MISSING', 'contract': 'review'}]
        self.assertIn('invalid collaboration reference', validate(self.c, self.b))

    def test_valid_method_artifact_reference(self):
        self.assertTrue(self.c['methods'][0]['artifact_ids'])
        self.assertEqual(validate(self.c, self.b), [])

    def test_trace_keeps_hold_and_proposed_method_separate(self):
        self.assertEqual(validate(self.c, self.b), [])
        r = trace_validated(self.c)
        row = r['outcomes'][0]
        self.assertEqual(row['state'], 'hold_declared')
        self.assertEqual(row['methods'][0]['status'], 'proposed')
        self.assertEqual(row['methods'][0]['artifacts'],
                         [{'artifact_id': 'ART-MAP', 'owner_role': 'ROLE-DESIGN'}])
        self.assertEqual(r['mandatory_holds'], ['OUT-SYNC'])
        self.assertEqual(r['mandatory_without_selected_method'], ['OUT-SYNC'])
        self.assertFalse(r['activation_verified'])
        self.assertFalse(r['approval_verified'])

    def test_trace_selected_does_not_hide_hold_or_claim_execution(self):
        self.c['methods'][0]['status'] = 'selected'
        self.assertEqual(validate(self.c, self.b), [])
        r = trace_validated(self.c)
        self.assertEqual(r['outcomes'][0]['state'], 'hold_declared')
        self.assertEqual(r['mandatory_without_selected_method'], [])
        self.assertFalse(r['runtime_verified'])
        self.c['holds'] = []
        self.assertEqual(trace_validated(self.c)['outcomes'][0]['state'], 'selected_declared')

    def test_trace_distinguishes_trial_proposal_and_inactive(self):
        self.c['holds'] = []
        for status, expected in [('trial', 'trial_declared'), ('proposed', 'proposed_only')]:
            self.c['methods'][0]['status'] = status
            self.assertEqual(validate(self.c, self.b), [])
            self.assertEqual(trace_validated(self.c)['outcomes'][0]['state'], expected)
        self.c['methods'][0]['status'] = 'rejected'
        self.c['outcomes'][0]['mandatory'] = False
        self.assertEqual(validate(self.c), [])
        self.assertEqual(trace_validated(self.c)['outcomes'][0]['state'], 'no_active_method')

    def test_trace_flags_empty_activity_and_unused_links_without_forcing_artifacts(self):
        m = self.c['methods'][0]
        m['activities'] = ['  ']
        m['artifact_ids'] = []
        m['outcome_ids'] = []
        self.assertEqual(validate(self.c, self.b), [])  # explicit hold remains
        r = trace_validated(self.c)
        self.assertEqual(r['active_methods_without_activities'], ['METHOD-REPLAY'])
        self.assertEqual(r['active_methods_without_outcome_links'], ['METHOD-REPLAY'])
        self.assertEqual(r['artifacts_without_active_method_links'], ['ART-MAP'])
        m['activities'] = ['observe directly']
        m['outcome_ids'] = ['OUT-SYNC']
        self.assertEqual(validate(self.c, self.b), [])  # artifacts not mandatory
        self.assertEqual(trace_validated(self.c)['active_methods_without_activities'], [])

    def test_trace_cli_preserves_existing_validation_and_rejects_invalid_graph(self):
        import json
        import subprocess
        import sys
        root = EXAMPLE.parents[1]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'candidate.json'
            path.write_text(json.dumps(self.c), encoding='utf-8')
            cmd = [sys.executable, '-B', str(root / 'forge.py'), 'validate', str(path), '--new-proposal']
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn('declared_trace', json.loads(r.stdout))
            r = subprocess.run([*cmd, '--trace'], capture_output=True, text=True, timeout=20)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)['declared_trace']['mandatory_holds'], ['OUT-SYNC'])
            self.c['methods'][0]['artifact_ids'] = ['ART-ABSENT']
            path.write_text(json.dumps(self.c), encoding='utf-8')
            r = subprocess.run([*cmd, '--trace'], capture_output=True, text=True, timeout=20)
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIsNone(json.loads(r.stdout)['declared_trace'])

if __name__ == '__main__':
    unittest.main()
