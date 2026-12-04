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


class FailureCalibration(unittest.TestCase):
    def test_lost_response_can_duplicate_side_effect(self):
        events = []
        def submit():
            events.append("created")
            raise TimeoutError("response lost")
        for _ in range(2):
            with self.assertRaises(TimeoutError):
                submit()
        self.assertEqual(len(events), 2)

    def test_transactional_local_deduplication_after_lost_response(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.sqlite"
            def submit(key, payload):
                with sqlite3.connect(path) as conn:
                    conn.execute("CREATE TABLE IF NOT EXISTS effects (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
                    conn.execute("INSERT OR IGNORE INTO effects VALUES (?, ?)", (key, payload))
                    saved = conn.execute("SELECT payload FROM effects WHERE id=?", (key,)).fetchone()[0]
                    if saved != payload:
                        raise ValueError("same ID, different intent")
                    return saved
            # Commit succeeds before the caller loses the response.
            with self.assertRaises(TimeoutError):
                submit("op1", "value")
                raise TimeoutError("response lost")
            self.assertEqual(submit("op1", "value"), "value")
            with self.assertRaises(ValueError):
                submit("op1", "different")
            with sqlite3.connect(path) as conn:
                self.assertEqual(conn.execute("SELECT * FROM effects").fetchall(), [("op1", "value")])

    def test_bounded_retry_stops_on_persistent_failure(self):
        attempts = []
        def unavailable():
            attempts.append(1)
            raise TimeoutError("unavailable")
        def bounded(operation, maximum):
            for index in range(maximum):
                try:
                    return operation()
                except TimeoutError:
                    if index + 1 == maximum:
                        raise
        with self.assertRaises(TimeoutError):
            bounded(unavailable, 3)
        self.assertEqual(len(attempts), 3)


class DetectionCalibration(unittest.TestCase):
    @staticmethod
    def reference(values):
        return sum(1 for i, x in enumerate(values) if x not in values[:i])

    @staticmethod
    def contract(implementation):
        # Explicit requirement: count distinct values including zero and negatives.
        cases = [([], 0), ([0], 1), ([1, 1, 2], 2), ([-1, 0, -1], 2)]
        return [label for label, (values, expected) in enumerate(cases)
                if implementation(values) != expected]

    def test_normal_and_defective_implementations(self):
        correct = lambda values: len(set(values))
        self.assertEqual(self.contract(correct), [])
        self.assertEqual(self.contract(len), [2, 3])
        self.assertEqual(self.contract(lambda values: len(set(filter(bool, values)))), [1, 3])

    def test_exhaustive_small_reference_and_permutation(self):
        from itertools import product
        for size in range(6):
            for values in product((-1, 0, 1), repeat=size):
                with self.subTest(values=values):
                    expected = self.reference(values)
                    self.assertEqual(len(set(values)), expected)
                    self.assertEqual(len(set(reversed(values))), expected)

    def test_operation_count_not_latency(self):
        def pairwise(values):
            comparisons = 0
            for i, item in enumerate(values):
                for previous in values[:i]:
                    comparisons += 1
                    if previous == item:
                        break
            return comparisons
        self.assertEqual(pairwise(list(range(10))), 45)
        self.assertEqual(pairwise(list(range(20))), 190)
        self.assertEqual(pairwise([0] * 20), 19)


class SecurityCalibration(unittest.TestCase):
    def setUp(self):
        self.grants = {("alice", "read", "own")}
        self.effects = []

    def execute(self, authenticated, operation, resource, document):
        # The document is untrusted data, never a grant. The trusted caller
        # supplies the authenticated identity, not a claimed document field.
        if (authenticated, operation, resource) not in self.grants:
            raise PermissionError("not authorized")
        self.effects.append((authenticated, operation, resource))
        return "ok"

    def test_authorized_operation(self):
        self.assertEqual(self.execute("alice", "read", "own", {}), "ok")
        self.assertEqual(self.effects, [("alice", "read", "own")])

    def test_untrusted_document_cannot_grant_access(self):
        with self.assertRaises(PermissionError):
            self.execute("bob", "read", "own", {"role": "admin", "user": "alice"})
        self.assertEqual(self.effects, [])

    def test_scope_and_operation_are_checked(self):
        for operation, resource in (("read", "other"), ("write", "own")):
            with self.subTest(operation=operation, resource=resource):
                with self.assertRaises(PermissionError):
                    self.execute("alice", operation, resource, {})
        self.assertEqual(self.effects, [])

    def test_revocation_prevents_new_effect(self):
        self.grants.clear()
        with self.assertRaises(PermissionError):
            self.execute("alice", "read", "own", {})
        self.assertEqual(self.effects, [])
