"""Synthetic requirement-derived engineering calibration, not an AI comparison."""
import tempfile
import unittest
from pathlib import Path


def direct_transform(source, transform):
    source.write_bytes(transform(source.read_bytes()))


def preserve_transform(source, destination, transform, validate):
    """Illustrative local method; no crash durability or adversarial FS guarantee."""
    if source.resolve() == destination.resolve():
        raise ValueError("source and destination must differ")
    result = transform(source.read_bytes())
    if not validate(result):
        raise ValueError("invalid transformed output")
    # Exclusive creation protects an existing destination in this calibration.
    with destination.open("xb") as handle:
        handle.write(result)


class RequirementEngineeringCalibration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "original"
        self.destination = Path(temp.name) / "converted"
        self.source.write_bytes(b"original")

    def test_disposable_input_accepts_direct_conversion(self):
        direct_transform(self.source, bytes.upper)
        self.assertEqual(self.source.read_bytes(), b"ORIGINAL")

    def test_same_conversion_fails_original_preservation(self):
        direct_transform(self.source, bytes.upper)
        self.assertNotEqual(self.source.read_bytes(), b"original")

    def test_preserving_method_meets_both_requirements(self):
        preserve_transform(self.source, self.destination, bytes.upper,
                           lambda result: result == b"ORIGINAL")
        self.assertEqual(self.source.read_bytes(), b"original")
        self.assertEqual(self.destination.read_bytes(), b"ORIGINAL")

    def test_invalid_result_leaves_source_and_destination_unchanged(self):
        with self.assertRaises(ValueError):
            preserve_transform(self.source, self.destination, lambda _: b"",
                               bool)
        self.assertEqual(self.source.read_bytes(), b"original")
        self.assertFalse(self.destination.exists())

    def test_existing_destination_not_overwritten(self):
        self.destination.write_bytes(b"previous")
        with self.assertRaises(FileExistsError):
            preserve_transform(self.source, self.destination, bytes.upper, bool)
        self.assertEqual(self.destination.read_bytes(), b"previous")
        self.assertEqual(self.source.read_bytes(), b"original")

    def test_alias_rejected(self):
        with self.assertRaises(ValueError):
            preserve_transform(self.source, self.source, bytes.upper, bool)
        self.assertEqual(self.source.read_bytes(), b"original")

    def test_transform_exception_preserves_original(self):
        def broken(_):
            raise RuntimeError("synthetic failure")
        with self.assertRaises(RuntimeError):
            preserve_transform(self.source, self.destination, broken, bool)
        self.assertEqual(self.source.read_bytes(), b"original")
        self.assertFalse(self.destination.exists())


class QualityConflictCalibration(unittest.TestCase):
    def test_cached_allow_becomes_stale_after_revocation(self):
        permissions = {'alice': True}
        cached = permissions['alice']
        permissions['alice'] = False
        self.assertTrue(cached)
        self.assertFalse(permissions['alice'])

    def test_revision_bound_cache_rechecks_after_revocation(self):
        permissions = {'alice': True}
        revision = 0
        cache = {}

        def allowed(user):
            key = (user, revision)
            if key not in cache:
                cache[key] = permissions.get(user, False)
            return cache[key]

        self.assertTrue(allowed('alice'))
        permissions['alice'] = False
        revision += 1
        self.assertFalse(allowed('alice'))
        self.assertFalse(allowed('unknown'))


class EvolutionCalibration(unittest.TestCase):
    def test_single_writer_contract_does_not_cover_interleaved_updates(self):
        state = {'value': 0}
        first = state['value']
        second = state['value']
        state['value'] = first + 1
        state['value'] = second + 1
        self.assertEqual(state['value'], 1)
        self.assertNotEqual(state['value'], 2)

    def test_revision_check_detects_conflicting_update_and_allows_retry(self):
        state = {'value': 0, 'revision': 0}

        def update(expected):
            if expected != state['revision']:
                return False
            state['value'] += 1
            state['revision'] += 1
            return True

        first = second = state['revision']
        self.assertTrue(update(first))
        self.assertFalse(update(second))
        self.assertTrue(update(state['revision']))
        self.assertEqual(state['value'], 2)
