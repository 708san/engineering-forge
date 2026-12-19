"""Build an optional, skill-only portable plugin ZIP from a committed Forge revision."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile

from forge_sources import REFERENCES, SOURCE_FILES, PREFIX, references_for, committed_sources, resolve_commit

ROOT = Path(__file__).resolve().parent

def build(repo, ref='HEAD'):
    repo = Path(repo).resolve()
    commit = resolve_commit(repo, ref)
    blobs = committed_sources(repo, commit)
    manifest = json.loads(blobs['distribution/plugin.json'])
    if (manifest.get('$schema') != 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json'
            or manifest.get('name') != 'engineering-forge'
            or not re.fullmatch(r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-preview\.[1-9][0-9]*)?', manifest.get('version', ''))
            or set(manifest) != {'$schema', 'name', 'version', 'description'}):
        raise ValueError('unexpected skill-only plugin manifest')
    if not blobs['distribution/SKILL.md'].startswith(b'---\nname: engineering-forge\n'):
        raise ValueError('invalid starter skill')
    package = {'plugin.json': blobs['distribution/plugin.json'],
               PREFIX + 'SKILL.md': blobs['distribution/SKILL.md']}
    package.update({PREFIX + 'references/' + p: blobs[p] for p in references_for(commit)})
    provenance = {'source_commit': commit, 'source_repository': '708san/engineering-forge',
                  'sha256': {p: hashlib.sha256(data).hexdigest() for p, data in sorted(package.items())},
                  'runtime_verified': False, 'approval_verified': False}
    package[PREFIX + 'references/SOURCE.json'] = (json.dumps(provenance, sort_keys=True,
        indent=2, ensure_ascii=False) + '\n').encode('utf-8')
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for path, data in sorted(package.items()):
            item = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            z.writestr(item, data)
    return out.getvalue(), provenance


def write_new(path, data):
    with Path(path).open('xb') as f:
        f.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ref', default='HEAD', help='explicit committed foundation revision')
    parser.add_argument('--output', required=True, help='new ZIP path; never overwrite')
    args = parser.parse_args()
    try:
        data, meta = build(ROOT, args.ref)
        write_new(args.output, data)
    except (OSError, ValueError, TypeError, AttributeError) as e:
        print(f'pack blocked: {e}', file=sys.stderr)
        return 1
    print(json.dumps({'source_commit': meta['source_commit'], 'output': args.output,
                      'sha256': hashlib.sha256(data).hexdigest(), 'runtime_verified': False,
                      'installed': False, 'published': False}, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
