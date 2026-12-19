import copy
import hashlib
import subprocess
import sys
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from forge_session import session
from forge_baseline import fingerprint, tested_snapshot
from forge_validate import load
from forge_integrate import git

ROOT = Path(__file__).resolve().parents[1]


class SessionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        shutil.copytree(ROOT/'fixtures', self.p/'fixtures')
        (self.p/'schemas').mkdir()
        shutil.copyfile(ROOT/'schemas/example-response-map.schema.json',
                        self.p/'schemas/example-response-map.schema.json')
        self.m = self.p/'fixtures/project.json'
        self.path = self.p/'fixtures/records.json'
        self.r = load(self.path)
        self.get('BASE-01')['data']['source_commit'] = 'a' * 40
        self.get('BASE-01')['data']['composition'].extend([
            {'id':'TEST-01','revision':1}, {'id':'ENV-01','revision':1}])

    def get(self, id):
        return next(r for r in self.r if r['id'] == id)

    def save(self, *, update_digest=True):
        if update_digest:
            m = load(self.m)
            records = {(r['id'],r['revision']):r for r in self.r}
            b = records[(m['baseline_ref']['id'],m['baseline_ref']['revision'])]
            b['data']['snapshot_sha256'] = fingerprint(records,b)
        self.path.write_text(json.dumps(self.r, ensure_ascii=False), encoding='utf-8')

    def run_session(self, **kwargs):
        self.save()
        return session(self.p, 'fixtures/project.json', **kwargs)

    def task(self, report, id='TASK-01'):
        return next(t for t in report['tasks'] if t['task']['id'] == id)

    def bind_evidence(self):
        self.save()
        self.get('EVID-01')['data']['tested_snapshot_sha256'] = tested_snapshot(
            load(self.m)['project_id'], self.get('BASE-01'))

    def reported_pass(self):
        self.get('TASK-01')['data']['state'] = 'done'
        self.get('EVID-01')['data'].update(result='pass', validity='current',
                                          artifact_sha256='b' * 64)
        self.bind_evidence()

    def add_task(self, id='TASK-02', dependency=None):
        t = copy.deepcopy(self.get('TASK-01'))
        t['id'] = id
        t['data']['state'] = 'proposed'
        t['relations'] = ([{'kind':'depends_on','target_id':dependency}]
                          if dependency else [])
        self.r.append(t)
        return t

    def test_candidate_and_contract(self):
        report = self.run_session()
        self.assertEqual(report['next_candidates'], ['TASK-01'])
        c = self.task(report)['contract']
        self.assertEqual(c['operations_declared_in_both'], ['write-local'])
        self.assertEqual(c['linked_records'][0]['record']['id'], 'REQ-01')
        self.assertEqual(c['completion_checks'][0]['assessment'], 'review_required')
        self.assertFalse(c['operation_authority_verified'])
        self.assertFalse(report['executed'])

    def test_role_scope_mismatch(self):
        self.get('TASK-01')['data']['allowed_operations'].append('publish')
        r = self.run_session()
        self.assertIn('task_operations_outside_role_declaration', self.task(r)['holds'])
        self.assertEqual(r['next_candidates'], [])

    def test_scope_and_independent_work(self):
        self.get('TASK-01')['data']['state'] = 'blocked'
        self.add_task(dependency='TASK-01')
        self.add_task(id='TASK-03')
        r = self.run_session()
        self.assertEqual(r['next_candidates'], ['TASK-03'])
        self.assertEqual(self.task(r,'TASK-02')['waiting_for'], ['TASK-01'])

    def test_done_without_pass(self):
        self.get('TASK-01')['data']['state'] = 'done'
        self.add_task(dependency='TASK-01')
        self.assertEqual(self.run_session()['review_required'], ['TASK-01','TASK-02'])

    def test_reported_done_not_authentication(self):
        self.reported_pass()
        self.add_task(dependency='TASK-01')
        r = self.run_session()
        self.assertEqual(self.task(r)['assessment'], 'recorded_done')
        self.assertEqual(r['next_candidates'], ['TASK-02'])
        self.assertFalse(r['evidence_authenticity_verified'])

    def test_conflicting_evidence_not_cherry_picked(self):
        self.reported_pass()
        e = copy.deepcopy(self.get('EVID-01'))
        e['id'] = 'EVID-FAIL'
        e['data']['result'] = 'fail'
        self.r.append(e)
        self.assertEqual(self.task(self.run_session())['assessment'], 'review_required')

    def test_all_declared_active_tests_required(self):
        self.reported_pass()
        t = copy.deepcopy(self.get('TEST-01'))
        t['id'] = 'TEST-OTHER'
        self.r.append(t)
        self.assertEqual(self.task(self.run_session())['assessment'], 'review_required')

    def test_no_completion_criteria(self):
        self.get('TASK-01')['data']['acceptance'] = []
        self.assertIn('no_completion_criteria', self.task(self.run_session())['holds'])

    def test_non_task_dependency_review(self):
        self.get('TASK-01')['relations'].append({'kind':'depends_on','target_id':'REQ-01'})
        self.assertIn('nonactive_or_nontask_dependency_requires_review',
                      self.task(self.run_session())['holds'])

    def test_old_task_baseline(self):
        old = self.get('BASE-01')
        new = copy.deepcopy(old)
        old['lifecycle'] = 'superseded'
        new['revision'] = 2
        self.r.append(new)
        m = load(self.m)
        m['baseline_ref']['revision'] = 2
        self.m.write_text(json.dumps(m), encoding='utf-8')
        self.assertIn('task_baseline_differs', self.task(self.run_session())['holds'])

    def test_unconfirmed_source(self):
        self.get('BASE-01')['data']['source_commit'] = None
        r = self.run_session()
        self.assertFalse(r['source_revision_observed'])
        self.assertEqual(r['next_candidates'], ['TASK-01'])

    def test_unknown_extension_local_hold(self):
        m = load(self.m)
        m['extension_registry'] = []
        self.m.write_text(json.dumps(m), encoding='utf-8')
        self.get('TASK-01')['relations'].append({'kind':'supported_by','target_id':'MAP-01'})
        self.add_task()
        r = self.run_session()
        self.assertIn('referenced_extension_unverified', self.task(r)['holds'])
        self.assertEqual(r['next_candidates'], ['TASK-02'])

    def test_observe_git_requires_clean_head(self):
        self.save()
        git(self.p, 'init', '-q')
        git(self.p, 'config', 'user.name', 'Session Test')
        git(self.p, 'config', 'user.email', 'test@example.invalid')
        git(self.p, 'add', '.')
        git(self.p, 'commit', '-qm', 'base')
        r = session(self.p, 'fixtures/project.json', observe_git=True)
        self.assertEqual(r['observed_head'], git(self.p,'rev-parse','HEAD').decode().strip())
        self.assertIn('baseline_source_differs_from_observed_head', r['baseline_issues'])
        (self.p/'untracked').write_text('human edit')
        with self.assertRaises(ValueError):
            session(self.p, 'fixtures/project.json', observe_git=True)

    def test_readonly(self):
        self.save()
        before = self.path.read_bytes()
        session(self.p, 'fixtures/project.json')
        self.assertEqual(before, self.path.read_bytes())

    def test_changed_baseline_composition_held(self):
        self.save()
        self.get('REQ-01')['body'] = 'changed requirement'
        self.save(update_digest=False)
        r = session(self.p, 'fixtures/project.json')
        self.assertFalse(r['baseline_composition_matches'])
        self.assertEqual(r['next_candidates'], [])

    def test_separate_code_target(self):
        code = self.p/'code'
        code.mkdir()
        git(code, 'init', '-q')
        git(code, 'config', 'user.name', 'Test')
        git(code, 'config', 'user.email', 'test@example.invalid')
        git(code, 'commit', '--allow-empty', '-qm', 'code')
        self.get('BASE-01')['data']['source_commit'] = git(code,'rev-parse','HEAD').decode().strip()
        self.save()
        r = session(self.p, 'fixtures/project.json', target=code)
        self.assertEqual(r['next_candidates'], ['TASK-01'])
        self.assertTrue(r['source_revision_observed'])
        self.assertTrue(r['baseline_composition_matches'])
        git(code, 'commit', '--allow-empty', '-qm', 'code changed')
        r = session(self.p, 'fixtures/project.json', target=code)
        self.assertEqual(r['next_candidates'], [])
        self.assertIn('baseline_source_differs_from_observed_head', r['baseline_issues'])

    def test_unpinned_test_not_completion_evidence(self):
        self.reported_pass()
        b = self.get('BASE-01')['data']['composition']
        b[:] = [r for r in b if r['id'] != 'TEST-01']
        r = self.run_session()
        self.assertEqual(self.task(r)['assessment'], 'review_required')

    def test_unpinned_criterion_blocks_work_candidate(self):
        b = self.get('BASE-01')['data']['composition']
        b[:] = [r for r in b if r['id'] != 'AC-01']
        self.assertIn('completion_criterion_not_active_and_pinned',
                      self.task(self.run_session())['holds'])

    def test_unpinned_linked_requirement_blocks_candidate(self):
        b = self.get('BASE-01')['data']['composition']
        b[:] = [r for r in b if r['id'] != 'REQ-01']
        self.assertIn('linked_normative_record_not_active_and_pinned',
                      self.task(self.run_session())['holds'])

    def test_real_local_test_then_new_code_invalidates_recorded_done(self):
        code = self.p/'code'
        code.mkdir()
        for filename in ('order.py','test_order.py'):
            shutil.copyfile(ROOT/'examples/uncertain-order'/filename,code/filename)
        git(code,'init','-q')
        git(code,'config','user.name','Test')
        git(code,'config','user.email','test@example.invalid')
        git(code,'add','.')
        git(code,'commit','-qm','initial interval comparator')
        self.get('BASE-01')['data']['source_commit'] = git(code,'rev-parse','HEAD').decode().strip()
        self.get('INTENT-01').update(title='Preserve uncertain event order',body='Preserve uncertainty in local event records')
        self.get('REQ-01').update(title='Do not invent ordering',body='Only claim strict precedence for disjoint closed intervals')
        self.get('REQ-01')['data']['conditions']='Normalized integer ticks'
        self.get('AC-01')['data'].update(expected='Correct interval relations and invalid input handling',
                                          conditions='Closed integer intervals')
        self.get('ENV-01')['data'].update(purpose='Local unit tests',version=sys.version,
                                           capabilities={'python':'available'},verification='Local test invocation')
        self.get('TEST-01')['data']['procedure']='python -B -m unittest -v test_order'
        self.get('TASK-01').update(title='Implement interval comparator',body='Validate closed interval comparisons')
        self.get('TASK-01')['data']['scope']='Interval comparator'
        next_check=copy.deepcopy(self.get('AC-01'))
        next_check['id']='AC-02'
        next_check['data']['expected']='Partial order preserves definite edges without inventing order'
        self.r.append(next_check)
        self.get('BASE-01')['data']['composition'].append({'id':'AC-02','revision':1})
        next_task=self.add_task(dependency='TASK-01')
        next_task.update(title='Design partial order',body='Next milestone')
        next_task['data']['acceptance']=[{'id':'AC-02','revision':1}]
        self.save()
        r=session(self.p,'fixtures/project.json',target=code)
        self.assertEqual(r['next_candidates'],['TASK-01'])
        run=subprocess.run([sys.executable,'-B','-m','unittest','-v','test_order'],
                           cwd=code,capture_output=True,check=True)
        log=run.stdout+run.stderr
        self.assertIn(b'Ran 5 tests',log)
        (self.p/'observed-test.log').write_bytes(log)
        self.get('EVID-01')['data'].update(result='pass',validity='current',
            artifact_sha256=hashlib.sha256(log).hexdigest(),executor='local integration test')
        self.bind_evidence()
        self.get('TASK-01')['data']['state']='done'
        self.save(update_digest=False)
        r=session(self.p,'fixtures/project.json',target=code)
        self.assertEqual(self.task(r)['assessment'],'recorded_done')
        self.assertEqual(r['next_candidates'],['TASK-02'])
        self.assertFalse(r['evidence_authenticity_verified'])
        (code/'order.py').write_text('def relation(a,b): return "before"\n')
        git(code,'add','order.py')
        git(code,'commit','-qm','introduce regression')
        bad=subprocess.run([sys.executable,'-B','-m','unittest','-v','test_order'],
                           cwd=code,capture_output=True,check=False)
        self.assertNotEqual(bad.returncode,0)
        r=session(self.p,'fixtures/project.json',target=code)
        self.assertEqual(self.task(r)['assessment'],'review_required')
        self.assertEqual(r['next_candidates'],[])

        self.get('BASE-01')['data']['source_commit'] = git(code,'rev-parse','HEAD').decode().strip()
        self.save()
        r = session(self.p, 'fixtures/project.json', target=code)
        self.assertEqual(r['baseline_issues'], [])
        self.assertEqual(self.task(r)['assessment'], 'review_required')
        self.assertEqual(r['next_candidates'], [])

    def test_rejected_task_not_work_candidate(self):
        self.add_task()
        self.get('TASK-01')['authority']='rejected'
        r=self.run_session()
        self.assertIn('task_rejected',self.task(r)['holds'])
        self.assertEqual(r['next_candidates'],['TASK-02'])

    def test_rejected_role_blocks_candidates(self):
        self.get('ROLE-OWNER')['authority']='rejected'
        r=self.run_session()
        self.assertIn('owner_role_rejected',self.task(r)['holds'])
        self.assertFalse(r['next_candidates'])

    def test_rejected_baseline_holds(self):
        self.get('BASE-01')['authority']='rejected'
        r=self.run_session()
        self.assertIn('baseline_rejected',r['baseline_issues'])
        self.assertFalse(r['next_candidates'])

    def test_rejected_criterion_holds(self):
        self.get('AC-01')['authority']='rejected'
        self.assertFalse(self.run_session()['next_candidates'])

    def test_rejected_requirement_holds(self):
        self.get('REQ-01')['authority']='rejected'
        self.assertFalse(self.run_session()['next_candidates'])

    def test_rejected_reported_pass_is_not_completion(self):
        for id in ('TEST-01','ENV-01','EVID-01'):
            with self.subTest(id=id):
                self.reported_pass()
                r=self.get(id)
                original=r['authority']
                r['authority']='rejected'
                self.assertEqual(self.task(self.run_session())['assessment'],'review_required')
                r['authority']=original

    def test_omitted_requirement_check_blocks_only_affected_chain(self):
        self.reported_pass()
        self.add_task(dependency='TASK-01')
        self.add_task(id='TASK-03')
        criterion = copy.deepcopy(self.get('AC-01'))
        criterion.update(id='AC-02', title='Recovery')
        self.r.append(criterion)
        ref = {'id':'AC-02','revision':1}
        self.get('BASE-01')['data']['composition'].append(ref)
        self.get('REQ-01')['data']['acceptance'].append(ref)
        self.bind_evidence()
        r = self.run_session()
        self.assertEqual(self.task(r)['assessment'], 'review_required')
        self.assertEqual(r['next_candidates'], ['TASK-03'])
        self.assertEqual(self.task(r)['missing_acceptance'], [ref])

    def test_source_repoint_does_not_revive_old_evidence(self):
        self.reported_pass()
        self.add_task(dependency='TASK-01')
        self.get('BASE-01')['data']['source_commit'] = 'c'*40
        self.assertEqual(self.task(self.run_session())['assessment'], 'review_required')

    def test_historical_evidence_needs_revision_binding(self):
        self.reported_pass()
        self.get('EVID-01')['data'].pop('tested_snapshot_sha256', None)
        self.assertEqual(self.task(self.run_session())['assessment'], 'review_required')

    def test_split_acceptance_requires_completed_explicit_dependency(self):
        self.reported_pass()
        task = self.get('TASK-01')
        second = copy.deepcopy(self.get('AC-01'))
        second['id'] = 'AC-02'
        self.r.append(second)
        ref = {'id':'AC-02', 'revision':1}
        self.get('REQ-01')['data']['acceptance'].append(ref)
        self.get('BASE-01')['data']['composition'].append(ref)
        self.get('TEST-01')['data']['criteria'].append(ref)
        dep = self.add_task()
        dep['data'].update(state='done', acceptance=[ref])
        self.bind_evidence()
        self.assertEqual(self.task(self.run_session())['missing_acceptance'], [ref])
        task['relations'].append({'kind':'depends_on','target_id':dep['id']})
        self.assertEqual(self.task(self.run_session())['assessment'], 'recorded_done')
        dep['data']['state'] = 'paused'
        self.assertEqual(self.task(self.run_session())['assessment'], 'review_required')

    def test_changed_pinned_test_with_recomputed_baseline_needs_fresh_evidence(self):
        self.reported_pass()
        self.get('TEST-01')['data']['procedure'] = 'changed procedure'
        self.assertEqual(self.task(self.run_session())['assessment'], 'review_required')

    def test_git_free_snapshot_and_project_binding(self):
        base = self.get('BASE-01')['data']
        base.update(source_commit=None, source_sha256='5'*64)
        self.reported_pass()
        self.assertEqual(self.task(self.run_session())['assessment'], 'recorded_done')
        base['source_sha256'] = '6'*64
        self.assertEqual(self.task(self.run_session())['assessment'], 'review_required')
        base['source_sha256'] = '5'*64
        m = load(self.m)
        m['project_id'] = 'PROJECT-NEW'
        self.m.write_text(json.dumps(m), encoding='utf-8')
        self.assertEqual(self.task(self.run_session())['assessment'], 'review_required')

    def test_prior_task_review_holds_only_changed_scope_and_dependents(self):
        task = self.get('TASK-01')
        task.update(authority='human_approved', authority_ref='review-1')
        self.reported_pass()
        self.add_task(dependency='TASK-01')
        self.add_task(id='TASK-03')
        self.save()
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / 'old'
            shutil.copytree(self.p, old)
            m = 'fixtures/project.json'
            self.assertEqual(self.task(session(self.p,m,prior_tasks=(old,m)))['assessment'],
                             'recorded_done')
            task['data']['scope'] = 'unreviewed new scope'
            self.save()
            run = subprocess.run([sys.executable, '-B', str(ROOT/'forge.py'), 'session',
                                  str(self.p), m, '--prior-tasks', str(old), m],
                                 capture_output=True, text=True, timeout=20)
            self.assertEqual(run.returncode, 2, run.stderr)
            r = json.loads(run.stdout)
            self.assertEqual(r['next_candidates'], ['TASK-03'])
            self.assertIn('task_contract_changed', self.task(r)['holds'])
            self.assertFalse(r['authority_verified'])
            with self.assertRaises(ValueError):
                session(self.p, m, prior_tasks=(self.p,m))

    def test_unresolved_requirement_must_survive_handoff(self):
        reason = 'Who confirms a change before it takes effect?'
        self.get('REQ-01')['data']['unresolved_reason'] = reason
        for kind in ('implements', 'satisfies', 'derives_from', 'governed_by'):
            for explicit in (True, False):
                with self.subTest(kind=kind, explicit=explicit):
                    link = {'kind':kind, 'target_id':'REQ-01'}
                    if explicit:
                        link['target_revision'] = 1
                    self.get('TASK-01')['relations'] = [link]
                    report = self.run_session()
                    task = self.task(report)
                    self.assertEqual(report['next_candidates'], [])
                    self.assertEqual(task['assessment'], 'review_required')
                    self.assertIn('linked_requirement_unresolved', task['holds'])
                    self.assertEqual(task['contract']['open_requirements'], [
                        {'record':{'id':'REQ-01', 'revision':1}, 'reason':reason}])

    def test_passing_checks_do_not_answer_a_user_decision(self):
        self.get('REQ-01')['data']['unresolved_reason'] = 'Waiting for the user.'
        self.reported_pass()
        self.add_task(dependency='TASK-01')
        self.add_task(id='TASK-03')
        report = self.run_session()
        self.assertEqual(self.task(report)['assessment'], 'review_required')
        self.assertEqual(self.task(report,'TASK-02')['waiting_for'], ['TASK-01'])
        self.assertEqual(report['next_candidates'], ['TASK-03'])
        self.assertFalse(report['authority_verified'])
        self.get('REQ-01')['data']['unresolved_reason'] = ''
        stale = self.run_session()
        self.assertEqual(self.task(stale)['assessment'], 'review_required')
        self.assertEqual(self.task(stale)['contract']['open_requirements'], [])
        self.reported_pass()
        self.assertEqual(self.task(self.run_session())['assessment'], 'recorded_done')

    def test_repeated_link_has_one_question_and_blank_reason_is_clear(self):
        self.get('REQ-01')['data']['unresolved_reason'] = '  owner pending  '
        self.get('TASK-01')['relations'].append({'kind':'satisfies','target_id':'REQ-01'})
        task = self.task(self.run_session())
        self.assertEqual(task['holds'].count('linked_requirement_unresolved'), 1)
        self.assertEqual(len(task['contract']['open_requirements']), 1)
        self.assertEqual(task['contract']['open_requirements'][0]['reason'], 'owner pending')
        self.get('REQ-01')['data']['unresolved_reason'] = '  '
        self.assertEqual(self.run_session()['next_candidates'], ['TASK-01'])

    def test_protected_requirement_with_no_acceptance_is_not_covered(self):
        # An unrelated passing check cannot stand in for a missing acceptance criterion.
        self.get('REQ-01')['data']['acceptance'] = []
        self.reported_pass()
        task = self.task(self.run_session())
        self.assertEqual(task['assessment'], 'review_required')
        self.assertIn('linked_acceptance_undefined', task['holds'])

    def assign(self, tid='TASK-01', aid='AGENT-01', *, level='context'):
        agent = copy.deepcopy(self.get('ROLE-OWNER'))
        agent.update(id=aid, type='Agent', data={
            'roles': [{'id':'ROLE-OWNER', 'revision':1}],
            'environment': {'id':'ENV-01', 'revision':1},
            'budget':'two runs', 'independence':level, 'stop_conditions':['input changed']})
        self.r.append(agent)
        self.get(tid)['relations'].append({'kind':'assigned_to','target_id':aid})
        pinned = self.get('BASE-01')['data']['composition']
        for k in ('ROLE-OWNER', aid):
            if not any(x['id']==k for x in pinned):
                pinned.append({'id':k,'revision':1})
        return agent

    def test_assignment_contract_is_not_authority(self):
        self.assign()
        r=self.run_session()
        self.assertEqual(r['next_candidates'],['TASK-01'])
        contract=self.task(r)['contract']
        self.assertIn('input changed',contract['stop_conditions'])
        packet=contract['assignments'][0]
        self.assertEqual(packet['agent']['id'],'AGENT-01')
        self.assertEqual(packet['budget'],'two runs')
        self.assertEqual(packet['environment']['id'],'ENV-01')
        self.assertFalse(packet['independence_verified'])
        self.assertFalse(packet['capabilities_verified'])

    def test_assignment_mismatch_cannot_count_as_done(self):
        a=self.assign()
        a['data']['roles']=[]
        self.add_task(dependency='TASK-01')
        self.add_task('TASK-03')
        self.reported_pass()
        r=self.run_session()
        self.assertIn('assigned_role_mismatch',self.task(r)['holds'])
        self.assertEqual(self.task(r)['assessment'],'review_required')
        self.assertEqual(r['next_candidates'],['TASK-03'])

    def test_assigned_actor_and_environment_must_be_current(self):
        self.assign()
        for k in ('AGENT-01','ENV-01','ROLE-OWNER'):
            with self.subTest(id=k):
                self.get(k)['authority']='rejected'
                self.assertFalse(self.run_session()['next_candidates'])
                self.get(k)['authority']='proposed'
                pins=self.get('BASE-01')['data']['composition']
                row=next(x for x in pins if x['id']==k)
                pins.remove(row)
                self.assertFalse(self.run_session()['next_candidates'])
                pins.append(row)

    def test_conflict_is_two_way_but_does_not_stop_unrelated_work(self):
        second=self.add_task()
        second['relations'].append({'kind':'conflicts_with','target_id':'TASK-01'})
        self.add_task('TASK-03')
        r=self.run_session()
        self.assertEqual(r['next_candidates'],['TASK-03'])
        self.assertEqual(self.task(r)['contract']['conflicts'][0]['id'],'TASK-02')
        self.assertIn('unresolved_conflict',self.task(r,'TASK-02')['holds'])

    def test_requirement_conflict_blocks_its_consumer_only(self):
        self.get('REQ-01')['relations'].append({'kind':'conflicts_with','target_id':'AC-01'})
        self.add_task()
        r=self.run_session()
        self.assertEqual(r['next_candidates'],['TASK-02'])
        self.assertIn('unresolved_conflict',self.task(r)['holds'])

    def test_distinct_context_claim_with_same_agent(self):
        self.assign()
        t=self.add_task()
        t['relations']=[{'kind':'assigned_to','target_id':'AGENT-01'},
                        {'kind':'verifies','target_id':'TASK-01'}]
        r=self.run_session()
        self.assertIn('review_actor_overlap',self.task(r,'TASK-02')['holds'])
        self.assertEqual(r['next_candidates'],['TASK-01'])
        self.get('AGENT-01')['data']['independence']='none'
        r=self.run_session()
        self.assertIn('TASK-02',r['next_candidates'])
        self.assertEqual(self.task(r,'TASK-02')['contract']['reviews'][0]['comparison'],'overlap')

    def test_review_distinct_declarations_do_not_prove_independence(self):
        self.assign()
        t=self.add_task()
        t['relations']=[{'kind':'validates','target_id':'TASK-01'}]
        self.assign('TASK-02','AGENT-02')
        report=self.task(self.run_session(),'TASK-02')['contract']['reviews'][0]
        self.assertEqual(report['comparison'],'different_ids')
        self.assertFalse(report['independence_verified'])
        self.get('TASK-01')['relations']=[]
        self.assertIn('review_actor_unknown',self.task(self.run_session(),'TASK-02')['holds'])

    def test_prior_approved_task_detects_unmodified_id_changed_actor_scope(self):
        self.get('TASK-01').update(authority='human_approved',authority_ref='approval')
        self.assign()
        other=copy.deepcopy(self.get('ROLE-OWNER'))
        other['id']='ROLE-OTHER'
        self.r.append(other)
        self.add_task()['owner_role']='ROLE-OTHER'
        self.save()
        with tempfile.TemporaryDirectory() as tmp:
            old=Path(tmp)/'prior'
            shutil.copytree(self.p,old)
            for key,field,value in [('ROLE-OWNER','verification','weaker checks'),
                                    ('AGENT-01','stop_conditions',[]),
                                    ('ENV-01','version','changed')]:
                with self.subTest(key=key):
                    data=self.get(key)['data']
                    prior=data[field]
                    data[field]=value
                    r=self.run_session(prior_tasks=(old,'fixtures/project.json'))
                    self.assertEqual(r['next_candidates'],['TASK-02'])
                    self.assertIn('task_contract_changed',self.task(r)['holds'])
                    data[field]=prior

    def test_role_only_assignment_and_unrelated_link(self):
        task=self.get('TASK-01')
        task['relations'].append({'kind':'assigned_to','target_id':'ROLE-OWNER'})
        self.assertEqual(self.run_session()['next_candidates'],['TASK-01'])
        task['relations'][-1]['target_id']='REQ-01'
        self.assertIn('assignment_target_mismatch',self.task(self.run_session())['holds'])

    def test_reviewer_cannot_rely_on_a_partially_rejected_author_list(self):
        self.assign()
        self.assign(aid='AGENT-03')['authority']='rejected'
        self.add_task()['relations'].append({'kind':'verifies','target_id':'TASK-01'})
        self.assign('TASK-02','AGENT-02')
        self.assertIn('review_actor_unknown',self.task(self.run_session(),'TASK-02')['holds'])

    def test_contradictory_assignment_after_pass_requires_review(self):
        self.assign()
        self.reported_pass()
        self.assertEqual(self.task(self.run_session())['assessment'],'recorded_done')
        self.get('AGENT-01')['authority']='rejected'
        self.assertEqual(self.task(self.run_session())['assessment'],'review_required')

    def test_direct_self_verification_is_not_separate_review(self):
        self.assign()
        self.get('TASK-01')['relations'].append({'kind':'verifies','target_id':'TASK-01'})
        self.assertIn('review_actor_overlap',self.task(self.run_session())['holds'])

    def test_partial_invalid_author_is_not_a_separate_actor(self):
        self.assign()
        self.get('TASK-01')['relations'].append({'kind':'assigned_to','target_id':'REQ-01'})
        self.add_task()['relations'].append({'kind':'verifies','target_id':'TASK-01'})
        self.assign('TASK-02','AGENT-02')
        task=self.task(self.run_session(),'TASK-02')
        self.assertIn('review_actor_unknown',task['holds'])
        self.assertEqual(task['contract']['reviews'][0]['comparison'],'unknown')

    def test_role_separation_claim_requires_distinct_role(self):
        self.assign(level='role')
        self.add_task()['relations']=[{'kind':'assigned_to','target_id':'AGENT-01'},
                                     {'kind':'validates','target_id':'TASK-01'}]
        self.assertIn('review_role_overlap',self.task(self.run_session(),'TASK-02')['holds'])

    def test_internal_conflicts_block_an_otherwise_passing_contract(self):
        self.assign()
        self.assign(aid='AGENT-02')
        self.add_task(dependency='TASK-01')
        for a,b in [('AGENT-01','AGENT-02'),('AGENT-01','ENV-01'),
                    ('AC-01','TEST-01'),('TEST-01','EVID-01')]:
            with self.subTest(a=a,b=b):
                links=self.get(a)['relations']
                links.append({'kind':'conflicts_with','target_id':b})
                self.reported_pass()
                r=self.run_session()
                self.assertIn('unresolved_conflict',self.task(r)['holds'])
                self.assertIn('TASK-01',self.task(r,'TASK-02')['waiting_for'])
                links.pop()

    def test_conflicting_actors_do_not_block_solo_or_unrelated_work(self):
        a=self.assign()
        self.add_task()
        b=self.assign('TASK-02',aid='AGENT-02')
        a['relations'].append({'kind':'conflicts_with','target_id':b['id']})
        self.assertEqual(self.run_session()['next_candidates'],['TASK-01','TASK-02'])

    def test_reassigning_review_target_cannot_reuse_prior_review(self):
        self.assign()
        review=self.add_task()
        self.assign('TASK-02','AGENT-02')
        review['relations'].append({'kind':'verifies','target_id':'TASK-01'})
        review.update(authority='delegated',authority_ref='review')
        self.get('TASK-01')['relations'][-1]['target_id']='AGENT-02'
        self.reported_pass()
        review['data']['state']='done'
        self.add_task('TASK-03',dependency='TASK-02')
        self.save()
        with tempfile.TemporaryDirectory() as d:
            old=Path(d)/'old'
            shutil.copytree(self.p,old)
            self.get('TASK-01')['relations'][-1]['target_id']='AGENT-01'
            m='fixtures/project.json'
            r=self.run_session(prior_tasks=(old,m))
            self.assertIn('task_contract_changed',self.task(r,'TASK-02')['holds'])
            self.assertFalse(r['next_candidates'])
            from forge_guard import compare
            self.assertTrue(compare(old,m,self.p,m)['review_required'])

    def test_obligation_cannot_disappear_from_unapproved_task(self):
        self.assign()
        t=self.add_task()
        t['relations']=[{'kind':'assigned_to','target_id':'AGENT-01'},
                        {'kind':'validates','target_id':'TASK-01'}]
        self.save()
        with tempfile.TemporaryDirectory() as d:
            old=Path(d)/'old'
            shutil.copytree(self.p,old)
            for index in (0,1):
                link=t['relations'].pop(index)
                r=self.run_session(prior_tasks=(old,'fixtures/project.json'))
                self.assertIn('task_contract_changed',self.task(r,'TASK-02')['holds'])
                t['relations'].insert(index,link)

    def test_actor_conflict_across_review_edge(self):
        author=self.assign()
        self.add_task()['relations'].append({'kind':'verifies','target_id':'TASK-01'})
        reviewer=self.assign('TASK-02','AGENT-02')
        for target_id in (author['id'],'TASK-01'):
            reviewer['relations']=[{'kind':'conflicts_with','target_id':target_id}]
            self.assertIn('unresolved_conflict',self.task(self.run_session(),'TASK-02')['holds'])
