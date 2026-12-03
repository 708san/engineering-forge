import hashlib
import io
from pathlib import Path
import tempfile
import unittest
import zipfile
from forge_catalog import Catalog, CORE
from forge_integrate import git
from forge_pack import build, SOURCE_FILES, PREFIX, REFERENCES

ROOT = Path(__file__).resolve().parents[1]


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.repo = Path(temp.name)
        git(cls.repo, 'init', '-q')
        git(cls.repo, 'config', 'user.name', 'Test')
        git(cls.repo, 'config', 'user.email', 'test@example.invalid')
        for name in SOURCE_FILES:
            p = cls.repo / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes((ROOT / name).read_bytes())
        git(cls.repo, 'add', '.')
        git(cls.repo, 'commit', '-qm', 'fixture')
        cls.catalog = Catalog(cls.repo, 'HEAD')

    def test_all_pack_references_match_catalog(self):
        raw, meta = build(self.repo, self.catalog.commit)
        self.assertEqual(meta['source_commit'], self.catalog.commit)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for item in self.catalog.list(self.catalog.commit)['references']:
                p = item['path']
                data = z.read(PREFIX + 'references/' + p)
                self.assertEqual(item['sha256'], hashlib.sha256(data).hexdigest())
                self.assertEqual(self.catalog.read(self.catalog.commit, p)['content'].encode(), data)
        self.assertEqual(len(self.catalog.list(self.catalog.commit)['references']), len(REFERENCES))
        self.assertTrue(set(CORE) <= set(REFERENCES))

    def test_reject_wrong_version_and_unlisted_paths(self):
        with self.assertRaises(ValueError):
            self.catalog.read('a'*40, 'START.md')
        for p in ('../secret', '/etc/passwd', 'START.md/..', '.git/config', 'forge.py'):
            with self.subTest(p=p), self.assertRaises(ValueError):
                self.catalog.read(self.catalog.commit, p)

    def test_dirty_worktree_is_not_read(self):
        p = self.repo / 'START.md'
        original = p.read_bytes()
        try:
            p.write_text('secret uncommitted')
            self.assertEqual(Catalog(self.repo, self.catalog.commit).read(self.catalog.commit, 'START.md')['content'].encode(), original)
        finally:
            p.write_bytes(original)

    def test_search_bounds(self):
        r = self.catalog.search(self.catalog.commit, 'START.md', 2)
        self.assertGreater(r['total_matches'], 0)
        self.assertLessEqual(len(r['results']), 2)
        self.assertEqual(r['search_mode'], 'literal_casefold')
        for query, limit in [('', 1), ('x'*201, 1), ('a', 21), ('a', True)]:
            with self.assertRaises(ValueError):
                self.catalog.search(self.catalog.commit, query, limit)

    def test_explicit_source_not_latest_claim(self):
        self.assertFalse(self.catalog.version()['current_verified'])
        self.assertFalse(self.catalog.version()['approval_verified'])
        with self.assertRaises(ValueError):
            Catalog(self.repo, '--help')
