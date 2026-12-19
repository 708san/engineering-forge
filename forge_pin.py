"""Manager-side project pins. Changes select stored assets, never edit host or project files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import zipfile

from forge_catalog import PackageCatalog
from forge_distribution_store import inspect_version, real_directory, codex_toml, launch_config, SERVER
from forge_delivery import PACKAGE, full_commit
from forge_json import bounded_loads, MAX_INPUT
from forge_package_check import read_regular
from forge_release_candidate import encoded


def digest(data):
    return hashlib.sha256(data).hexdigest()


def version(commit, manifest):
    if not isinstance(manifest, str) or not re.fullmatch('[0-9a-f]{64}', manifest):
        raise ValueError('expected trusted manifest digest')
    return {'commit': full_commit(commit), 'manifest_sha256': manifest}


def history(store, project):
    if not isinstance(project, str) or not re.fullmatch('[a-z0-9][a-z0-9_-]{0,63}', project):
        raise ValueError('invalid project key')
    directory = real_directory(store) / ('pin-' + project)
    try:
        real_directory(directory)
    except FileNotFoundError:
        return directory, [], None
    rows, previous = [], None
    for path in sorted(directory.iterdir()):
        if path.name.startswith('.pending-'):
            continue
        number = len(rows) + 1
        if path.name != f'{number:08d}.json':
            raise ValueError('unexpected or missing pin generation')
        raw = read_regular(path, MAX_INPUT)
        row = bounded_loads(raw.decode('utf-8'))
        if not isinstance(row, dict) or not isinstance(row.get('current'),dict):
            raise ValueError('invalid pin')
        current = version(row['current'].get('commit'), row['current'].get('manifest_sha256'))
        action = row.get('action')
        if (action not in (('init',) if not rows else ('update','rollback'))
                or (rows and current['commit'] == rows[-1]['commit'])
                or (action == 'rollback' and (len(rows)<2 or current != rows[-2]))):
            raise ValueError('invalid pin transition')
        body = dict(format=1, project=project, generation=number, current=current,
                    action=action, previous=previous)
        previous = digest(encoded(body))
        if raw != encoded(dict(body, checksum=previous)):
            raise ValueError('pin history mismatch')
        rows.append(current)
    return directory, rows, previous


def inspect(store, selected):
    commit = selected['commit']
    directory, meta = inspect_version(store, commit, selected['manifest_sha256'])
    catalog = PackageCatalog(directory/'assets'/PACKAGE, commit, meta['files'][PACKAGE])
    return {r['path']:r['sha256'] for r in catalog.list(commit)['references']}


def show(store, project, *, checkpoint=None):
    _, rows, _ = history(store, project)
    if not rows:
        raise ValueError('no pin; explicit init required')
    previous = rows[-2] if len(rows) > 1 else None
    if checkpoint is not None:
        # An independently retained snapshot detects a valid but older store.
        # Never take a launch path, authorization or activation state from it.
        raw = read_regular(Path(checkpoint), MAX_INPUT, label='pin checkpoint')
        saved = bounded_loads(raw.decode('utf-8'))
        if (not isinstance(saved, dict) or saved.get('project') != project
                or type(saved.get('generation')) is not int or saved['generation'] != len(rows)
                or saved.get('current') != rows[-1] or 'previous' not in saved
                or saved['previous'] != previous):
            raise ValueError('checkpoint mismatch; check the project and store before continuing')
    inspect(store, rows[-1])
    return dict(project=project, generation=len(rows), current=rows[-1],
                previous=previous, content_check='match',
                pin_changed=False, activated=False, approval_verified=False)


def plan(store, project, action, target=None):
    directory, rows, previous = history(store, project)
    if action == 'rollback':
        if target is not None or len(rows)<2:
            raise ValueError('rollback requires a previous pin and no target override')
        selected = rows[-2]
    elif action in ('init','update'):
        if (action == 'init') == bool(rows) or not target or len(target) != 2:
            raise ValueError('init requires an unpinned project; update requires an existing pin')
        selected = version(*target)
    else:
        raise ValueError('unknown pin operation')
    if rows and rows[-1]['commit'] == selected['commit']:
        raise ValueError('already pinned to this commit')
    after = inspect(store, selected)
    resources = None
    if action == 'update':
        before = inspect(store, rows[-1])
        resources = dict(added=sorted(after.keys()-before.keys()),
                         removed=sorted(before.keys()-after.keys()),
                         changed=sorted(k for k in before.keys() & after.keys()
                                        if before[k]!=after[k]))
    # Rollback verifies the destination even if the current assets have become unreadable.
    entry = dict(format=1, project=project, generation=len(rows)+1, action=action,
                 current=selected, previous=previous)
    proposal = dict(directory=str(directory), entry=entry, resources=resources,
                    from_pin=rows[-1] if rows else None, activated=False,
                    compatibility_verified=False, approval_verified=False, pin_changed=False)
    return dict(proposal, token=digest(encoded(proposal)))


def commit_plan(store, project, action, target, expected):
    proposal = plan(store, project, action, target)
    if proposal['token'] != expected:
        raise ValueError('stale or different plan; review again')
    directory = Path(proposal['directory'])
    directory.mkdir(mode=0o700, exist_ok=True)
    real_directory(directory)
    entry = proposal['entry']
    payload = encoded(dict(entry,checksum=digest(encoded(entry))))
    destination = directory / ('%08d.json' % entry['generation'])
    # A complete file is made visible in one no-replace operation. A concurrent
    # writer of this generation wins or loses; neither can replace a prior pin.
    pending = tempfile.NamedTemporaryFile(dir=directory, prefix='.pending-', delete=False)
    warning = None
    try:
        with pending as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.link(pending.name, destination)
    finally:
        try:
            Path(pending.name).unlink(missing_ok=True)
        except OSError:
            # If link failed, propagate the original error. If it succeeded,
            # a cleanup failure must never report a failed transition.
            warning = 'pin recorded; check pending file: ' + pending.name
    return dict(project=project, generation=entry['generation'], current=entry['current'],
                previous=proposal['from_pin'], pin_changed=True, activated=False,
                cleanup_warning=warning, compatibility_verified=False, approval_verified=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action',required=True)
    for action in ('init','update','rollback','show','config'):
        a = sub.add_parser(action)
        a.add_argument('--store',required=True)
        a.add_argument('--project',required=True)
        if action in ('init','update'):
            a.add_argument('--commit',required=True)
            a.add_argument('--manifest-sha256',required=True)
        if action in ('init','update','rollback'):
            a.add_argument('--expect')
            a.add_argument('--confirm',action='store_true')
        if action in ('show', 'config'):
            a.add_argument('--checkpoint', help='compare against a separately saved pin show JSON')
        if action == 'config':
            a.add_argument('--python',required=True)
            a.add_argument('--format',choices=('codex','json'),default='codex')
    args = p.parse_args()
    try:
        if args.action in ('show','config'):
            result = show(args.store, args.project, checkpoint=args.checkpoint)
            if args.action == 'config':
                current = result['current']
                commit = current['commit']
                config = launch_config(args.store,commit,current['manifest_sha256'],args.python)
                if args.format == 'codex':
                    print(codex_toml(config,commit), end='')
                    return 0
                result = {'mcpServers': {SERVER+'_'+commit:config}}
        else:
            if args.confirm != (args.expect is not None):
                raise ValueError('supply both --confirm and --expect or neither')
            target = None if args.action == 'rollback' else (args.commit,args.manifest_sha256)
            values = (args.store,args.project,args.action,target)
            result = commit_plan(*values,args.expect) if args.confirm else plan(*values)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 0
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
        print('project pin blocked: ' + str(exc),file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
