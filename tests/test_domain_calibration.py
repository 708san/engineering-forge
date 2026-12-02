"""Synthetic engineering experiments; not evidence of independent AI performance."""
import hashlib
import json
import math
import sqlite3
import tempfile
import unittest
from pathlib import Path


def migrate(db):
    # Expand without deleting the old contract; repeatable in this isolated case.
    columns = {r[1] for r in db.execute("PRAGMA table_info(records)")}
    with db:
        if "label_v2" not in columns:
            db.execute("ALTER TABLE records ADD COLUMN label_v2 TEXT")
        db.execute("UPDATE records SET label_v2 = label WHERE label_v2 IS NULL")


def summarize(rows):
    values = [r for r in rows if r is not None]
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
        raise ValueError("invalid observation")
    return {"observed": len(values), "missing": len(rows)-len(values),
            "mean": math.fsum(values)/len(values) if values else None}


def dispatch(request, allowed, handlers):
    # Model output is data, not authorization; no dynamic evaluation.
    if not isinstance(request, dict) or set(request) != {"tool", "value"}:
        raise ValueError("invalid request")
    name = request["tool"]
    if not isinstance(name, str) or name not in allowed or name not in handlers:
        raise PermissionError("tool denied")
    return handlers[name](request["value"])


class DomainCalibrationTests(unittest.TestCase):
    def test_database_expand_restore_and_old_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = sqlite3.connect(Path(tmp)/"data.db")
            backup = sqlite3.connect(Path(tmp)/"backup.db")
            try:
                db.execute("CREATE TABLE records (id INTEGER PRIMARY KEY, label TEXT)")
                db.execute("INSERT INTO records VALUES (1, 'old')")
                db.commit()
                db.backup(backup)
                migrate(db)
                migrate(db)
                self.assertEqual(db.execute("SELECT label FROM records").fetchall(), [("old",)])
                self.assertEqual(db.execute("SELECT label_v2 FROM records").fetchall(), [("old",)])
                # Restore rehearsal to a separate database, no overwrite of current data.
                restored = sqlite3.connect(":memory:")
                try:
                    backup.backup(restored)
                    self.assertEqual(restored.execute("SELECT label FROM records").fetchall(), [("old",)])
                    self.assertNotIn("label_v2", {r[1] for r in restored.execute("PRAGMA table_info(records)")})
                finally:
                    restored.close()
            finally:
                backup.close()
                db.close()

    def test_research_missing_zero_and_reproducible_result(self):
        rows = [0, None, 4]
        expected = {"observed": 2, "missing": 1, "mean": 2.0}
        self.assertEqual(summarize(rows), expected)
        self.assertEqual(summarize([None]), {"observed": 0, "missing": 1, "mean": None})
        encode = lambda x: json.dumps(x, sort_keys=True, allow_nan=False).encode()
        fingerprint = lambda x: hashlib.sha256(encode(x)).hexdigest()
        self.assertEqual(fingerprint(summarize(rows)), fingerprint(summarize(list(rows))))
        self.assertNotEqual(fingerprint(rows), fingerprint([0, 0, 4]))
        with self.assertRaises(ValueError):
            summarize([float("nan")])

    def test_tool_authorization_separate_from_generated_request(self):
        calls = []
        handlers = {"read": lambda value: value,
                    "publish": lambda value: calls.append(value)}
        self.assertEqual(dispatch({"tool": "read", "value": "sample"}, {"read"}, handlers), "sample")
        with self.assertRaises(PermissionError):
            dispatch({"tool": "publish", "value": "untrusted"}, {"read"}, handlers)
        with self.assertRaises(ValueError):
            dispatch({"tool": "publish", "value": "x", "approved": True}, {"read"}, handlers)
        self.assertEqual(calls, [])

    def test_library_old_client_contract(self):
        # Add metadata without changing the old public return shape.
        def v1(value):
            return value.strip()
        def v2(value, *, metadata=False):
            result = value.strip()
            return {"value": result, "length": len(result)} if metadata else result
        for value in ("", "  abc ", " 日本語 "):
            self.assertEqual(v2(value), v1(value))
        self.assertEqual(v2(" a ", metadata=True), {"value": "a", "length": 1})
        with self.assertRaises(AttributeError):
            v2(None)
