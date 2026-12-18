"""Shared allowlisted committed source access; never read working-tree project data."""
from pathlib import Path
import re
def git(repo, *args, data=None):
    # Package-only serving must not import Git/project management helpers.
    from forge_integrate import git as run
    return run(repo, *args, data=data)

# Curated public foundation assets only; no project contents, history or local secrets.
REFERENCES = (
    'README.md', 'USAGE.md', 'bootstrap/distribution-contract.md', 'bootstrap/mcp-local.md', 'bootstrap/mcp-http.md', 'bootstrap/delivery-update.md', 'bootstrap/distribution-store.md', 'INDEX.md', 'bootstrap/acquisition.md', 'evaluation/acquisition-observation.md', 'RELEASE.md', 'START.md', 'OPERATE.md', 'bootstrap/feedback.md', 'bootstrap/use-cases.md', 'bootstrap/current.md', 'bootstrap/continuity.md', 'bootstrap/adaptive-operations.md', 'bootstrap/activation.md', 'bootstrap/design-assurance.md', 'bootstrap/project-foundation.md', 'bootstrap/foundation-review.md', 'bootstrap/target-quality.md', 'bootstrap/workspace-snapshot.md', 'bootstrap/context-discovery.md', 'bootstrap/engineering-cycle.md', 'bootstrap/operational-cycle.md', 'requirements.md', 'detail.md',
    'architect-v0.5.md', 'generative-architecture.md', 'evaluation.md',
    'evaluation-v0.5.md', 'bootstrap/contract.md', 'bootstrap/portable-project.md',
    'bootstrap/quickstart.md', 'bootstrap/handoff.md', 'bootstrap/integration.md',
    'bootstrap/change-impact.md', 'bootstrap/distribution.md', 'bootstrap/agent-adapters.md', 'bootstrap/skill-adapters.md', 'bootstrap/progress.md', 'bootstrap/records.md', 'bootstrap/session.md', 'bootstrap/adaptation.md',
    'evaluation/first-use.md', 'evaluation/activation-worked-example.md', 'evaluation/activation-sales-observation.md', 'evaluation/operational-parity.md', 'evaluation/design-effectiveness.md', 'evaluation/foundation-calibration.md', 'evaluation/foundation-design-audit.md', 'evaluation/foundation-design-audit-observation.md', 'evaluation/collaboration-calibration.md', 'evaluation/adaptive-quality-calibration.md', 'evaluation/acceptance-index.md', 'evaluation/upper-acceptance.md', 'evaluation/release-readiness.md', 'evaluation/run-record.md', 'evaluation/comparison-review.md', 'evaluation/calibration-v0.12.md', 'evaluation/rubric.json', 'schemas/blueprint.schema.json', 'schemas/record.schema.json', 'schemas/project.schema.json', 'schemas/example-response-map.schema.json',
    'knowledge/README.md', 'knowledge/lessons.md', 'knowledge/design-reasoning.md', 'knowledge/engineering-practice.md', 'knowledge/engineering-depth.md', 'knowledge/git-strategy.md', 'knowledge/integrated-strategy.md', 'knowledge/collaborative-engineering.md', 'knowledge/decision-to-operation.md', 'knowledge/practical-engineering.md', 'knowledge/release-and-evaluation.md',
    'evaluation/design-worked-example.md', 'evaluation/calibration-allocation-observation.md', 'evaluation/pre-operation-coverage.md', 'evaluation/domain-calibration.md', 'evaluation/operational-readiness.md', 'evaluation/preview12-readiness.md',
    *('.agents/skills/' + name + '/SKILL.md' for name in (
        'architect-project', 'discover-intent', 'research-knowledge', 'design-method',
        'design-organization', 'design-operations', 'review-blueprint', 'adapt-harness')),
)
SOURCE_FILES = ('distribution/plugin.json', 'distribution/SKILL.md', *REFERENCES)
PREFIX = 'skills/engineering-forge/'


def committed_blob(repo, commit, path):
    raw = git(repo, 'ls-tree', '-z', commit, '--', path)
    items = [x for x in raw.split(b'\0') if x]
    if len(items) != 1:
        raise ValueError('required source missing or ambiguous: ' + path)
    meta, name = items[0].split(b'\t', 1)
    mode, kind, oid = meta.decode('ascii').split()
    if name.decode('utf-8') != path or kind != 'blob' or mode != '100644':
        raise ValueError('required source is not a normal committed file: ' + path)
    data = git(repo, 'cat-file', 'blob', oid)
    data.decode('utf-8')  # All selected inputs are text.
    return data


def committed_sources(repo, commit):
    """Read only SOURCE_FILES at one pinned revision, in two Git processes."""
    raw = git(repo, 'ls-tree', '-l', '-z', commit, '--', *SOURCE_FILES)
    entries = {}
    total = 0
    for record in raw.split(b'\0'):
        if not record:
            continue
        meta, name = record.split(b'\t', 1)
        path = name.decode('utf-8')
        mode, kind, oid, length = meta.split()
        if (path not in SOURCE_FILES or path in entries or mode != b'100644'
                or kind != b'blob' or not length.isdigit()
                or not re.fullmatch(b'[0-9a-f]{40}|[0-9a-f]{64}', oid)):
            raise ValueError('invalid committed source: ' + path)
        size = int(length)
        total += size
        if size > 1024 * 1024 or total > 16 * 1024 * 1024:
            raise ValueError('source size limit')
        entries[path] = (oid, size)
    if entries.keys() != set(SOURCE_FILES):
        raise ValueError('required source missing')
    request = b''.join(oid + b'\n' for oid, _ in entries.values())
    data = git(repo, 'cat-file', '--batch', data=request)
    offset = 0
    blobs = {}
    for path, (oid, size) in entries.items():
        header = oid + b' blob ' + str(size).encode('ascii') + b'\n'
        if not data.startswith(header, offset):
            raise ValueError('unexpected source header: ' + path)
        offset += len(header)
        end = offset + size
        if data[end:end+1] != b'\n':
            raise ValueError('invalid source length: ' + path)
        payload = data[offset:end]
        payload.decode('utf-8')
        blobs[path] = payload
        offset = end + 1
    if offset != len(data):
        raise ValueError('unexpected source data')
    return blobs


def resolve_commit(repo, ref):
    if not isinstance(ref, str) or not ref or ref.startswith('-'):
        raise ValueError('invalid source ref')
    commit = git(repo, 'rev-parse', '--verify', '--end-of-options', ref + '^{commit}').decode().strip()
    if not re.fullmatch('[0-9a-f]{40}|[0-9a-f]{64}', commit):
        raise ValueError('invalid resolved commit')
    return commit
