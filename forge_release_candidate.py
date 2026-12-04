"""Build/verify a single-revision delivery candidate; no publication or installation."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import sys
import zipfile

from forge_delivery import prepare, check_directory, full_commit, PACKAGE, DESCRIPTOR
from forge_json import loads
from forge_sources import committed_blob, resolve_commit

ROOT = Path(__file__).resolve().parent
RUNTIME = "engineering-forge-mcp-runtime.zip"
MANIFEST = "RELEASE-CANDIDATE.json"
CHECKSUMS = "SHA256SUMS.txt"
RUNTIME_META = "RUNTIME-SOURCE.json"
INTEGRATED = "engineering-forge-local-plugin.zip"
FILES = (PACKAGE, DESCRIPTOR, RUNTIME, INTEGRATED)
RUNTIME_FILES = ("forge_mcp_package.py", "forge_mcp_http.py", "forge_mcp.py", "forge_catalog.py",
                 "forge_sources.py", "forge_package_check.py", "forge_json.py",
                 "requirements-mcp-runtime.txt")
LIMIT = 16 * 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def bounded_read(path):
    path = Path(path)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("nonregular delivery file")
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("delivery file too large")
    return raw


def runtime_archive(repo, commit):
    entries = {p: committed_blob(repo, commit, p) for p in RUNTIME_FILES}
    entries[RUNTIME_META] = encoded({"source_commit": commit,
                                    "sha256": {p: sha(d) for p, d in entries.items()}})
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for path, data in sorted(entries.items()):
            item = zipfile.ZipInfo(path, (1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, data)
    return out.getvalue()


def runtime_entries(raw, commit):
    if len(raw) > LIMIT:
        raise ValueError("runtime archive too large")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = [i.filename for i in infos]
        if len(names) != len(set(names)) or set(names) != set(RUNTIME_FILES) | {RUNTIME_META}:
            raise ValueError("runtime archive path mismatch")
        if sum(i.file_size for i in infos) > LIMIT:
            raise ValueError("expanded runtime archive too large")
        if any(i.create_system != 3 or not stat.S_ISREG(i.external_attr >> 16)
               or i.flag_bits & 1 for i in infos):
            raise ValueError("nonregular or encrypted runtime entry")
        meta = loads(archive.read(RUNTIME_META).decode("utf-8"))
        entries = {p: archive.read(p) for p in RUNTIME_FILES}
        for data in entries.values():
            data.decode("utf-8")
        if meta != {"source_commit": commit, "sha256": {p: sha(d) for p, d in entries.items()}}:
            raise ValueError("runtime source mismatch")
        return entries


def build_candidate(repo, ref, directory):
    commit = resolve_commit(repo, ref)
    dest = Path(directory)
    prepare(repo, commit, dest)
    runtime = runtime_archive(repo, commit)
    with (dest / RUNTIME).open("xb") as stream:
        stream.write(runtime)
    from forge_plugin import integrated
    local = integrated(dest / PACKAGE, commit, sha(bounded_read(dest / PACKAGE)),
                       runtime=runtime_entries(runtime, commit))
    with (dest / INTEGRATED).open("xb") as stream:
        stream.write(local)
    meta = {"format": 1, "source_repository": "708san/engineering-forge",
            "source_commit": commit, "files": {p: sha(bounded_read(dest / p)) for p in FILES},
            "status": "candidate", "published": False, "approval_verified": False}
    payload = encoded(meta)
    # Write completion marker only after package generation and content verification.
    with (dest / MANIFEST).open("xb") as stream:
        stream.write(payload)
    checksums = {**meta["files"], MANIFEST: sha(payload)}
    with (dest / CHECKSUMS).open("x", encoding="ascii") as stream:
        stream.write("".join(f"{digest}  {p}\n" for p, digest in sorted(checksums.items())))
    check_candidate(dest, commit, sha(payload))
    return {**meta, "manifest_sha256": sha(payload)}


def check_candidate(directory, expected_commit, expected_manifest_sha256):
    commit = full_commit(expected_commit)
    if not isinstance(expected_manifest_sha256, str) or not re.fullmatch("[0-9a-f]{64}", expected_manifest_sha256):
        raise ValueError("trusted manifest digest required")
    dest = Path(directory)
    raw = bounded_read(dest / MANIFEST)
    if sha(raw) != expected_manifest_sha256:
        raise ValueError("candidate manifest digest mismatch")
    meta = loads(raw.decode("utf-8"))
    keys = {"format", "source_repository", "source_commit", "files",
            "status", "published", "approval_verified"}
    if (not isinstance(meta, dict) or set(meta) != keys or type(meta["format"]) is not int
            or meta["format"] != 1 or meta["source_repository"] != "708san/engineering-forge"
            or meta["source_commit"] != commit or meta["status"] != "candidate"
            or meta["published"] is not False or meta["approval_verified"] is not False
            or not isinstance(meta["files"], dict) or set(meta["files"]) != set(FILES)):
        raise ValueError("candidate metadata mismatch")
    for p in FILES:
        if sha(bounded_read(dest / p)) != meta["files"][p]:
            raise ValueError("candidate asset digest mismatch: " + p)
    expected = {**meta["files"], MANIFEST: expected_manifest_sha256}
    if bounded_read(dest / CHECKSUMS) != "".join(
            f"{digest}  {p}\n" for p, digest in sorted(expected.items())).encode("ascii"):
        raise ValueError("checksum list mismatch")
    check_directory(dest, commit, meta["files"][PACKAGE])
    runtime = runtime_entries(bounded_read(dest / RUNTIME), commit)
    from forge_plugin import integrated
    if bounded_read(dest / INTEGRATED) != integrated(dest / PACKAGE, commit, meta["files"][PACKAGE], runtime=runtime):
        raise ValueError("integrated plugin differs from pinned assets")
    return {"source_commit": commit, "content_check": "match",
            "manifest_sha256": expected_manifest_sha256,
            "release_authenticity_verified": False, "installed": False, "published": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    b = sub.add_parser("prepare")
    b.add_argument("--ref", required=True)
    b.add_argument("--output-dir", required=True)
    v = sub.add_parser("verify")
    v.add_argument("directory")
    v.add_argument("--commit", required=True)
    v.add_argument("--manifest-sha256", required=True)
    a = p.parse_args()
    try:
        result = (build_candidate(ROOT, a.ref, a.output_dir) if a.command == "prepare"
                  else check_candidate(a.directory, a.commit, a.manifest_sha256))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
        print("candidate blocked: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
