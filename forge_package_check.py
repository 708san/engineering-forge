"""Read-only check of a Forge skill ZIP against a separately retained release digest."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import zipfile

from forge_json import loads
from forge_sources import PREFIX, REFERENCES, references_for

MANIFEST = PREFIX + 'references/SOURCE.json'
EXPECTED = {'plugin.json', PREFIX + 'SKILL.md',
            *(PREFIX + 'references/' + p for p in REFERENCES)}
MAX_TOTAL = 16 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(path, maximum, *, label='file'):
    """Bounded read at a shared delivery trust boundary; not an OS sandbox."""
    # Reject special files before reading; nonblocking open prevents a FIFO
    # substitution from hanging on platforms that support it. This is not
    # a sandbox or a guarantee against hostile concurrent directory edits.
    path = Path(path)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(label + ' must be a regular file')
    flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, 'rb') as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(label + ' must be a regular file')
        if info.st_size > maximum:
            raise ValueError(label + ' exceeds size limit')
        raw = f.read(maximum + 1)
    if len(raw) > maximum:
        raise ValueError(label + ' exceeds size limit')
    return raw


def verified_entries(path, expected_commit, expected_sha256):
    if not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', expected_commit):
        raise ValueError('expected full commit ID required')
    if not re.fullmatch(r'[0-9a-f]{64}', expected_sha256):
        raise ValueError('expected SHA-256 required')
    expected = {'plugin.json', PREFIX + 'SKILL.md',
                *(PREFIX + 'references/' + p for p in references_for(expected_commit))}
    raw = read_regular(path, MAX_TOTAL, label='package')
    if digest(raw) != expected_sha256:
        raise ValueError('package SHA-256 mismatch')
    import io
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        items = z.infolist()
        names = [i.filename for i in items]
        if len(names) != len(set(names)) or set(names) != expected | {MANIFEST}:
            raise ValueError('unexpected, duplicate or missing package path')
        if sum(i.file_size for i in items) > MAX_TOTAL:
            raise ValueError('expanded package exceeds size limit')
        for i in items:
            if (i.is_dir() or i.create_system != 3 or
                    not stat.S_ISREG(i.external_attr >> 16) or i.flag_bits & 1):
                raise ValueError('nonregular or encrypted package entry')
        m = loads(z.read(MANIFEST).decode('utf-8'))
        if (not isinstance(m, dict) or set(m) != {'source_commit', 'source_repository',
                'sha256', 'runtime_verified', 'approval_verified'}
                or m['source_commit'] != expected_commit
                or m['source_repository'] != '708san/engineering-forge'
                or m['runtime_verified'] is not False or m['approval_verified'] is not False
                or not isinstance(m['sha256'], dict) or set(m['sha256']) != expected):
            raise ValueError('provenance mismatch')
        entries = {}
        for name in sorted(expected):
            contents = z.read(name)
            contents.decode('utf-8')
            if digest(contents) != m['sha256'][name]:
                raise ValueError('entry digest mismatch: ' + name)
            entries[name] = contents
    return entries, {'source_commit': expected_commit, 'package_sha256': expected_sha256,
            'entry_count': len(expected), 'content_check': 'match',
            'release_authenticity_verified': False, 'runtime_verified': False,
            'installed': False, 'files_extracted': False}


def verify(path, expected_commit, expected_sha256):
    return verified_entries(path, expected_commit, expected_sha256)[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('package')
    p.add_argument('--commit', required=True)
    p.add_argument('--sha256', required=True)
    a = p.parse_args()
    try:
        print(json.dumps(verify(a.package, a.commit, a.sha256), indent=2))
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as e:
        print(f'package check blocked: {e}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
