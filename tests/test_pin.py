import concurrent.futures
from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch

import forge_pin as pin
if __package__:
    from . import test_distribution_store as fixtures
else:
    import test_distribution_store as fixtures


class PinTests(unittest.TestCase):
    # Reuse the real two-commit distribution fixture without inheriting its tests.
    setUpClass = classmethod(fixtures.StoreTests.setUpClass.__func__)
    new_store = fixtures.StoreTests.new_store
    add = fixtures.StoreTests.add

    def setUp(self):
        self.store = self.new_store()
        self.a = self.add(self.store, 'a')
        self.b = self.add(self.store, 'b')

    def prepare(self, action, version=None, project='demo'):
        return pin.plan(self.store, project, action, version)

    def apply(self, action, version=None, project='demo'):
        p = self.prepare(action, version, project)
        return pin.commit_plan(self.store, project, action, version, p['token'])

    def test_pinning_preview_update_and_rollback(self):
        initial = self.prepare('init', self.a)
        self.assertFalse(initial['pin_changed'])
        self.assertFalse((self.store/'pin-demo').exists())
        self.apply('init', self.a)
        self.apply('init', self.a, 'other')
        preview = self.prepare('update', self.b)
        self.assertIn('START.md', preview['resources']['changed'])
        self.assertEqual(pin.show(self.store,'demo')['current']['commit'], self.a[0])
        self.apply('update', self.b)
        self.assertEqual(pin.show(self.store,'demo')['current']['commit'], self.b[0])
        self.assertEqual(pin.show(self.store,'other')['current']['commit'], self.a[0])
        self.assertFalse(self.apply('rollback')['activated'])
        self.assertEqual(pin.show(self.store,'demo')['current']['commit'], self.a[0])
        with self.assertRaises(ValueError):
            pin.commit_plan(self.store,'demo','update',self.b,preview['token'])

    def test_no_implicit_repin(self):
        with self.assertRaises(ValueError):
            self.prepare('update', self.a)
        self.apply('init', self.a)
        for action, version in [('rollback',None),('update',self.a),('init',self.b)]:
            with self.subTest(action=action), self.assertRaises(ValueError):
                self.prepare(action, version)
        with self.assertRaises(ValueError):
            self.prepare('update',(self.b[0],self.a[1]))

    def test_failed_publish_leaves_previous_pin_and_allows_retry(self):
        self.apply('init', self.a)
        with patch('forge_pin.os.link',side_effect=OSError('storage error')):
            with self.assertRaises(OSError):
                self.apply('update', self.b)
        self.assertEqual(pin.show(self.store,'demo')['generation'],1)
        self.assertEqual(self.apply('update', self.b)['generation'],2)

    def test_competing_publish_has_one_winner(self):
        self.apply('init', self.a)
        token = self.prepare('update', self.b)['token']
        def attempt(_):
            try:
                pin.commit_plan(self.store, 'demo', 'update', self.b, token)
                return 1
            except (OSError, ValueError):
                return 0
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(attempt,range(2))),1)
        self.assertEqual(pin.show(self.store,'demo')['generation'],2)

    def test_corrupt_new_release_never_activates(self):
        self.apply('init', self.a)
        token = self.prepare('update', self.b)['token']
        (self.store/self.b[0]/'STAGED.json').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            pin.commit_plan(self.store,'demo','update',self.b,token)
        self.assertEqual(pin.show(self.store,'demo')['current']['commit'],self.a[0])

    def test_rollback_can_rescue_a_broken_install(self):
        self.apply('init',self.a)
        self.apply('update',self.b)
        (self.store/self.b[0]/'STAGED.json').unlink()
        with self.assertRaisesRegex(ValueError,"incomplete"):
            pin.show(self.store,'demo')
        self.assertEqual(self.apply('rollback')['current']['commit'],self.a[0])

    def test_tampered_or_foreign_history_is_not_adopted(self):
        self.apply('init',self.a)
        self.apply('update',self.b)
        base = self.store/'pin-demo'
        first = sorted(base.glob('*.json'))[0]
        first.write_text(first.read_text().replace('demo','foreign'))
        with self.assertRaises(ValueError):
            pin.show(self.store,'demo')

    def test_project_key_and_non_directory(self):
        for name in ('..','a/b','', 'Demo', 'a b'):
            with self.assertRaises(ValueError):
                self.prepare('init',self.a,name)
        (self.store/'pin-demo').symlink_to(self.store/self.a[0])
        with self.assertRaises(ValueError):
            self.prepare('init',self.a)

    def test_cleanup_failure_does_not_misreport_result(self):
        self.apply('init', self.a)
        with patch.object(Path, 'unlink', side_effect=OSError('cleanup')):
            with patch('forge_pin.os.link', side_effect=OSError('publish')):
                with self.assertRaisesRegex(OSError, 'publish'):
                    self.apply('update', self.b)
            result = self.apply('update', self.b)
        self.assertTrue(result['pin_changed'])
        self.assertTrue(result['cleanup_warning'])
        self.assertEqual(pin.show(self.store, 'demo')['generation'], 2)

    def test_cli_requires_matching_plan_and_explicit_confirmation(self):
        import subprocess
        cmd = [sys.executable, '-B', str(Path(pin.__file__).with_name('forge.py')),
               'pin', 'init', '--project', 'demo', '--store', str(self.store),
               '--commit', self.a[0], '--manifest-sha256', self.a[1]]
        proposal = json.loads(subprocess.check_output(cmd))
        token = proposal['token']
        for extra in (['--confirm'], ['--expect',token], ['--confirm','--expect','bad']):
            self.assertNotEqual(subprocess.run(cmd+extra, capture_output=True).returncode, 0)
        self.assertFalse((self.store/'pin-demo').exists())
        result = json.loads(subprocess.check_output(cmd+['--confirm','--expect',token]))
        self.assertTrue(result['pin_changed'])
        self.assertFalse(result['activated'])


    def test_checkpoint_rejects_a_lost_tail_before_config(self):
        import subprocess
        self.apply('init', self.a)
        self.apply('update', self.b)
        saved = self.store / 'separate.json'
        saved.write_text(json.dumps(pin.show(self.store, 'demo')))
        cmd = [sys.executable, '-B', str(Path(pin.__file__).with_name('forge.py')),
               'pin', 'config', '--project', 'demo', '--store', str(self.store),
               '--python', sys.executable, '--checkpoint', str(saved)]
        self.assertIn(self.b[0], subprocess.check_output(cmd, text=True))
        (self.store / 'pin-demo' / '00000002.json').unlink()
        # Assets and history still form a valid earlier state.
        self.assertEqual(pin.show(self.store, 'demo')['current']['commit'], self.a[0])
        for fmt in ('codex', 'json'):
            r = subprocess.run(cmd + ['--format', fmt], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertEqual(r.stdout, '')
            self.assertIn('checkpoint mismatch', r.stderr)
        self.assertEqual(json.loads(saved.read_text())['generation'], 2)

    def test_checkpoint_is_bound_to_project_generation_and_assets(self):
        self.apply('init', self.a)
        snapshot = pin.show(self.store, 'demo')
        path = self.store / 'checkpoint.json'
        path.write_text(json.dumps(snapshot))
        self.assertEqual(pin.show(self.store, 'demo', checkpoint=path), snapshot)
        for patch_data in [dict(project='other'), dict(generation=True),
                           dict(generation=1.0), dict(current=dict(snapshot['current'], manifest_sha256='0'*64)),
                           dict(current=dict(snapshot['current'], commit='a'*40))]:
            path.write_text(json.dumps(dict(snapshot, **patch_data)))
            with self.assertRaisesRegex(ValueError, 'checkpoint mismatch'):
                pin.show(self.store, 'demo', checkpoint=path)
        for invalid in ['null', '{}', '[]', '{"project":"one","project":"two"}']:
            path.write_text(invalid)
            with self.assertRaises(ValueError):
                pin.show(self.store, 'demo', checkpoint=path)
        path.write_text(json.dumps(snapshot))
        self.apply('update', self.b)
        self.apply('rollback')
        with self.assertRaisesRegex(ValueError, 'checkpoint mismatch'):
            pin.show(self.store, 'demo', checkpoint=path)


class HistoricalLayoutTests(unittest.TestCase):
    def test_historical_commit_selects_exact_layout(self):
        import tempfile
        import zipfile
        import forge_pack as pack
        from forge_sources import RELEASE_LAYOUTS, references_for, REFERENCES
        from forge_catalog import PackageCatalog
        known = list(RELEASE_LAYOUTS)
        self.assertEqual([len(references_for(k)) for k in known], [72, 80, 80])
        self.assertEqual(references_for('b'*40), REFERENCES)
        blobs = {p: (pack.ROOT/p).read_bytes() for p in pack.SOURCE_FILES}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'package.zip'
            for commit in known:
                with self.subTest(commit=commit), patch('forge_pack.resolve_commit', return_value=commit), \
                        patch('forge_pack.committed_sources', return_value=blobs):
                    raw, _ = pack.build(pack.ROOT)
                    path.write_bytes(raw)
                    cat = PackageCatalog(path,commit,pin.digest(raw))
                    actual = {item['path'] for item in cat.list(commit)['references']}
                    self.assertEqual(actual, set(references_for(commit)))
                    with self.assertRaises(ValueError):
                        PackageCatalog(path,'b'*40,pin.digest(raw))
                    with self.assertRaises(ValueError):
                        PackageCatalog(path,commit,'0'*64)
                    with zipfile.ZipFile(path, 'a') as archive:
                        archive.writestr('extra', b'extra')
                    with self.assertRaisesRegex(ValueError,'package path'):
                        PackageCatalog(path,commit,pin.digest(path.read_bytes()))
                    with zipfile.ZipFile(path) as archive:
                        entries = [(i,archive.read(i)) for i in archive.infolist()[:-2]]
                    with zipfile.ZipFile(path, 'w') as archive:
                        for i,data in entries:
                            archive.writestr(i,data)
                    with self.assertRaisesRegex(ValueError,'package path'):
                        PackageCatalog(path,commit,pin.digest(path.read_bytes()))
