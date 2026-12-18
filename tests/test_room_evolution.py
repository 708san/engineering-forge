"""Exercise retained foundation mappings against a detached product, not a blind trial."""
from pathlib import Path
import shutil
import tempfile
import unittest

from forge_foundation import fingerprint, observe_local
from forge_target_gate import inspect, sha

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples' / 'room-conflicts'


class RoomEvolution(unittest.TestCase):
    def test_copied_project_boundary_regression_restore_and_stale_design(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'detached'
            shutil.copytree(EXAMPLE, target)
            files = ['DEVELOP.md', 'rooms.py', 'test_rooms.py']
            plan = {
                'project': 'room',
                'requirements': [{'id': 'R1', 'expectation': 'allow exact clearance',
                                  'acceptance': 'all same-room conflicts, default zero'}],
                'needs': [{'id': 'N1', 'requirements': ['R1'], 'capability': 'interval reasoning',
                           'criterion': 'compare all pairs with the active set',
                           'due': 'before distribution', 'level': 'used'}],
            }
            gate = {
                'format': 1, 'project': 'room', 'entrypoint': files[0], 'inputs': files,
                'protected': {'test_rooms.py': sha((EXAMPLE / 'test_rooms.py').read_bytes())},
                'checks': [{'id': 'pairs', 'argv': ['python', '-m', 'unittest', '-v', 'test_rooms'],
                            'timeout_seconds': 20}],
            }
            pin = fingerprint(plan)
            binding = {'plan_sha256': pin, 'quality_plan_sha256': fingerprint(gate),
                       'mappings': [{'id': 'N1', 'assets': files, 'checks': ['pairs']}]}
            binding_pin = fingerprint(binding)
            version = inspect(target, gate)['input_revision']
            obs = {'project': 'room', 'foundation_revision': version, 'responses': [
                {'id': 'N1', 'method': 'sweep vs pairs', 'basis': 'adjacent and contained intervals',
                 'asset': 'test_rooms.py', 'owner': 'developer', 'state': 'used',
                 'revision': version, 'evidence': 'test_rooms.Contract.test_against_pairs',
                 'blocker': ''}]}

            def evaluate():
                return observe_local(plan, obs, pin, target, gate, binding, binding_pin, execute=True)

            first = evaluate()
            self.assertEqual(first['assessment'], 'local_review_candidate', first['gaps'])
            self.assertFalse(first['independent_review_verified'])
            code = target / 'rooms.py'
            original = code.read_bytes()
            faulty = original.replace(b'expiry[0][0] <= start', b'expiry[0][0] < start')
            self.assertNotEqual(faulty, original)
            code.write_bytes(faulty)
            failed = evaluate()
            self.assertIn('local_check_unresolved:N1:pairs', failed['gaps'])
            self.assertEqual(failed['local_observation']['checks'][0]['state'], 'fail')
            code.write_bytes(original)
            guide = target / 'DEVELOP.md'
            saved = guide.read_bytes()
            guide.write_bytes(saved + b'\nChanged contract pending review.\n')
            stale = evaluate()
            self.assertEqual(stale['local_observation']['assessment'], 'checks_passed')
            self.assertIn('declared_revision_differs_from_local_inputs', stale['gaps'])
            self.assertEqual(stale['assessment'], 'review_required')
            guide.write_bytes(saved)
            restored = evaluate()
            self.assertEqual(restored['local_input_revision'], version)
            self.assertEqual(restored['assessment'], 'local_review_candidate')
