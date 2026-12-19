"""Fault injection for selected-file recovery and local review evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import forge_workspace as ws
from forge_foundation import fingerprint, observe_local
from forge_target_gate import inspect, sha


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.src = self.base/'source'
        (self.src/'nested').mkdir(parents=True)
        self.files = {'README.md': b'spec', 'nested/a': b'abc', 'nested/b': b'def'}
        for name, data in self.files.items():
            (self.src/name).write_bytes(data)
        self.spec = dict(project='local', entrypoint='README.md', forge_commit=None,
                         parent_sha256=None, context_paths=['README.md'],
                         artifact_paths=['nested/a','nested/b'], next_actions=[], blockers=[])
        self.bundle = self.base/'snapshot.zip'
        self.out = self.base/'restored'

    def capture(self):
        return ws.capture(self.src, self.spec, self.bundle)['bundle_sha256']

    def test_capture_failure_is_retryable(self):
        with patch.object(ws, 'read_bundle', side_effect=OSError('read back failed')):
            with self.assertRaises(OSError):
                self.capture()
        self.assertFalse(self.bundle.exists())
        self.capture()

    def test_changed_source_is_not_a_stable_capture(self):
        real = ws.archive
        def changed(meta, data):
            (self.src/'nested/a').write_bytes(b'new work')
            return real(meta, data)
        with patch.object(ws, 'archive', side_effect=changed):
            with self.assertRaisesRegex(ValueError,'changed'):
                self.capture()
        self.assertFalse(self.bundle.exists())
        self.assertEqual((self.src/'nested/a').read_bytes(), b'new work')

    def test_failed_restore_is_retryable_at_every_file(self):
        digest = self.capture()
        real = Path.open
        for blocked in self.files:
            with self.subTest(file=blocked):
                dest = self.base/('retry-'+Path(blocked).name)
                def fail(p, *args, **kwargs):
                    if p == dest/blocked:
                        raise OSError('simulated write error')
                    return real(p,*args,**kwargs)
                with patch.object(Path,'open',fail), self.assertRaises(OSError):
                    ws.restore(self.bundle,dest,digest)
                self.assertFalse(dest.exists())
                ws.restore(self.bundle,dest,digest)
                self.assertEqual(ws.check(dest,self.bundle,digest)['content_check'],'match')

    def test_restore_failure_preserves_unrelated_outputs(self):
        digest = self.capture()
        real = Path.open
        def fail(p,*args,**kwargs):
            if p == self.out/'nested/b':
                (self.out/'manual').write_bytes(b'keep')
                raise OSError('write error')
            return real(p,*args,**kwargs)
        with patch.object(Path,'open',fail), self.assertRaises(OSError):
            ws.restore(self.bundle,self.out,digest)
        self.assertEqual((self.out/'manual').read_bytes(), b'keep')
        self.assertFalse((self.out/'nested').exists())
        self.assertFalse((self.out/'README.md').exists())

    def test_restore_verification_failure_is_retryable(self):
        digest = self.capture()
        # Exercise a temporary-directory alias, as on macOS (/var and /private/var).
        alias = self.base/"alias"
        alias.symlink_to(self.base, target_is_directory=True)
        self.out = alias/"restored"
        expected = (self.out/'nested/b').resolve()
        real = ws.bounded_read
        injected = []
        def fail(p,limit):
            if Path(p).resolve() == expected:
                injected.append(expected)
                return b'bad'
            return real(p,limit)
        with patch.object(ws,'bounded_read',fail), self.assertRaises(ValueError):
            ws.restore(self.bundle,self.out,digest)
        self.assertEqual(injected, [expected])
        self.assertFalse(self.out.exists())
        ws.restore(self.bundle,self.out,digest)

    def test_existing_destination_untouched(self):
        digest = self.capture()
        with self.assertRaises(FileExistsError):
            self.capture()
        with self.assertRaises(FileExistsError):
            ws.restore(self.bundle,self.src,digest)
        self.assertEqual(ws.check(self.src,self.bundle,digest)['content_check'],'match')

    def observe(self, level, state, mapped):
        quality = dict(format=1,project='local',entrypoint='README.md',inputs=list(self.files),
                       protected={'README.md':sha(b'spec')},
                       checks=[dict(id='other',argv=['python','-c','pass'],timeout_seconds=10)])
        rev = inspect(self.src,quality)['input_revision']
        plan = dict(project='local',requirements=[dict(id='R',expectation='safe',acceptance='check')],
                    needs=[dict(id='N',requirements=['R'],capability='restore',criterion='safe',
                                due='now',level=level)])
        observation = dict(project='local',foundation_revision=rev,responses=[
            dict(id='N',method='restore',basis='test',asset='nested/a',owner='dev',
                 state=state,revision=rev,evidence='report',blocker='')])
        binding = dict(plan_sha256=fingerprint(plan),quality_plan_sha256=fingerprint(quality),
                       mappings=[dict(id='N',assets=['nested/a'],checks=['other'] if mapped else [])])
        return observe_local(plan,observation,fingerprint(plan),self.src,quality,binding,
                             fingerprint(binding),execute=True)

    def test_actual_claim_needs_evidence_even_if_minimum_is_lower(self):
        for level in ('designed','constructed','used'):
            with self.subTest(level=level):
                r=self.observe(level,'enforced',True)
                self.assertIn('enforcement_not_observed_locally:N',r['gaps'])
                self.assertEqual(r['assessment'],'review_required')
        for level in ('designed','constructed'):
            with self.subTest(level=level):
                r=self.observe(level,'used',False)
                self.assertIn('claimed_use_without_local_check:N',r['gaps'])
                self.assertEqual(r['assessment'],'review_required')

    def test_ordinary_higher_claim_with_related_check_can_be_reviewed(self):
        self.assertEqual(self.observe('designed','used',True)['assessment'],'local_review_candidate')
        self.assertEqual(self.observe('designed','constructed',False)['assessment'],'local_review_candidate')

    def test_cleanup_retains_modified_outputs(self):
        digest = self.capture()
        real = Path.open
        def fail(path,*args,**kwargs):
            if path == self.out/'nested/b':
                (self.out/'README.md').write_bytes(b'edited by another owner')
                raise OSError('write error')
            return real(path,*args,**kwargs)
        with patch.object(Path,'open',fail), self.assertRaises(OSError) as error:
            ws.restore(self.bundle,self.out,digest)
        self.assertIn('retained', str(error.exception.__notes__))
        self.assertEqual((self.out/'README.md').read_bytes(), b'edited by another owner')
        self.assertFalse((self.out/'nested').exists())

    def test_one_directory_listing_per_parent_per_observation(self):
        digest = self.capture()
        real = Path.iterdir
        seen = []
        def listing(path):
            seen.append(path)
            return real(path)
        with patch.object(Path, 'iterdir', listing):
            self.assertEqual(ws.check(self.src,self.bundle,digest)['content_check'],'match')
        self.assertEqual(len(seen),2)

    def test_changes_between_observations_are_visible(self):
        digest = self.capture()
        ws.restore(self.bundle,self.out,digest)
        for name in self.files:
            current = self.out/name
            current.write_bytes(b'new')
            self.assertEqual(ws.check(self.out,self.bundle,digest)['content_check'],'review_required')
            current.unlink()
            report=ws.check(self.out,self.bundle,digest)
            self.assertIn('missing',[r['state'] for r in report['files']])
            current.write_bytes(self.files[name])
            self.assertEqual(ws.check(self.out,self.bundle,digest)['content_check'],'match')
