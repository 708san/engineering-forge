import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from forge_integrate import git
from forge_pack import build, write_new, SOURCE_FILES, PREFIX

ROOT = Path(__file__).resolve().parents[1]


class PackTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        git(self.repo, 'init', '-q')
        git(self.repo, 'config', 'user.name', 'Test')
        git(self.repo, 'config', 'user.email', 'test@example.invalid')
        for name in SOURCE_FILES:
            p = self.repo / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes((ROOT / name).read_bytes())
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-qm', 'source')

    def test_reproducible_provenance(self):
        data, meta = build(self.repo)
        self.assertEqual(data, build(self.repo)[0])
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(json.loads(z.read('plugin.json'))['name'], 'engineering-forge')
            stored = json.loads(z.read(PREFIX + 'references/SOURCE.json'))
            self.assertEqual(stored, meta)
            for name, digest in meta['sha256'].items():
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(), digest)
            self.assertEqual(set(z.namelist()), set(meta['sha256']) | {PREFIX + 'references/SOURCE.json'})
            self.assertFalse(meta['runtime_verified'])

    def test_dirty_and_unlisted_files_are_excluded(self):
        before, _ = build(self.repo)
        (self.repo / 'README.md').write_text('uncommitted private edit')
        (self.repo / 'secret.txt').write_text('unlisted')
        self.assertEqual(before, build(self.repo)[0])

    def test_missing_committed_source_rejected(self):
        git(self.repo, 'rm', 'START.md')
        git(self.repo, 'commit', '-qm', 'remove')
        with self.assertRaises(ValueError):
            build(self.repo)

    def test_symlink_rejected(self):
        (self.repo / 'START.md').unlink()
        (self.repo / 'START.md').symlink_to('README.md')
        git(self.repo, 'add', 'START.md')
        git(self.repo, 'commit', '-qm', 'replace with link')
        with self.assertRaises(ValueError):
            build(self.repo)

    def test_no_overwrite(self):
        p = self.repo / 'out.zip'
        p.write_bytes(b'original')
        with self.assertRaises(FileExistsError):
            write_new(p, b'new')
        self.assertEqual(p.read_bytes(), b'original')

    def test_invalid_ref(self):
        with self.assertRaises(ValueError):
            build(self.repo, '--help')

    def test_version_format_stable_and_preview_only(self):
        path = self.repo / 'distribution/plugin.json'
        manifest = json.loads(path.read_text())
        for version, expected in [('0.18.0', True), ('0.18.0-preview.12', True),
                                  ('0.18.0-preview.01', False), ('0.18.0-preview.0', False),
                                  ('0.18.0-unknown', False), ('0.18.0-preview.12/extra', False)]:
            with self.subTest(version=version):
                manifest['version'] = version
                path.write_text(json.dumps(manifest))
                git(self.repo, 'add', 'distribution/plugin.json')
                git(self.repo, 'commit', '-qm', 'version fixture')
                if expected:
                    raw, _ = build(self.repo)
                    with zipfile.ZipFile(io.BytesIO(raw)) as z:
                        self.assertEqual(json.loads(z.read('plugin.json'))['version'], version)
                else:
                    with self.assertRaises(ValueError):
                        build(self.repo)

    def test_release_identity_agrees_with_distribution_and_entrypoints(self):
        version = json.loads((ROOT / 'distribution/plugin.json').read_text())['version']
        tag = 'v' + version
        for name in ('START.md', 'README.md', 'OPERATE.md', 'RELEASE.md'):
            self.assertIn(tag, (ROOT / name).read_text(encoding='utf-8').split('\n\n', 1)[0] if name == 'START.md' else (ROOT / name).read_text(encoding='utf-8'))
        # This workflow intentionally publishes only the explicitly named preview.
        import re
        self.assertRegex(version, r"^\d+\.\d+\.0-preview\.[1-9]\d*$")
        branch = 'release/v' + version.replace('.0-preview.', '-preview.')
        for name in ('.github/workflows/tests.yml', '.github/workflows/mcp-tests.yml'):
            self.assertIn(branch, (ROOT / name).read_text(encoding='utf-8'))
        workflow = (ROOT / '.github/workflows/mcp-tests.yml').read_text(encoding='utf-8')
        self.assertIn('tag=' + tag, workflow)
        self.assertIn('refs/heads/' + branch, workflow)

class ReferenceTests(unittest.TestCase):
    def test_relative_markdown_links_resolve_inside_reference_set(self):
        import posixpath
        import re
        from forge_sources import REFERENCES
        missing = []
        for path in REFERENCES:
            if not path.endswith('.md'):
                continue
            doc = (ROOT / path).read_text(encoding='utf-8')
            for link in re.findall(r'\[[^\]]+\]\(([^)]+)\)', doc):
                if '://' in link or link.startswith('#'):
                    continue
                dest = posixpath.normpath(posixpath.join(posixpath.dirname(path),link.split('#')[0]))
                if dest not in REFERENCES:
                    missing.append((path, dest))
        self.assertEqual(missing, [])


class BatchReadTests(unittest.TestCase):
    def test_only_three_git_calls_for_catalog_or_zip(self):
        from unittest.mock import patch
        from forge_catalog import Catalog
        from forge_sources import committed_blob
        import subprocess
        for action in (Catalog, build):
            with self.subTest(action=action), patch('subprocess.run', wraps=subprocess.run) as calls:
                result = action(ROOT, 'HEAD')
                self.assertEqual([c.args[0][3] for c in calls.call_args_list],
                                 ['rev-parse', 'ls-tree', 'cat-file'])
        data, meta = result
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual(z.read(PREFIX + 'references/START.md'),
                             committed_blob(ROOT, meta['source_commit'], 'START.md'))

    def test_batch_protocol_checks_before_use(self):
        from unittest.mock import patch
        from forge_sources import committed_sources
        oid = b'a' * 40
        tree = b'100644 blob ' + oid + b' 2\tfile\0'
        body = oid + b' blob 2\nx\n\n'
        with patch('forge_sources.SOURCE_FILES', ('file',)):
            for broken in (body[:-1], body+b'!', body.replace(b'blob', b'tree'),
                           body.replace(b'x', b'\xff'), body.replace(oid, b'b'*40)):
                with patch('forge_sources.git', side_effect=[tree, broken]), self.assertRaises(ValueError):
                    committed_sources(ROOT, 'HEAD')
            with patch('forge_sources.git', return_value=tree.replace(b' 2', b' 1048577')) as read:
                with self.assertRaises(ValueError):
                    committed_sources(ROOT, 'HEAD')
                self.assertEqual(read.call_count, 1)
            with patch('forge_sources.git', side_effect=[tree, body]):
                self.assertEqual(committed_sources(ROOT, 'HEAD'), {'file': b'x\n'})
