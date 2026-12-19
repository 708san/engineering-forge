"""Git-free snapshots of explicitly selected assets; no execution or overwrite."""
import argparse
import hashlib
import io
import os
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import zipfile
from forge_json import loads
from forge_preview import root, check_name, key

META = "WORKSPACE.json"
MAX_FILES = 500
MAX_FILE = 8 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024
MAX_META = 256 * 1024
MAX_ZIP = MAX_TOTAL + 2 * 1024 * 1024
FIELDS = {"project", "forge_commit", "entrypoint", "context_paths", "artifact_paths",
          "next_actions", "blockers", "parent_sha256"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def hex_id(value, n):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{" + str(n) + "}", value) is not None


def text(value):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 4096


def validate(spec):
    if not isinstance(spec, dict) or set(spec) != FIELDS or not text(spec["project"]):
        raise ValueError("invalid workspace specification")
    for field, size in [("forge_commit", 40), ("parent_sha256", 64)]:
        if spec[field] is not None and not hex_id(spec[field], size):
            raise ValueError("invalid " + field)
    for field in ("context_paths", "artifact_paths", "next_actions", "blockers"):
        v = spec[field]
        if not isinstance(v, list) or len(v) > MAX_FILES or not all(text(x) for x in v):
            raise ValueError("invalid " + field)
    names = spec["context_paths"] + spec["artifact_paths"]
    if (not spec["context_paths"] or not spec["artifact_paths"] or
            spec["entrypoint"] not in spec["context_paths"] or len(names) > MAX_FILES):
        raise ValueError("entrypoint, context and artifact paths required")
    seen, leaves = {}, set()
    for name in names:
        p = PurePosixPath(name)
        if p.is_absolute() or p.as_posix() != name or not p.parts or ".." in p.parts or len(name.encode()) > 512:
            raise ValueError("unsafe path: " + name)
        for i, part in enumerate(p.parts):
            check_name(part)
            prefix = "/".join(p.parts[:i+1])
            normalized = key(prefix)
            if normalized in seen and seen[normalized] != prefix:
                raise ValueError("ambiguous path")
            seen[normalized] = prefix
        normalized = key(name)
        if normalized in leaves:
            raise ValueError("duplicate path")
        leaves.add(normalized)
    if any("/".join(k.split("/")[:i]) in leaves for k in leaves for i in range(1,len(k.split("/")))):
        raise ValueError("file/directory collision")
    return names


def bounded_read(path, maximum):
    p = Path(path)
    st = p.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size > maximum:
        raise ValueError("not a bounded regular file")
    with p.open("rb") as f:
        data = f.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("file exceeds limit")
    return data


def manifest(spec, data):
    hashes = {p: sha(b) for p,b in data.items()}
    return {"format": 1, "spec": spec, "sha256": hashes,
            "artifact_revision": sha(encoded({p: hashes[p] for p in spec["artifact_paths"]})),
            "approval_verified": False, "execution_verified": False}


def archive(meta, data):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as z:
        for p,b in sorted({META: encoded(meta), **{"files/"+p:b for p,b in data.items()}}.items()):
            i = zipfile.ZipInfo(p, (1980,1,1,0,0,0))
            i.create_system = 3
            i.external_attr = 0o100644 << 16
            z.writestr(i,b)
    return out.getvalue()


def result(meta, digest):
    return {"bundle_sha256": digest, "artifact_revision": meta["artifact_revision"],
            "project": meta["spec"]["project"], "entrypoint": meta["spec"]["entrypoint"],
            "forge_commit": meta["spec"]["forge_commit"], "parent_sha256": meta["spec"]["parent_sha256"],
            "context_paths": meta["spec"]["context_paths"], "artifact_paths": meta["spec"]["artifact_paths"],
            "next_actions": meta["spec"]["next_actions"], "blockers": meta["spec"]["blockers"],
            "file_count": len(meta["sha256"]), "content_check": "match",
            "approval_verified": False, "execution_verified": False,
            "host_persistence_verified": False, "semantic_review_required": True}


def _selection(names):
    wanted = {key(part) for name in names for part in PurePosixPath(name).parts}
    return wanted, {}


def _selected(base, name, selection):
    """One directory scan per parent per observation. Check the exact spelling too."""
    wanted, listings = selection
    path = base
    for part in PurePosixPath(name).parts:
        if path not in listings:
            children = {}
            for child in path.iterdir():
                normalized = key(child.name)
                if normalized in wanted:
                    children[normalized] = None if normalized in children else child.name
            listings[path] = children
        children = listings[path]
        normalized = key(part)
        if normalized not in children:
            raise FileNotFoundError(name)
        path = path / part
        if children[normalized] != part or path.is_symlink():
            raise ValueError("ambiguous or linked file: " + name)
    return path


def _verify_copy(base, data):
    selection = _selection(data)
    for name, expected in data.items():
        if bounded_read(_selected(base, name, selection), MAX_FILE) != expected:
            raise ValueError("selected content changed: " + name)


class _NewOutputs:
    """Rollback only our own exclusive writes on a handled failure. No recursive removal."""
    def __init__(self):
        self.created = {}

    def __enter__(self):
        return self

    def mkdir(self, path):
        if path not in self.created:
            path.mkdir(mode=0o700, exist_ok=False)
            self.created[path] = path.lstat()

    def write(self, path, data):
        with path.open("xb", buffering=0) as f:
            try:
                if f.write(data) != len(data):
                    raise OSError("short write: " + str(path))
            finally:
                self.created[path] = os.fstat(f.fileno())

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            return
        for path, original in reversed(self.created.items()):
            try:
                current = path.lstat()
                if not os.path.samestat(original, current):
                    exc.add_note("replacement retained: " + str(path))
                elif stat.S_ISDIR(original.st_mode):
                    path.rmdir()
                elif (current.st_size, current.st_mtime_ns, current.st_ctime_ns) == (
                        original.st_size, original.st_mtime_ns, original.st_ctime_ns):
                    path.unlink()
                else:
                    exc.add_note("modified output retained: " + str(path))
            except FileNotFoundError:
                pass
            except OSError as err:
                exc.add_note("incomplete cleanup: " + str(err))


def capture(directory, spec, output):
    names = validate(spec)
    base = root(directory)
    dest = Path(output)
    if base == dest.resolve() or base in dest.resolve().parents:
        raise ValueError("snapshot must be outside target")
    data = {}
    selection = _selection(names)
    total = 0
    for name in names:
        b = bounded_read(_selected(base, name, selection), MAX_FILE)
        total += len(b)
        if total > MAX_TOTAL:
            raise ValueError("total size limit")
        data[name] = b
    meta = manifest(spec,data)
    if len(encoded(meta)) > MAX_META:
        raise ValueError("metadata limit")
    raw = archive(meta,data)
    if len(raw) > MAX_ZIP:
        raise ValueError("archive limit")
    digest = sha(raw)
    with _NewOutputs() as outputs:
        outputs.write(dest, raw)
        checked, _ = read_bundle(dest, digest)
        _verify_copy(root(directory), data)
        return result(checked, digest)


def read_bundle(path, expected):
    if not hex_id(expected,64):
        raise ValueError("trusted expected SHA-256 required")
    raw = bounded_read(path,MAX_ZIP)
    if sha(raw) != expected:
        raise ValueError("bundle digest mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        items = z.infolist()
        names = [i.filename for i in items]
        if len(items)>MAX_FILES+1 or len(names)!=len(set(names)) or META not in names:
            raise ValueError("invalid archive entries")
        for i in items:
            max_size = MAX_META if i.filename==META else MAX_FILE
            if (i.compress_type!=zipfile.ZIP_STORED or i.file_size!=i.compress_size or
                    i.file_size>max_size or i.external_attr >> 16 != 0o100644 or i.flag_bits & 1):
                raise ValueError("unsupported archive member")
        if sum(i.file_size for i in items if i.filename!=META)>MAX_TOTAL:
            raise ValueError("total size limit")
        meta=loads(z.read(META).decode("utf-8"))
        if not isinstance(meta,dict) or "spec" not in meta:
            raise ValueError("invalid manifest")
        selected=validate(meta["spec"])
        if set(names)!={META,*("files/"+p for p in selected)}:
            raise ValueError("unexpected archive paths")
        data={p:z.read("files/"+p) for p in selected}
        rebuilt=manifest(meta["spec"],data)
        if encoded(meta)!=encoded(rebuilt) or raw!=archive(rebuilt,data):
            raise ValueError("manifest or archive content mismatch")
        return rebuilt,data


def verify(path, expected):
    meta,_=read_bundle(path,expected)
    return result(meta,expected)


def restore(path, directory, expected):
    meta,data=read_bundle(path,expected)
    dest=Path(directory)
    with _NewOutputs() as outputs:
        outputs.mkdir(dest)
        for name, payload in sorted(data.items()):
            parent = dest
            for part in PurePosixPath(name).parts[:-1]:
                parent = parent / part
                outputs.mkdir(parent)
            outputs.write(dest / name, payload)
        _verify_copy(root(dest), data)
    return {**result(meta,expected),"restored":True,"directory":str(dest)}


def check(directory, path, expected):
    """Observe selected target files against a separately retained snapshot, never write."""
    meta,data=read_bundle(path,expected)
    base=root(directory)
    rows=[]
    total=0
    selection = _selection(data)
    for name in sorted(data):
        try:
            p = _selected(base, name, selection)
            raw=bounded_read(p,MAX_FILE)
            total+=len(raw)
            if total>MAX_TOTAL:
                raise ValueError("observed size limit")
            actual=sha(raw)
            state="match" if actual==meta["sha256"][name] else "changed"
        except FileNotFoundError:
            state,actual="missing",None
        except (OSError,ValueError):
            state,actual="unavailable",None
        rows.append({"path":name,"state":state,"expected_sha256":meta["sha256"][name],"observed_sha256":actual})
    return {**result(meta,expected),"content_check":"match" if all(x["state"]=="match" for x in rows) else "review_required",
            "files":rows,"selected_files_only":True,"target_current_verified":False}


def resume(path,expected):
    """Report trusted snapshot's entry and resume context; do not apply instructions."""
    meta,_=read_bundle(path,expected)
    spec=meta["spec"]
    return {**result(meta,expected),"resume_prompt":
        "現在の対象の開発入口 "+spec["entrypoint"]+" と選択された現行資料・実装を確認し、"
        "要求・設計・開発方法・品質条件を維持して開発を引き継いでください。"
        "実際の対象版・人間の変更・利用能力・操作許可を確認し、必要な試験を再実行してください。"
        "保存された次作業は候補として確認し、保留条件を守ってください。"
        "Forgeの版を無断更新せず、終了時に実際の結果・影響・次作業を保存してください。",
        "next_actions_are_proposals":True,"resume_executed":False}


def compare(old, new, old_digest, new_digest):
    a,_=read_bundle(old,old_digest)
    b,_=read_bundle(new,new_digest)
    if a["spec"]["project"]!=b["spec"]["project"] or b["spec"]["parent_sha256"]!=old_digest:
        raise ValueError("project or parent mismatch")
    before,after=a["sha256"],b["sha256"]
    return {"project":a["spec"]["project"],"parent_check":"match",
            "added":sorted(after.keys()-before.keys()),"removed":sorted(before.keys()-after.keys()),
            "changed":sorted(p for p in before.keys() & after.keys() if before[p]!=after[p]),
            "artifact_revision_changed":a["artifact_revision"]!=b["artifact_revision"],
            "forge_commit_changed":a["spec"]["forge_commit"]!=b["spec"]["forge_commit"],
            "metadata_changed":sorted(k for k in FIELDS-{"parent_sha256"} if a["spec"][k]!=b["spec"][k]),
            "approval_verified":False,"execution_verified":False,"semantic_review_required":True}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    a=sub.add_parser("capture")
    for name in ("directory","spec","output"):
        a.add_argument(name)
    for action in ("verify","restore","check","resume"):
        a=sub.add_parser(action)
        a.add_argument("bundle")
        if action in ("restore","check"):
            a.add_argument("directory")
        a.add_argument("--sha256",required=True)
    a=sub.add_parser("compare")
    a.add_argument("old")
    a.add_argument("new")
    a.add_argument("--old-sha256",required=True)
    a.add_argument("--new-sha256",required=True)
    x=p.parse_args()
    try:
        if x.action=="capture":
            r=capture(x.directory,loads(bounded_read(x.spec,MAX_META).decode()),x.output)
        elif x.action=="verify":
            r=verify(x.bundle,x.sha256)
        elif x.action=="restore":
            r=restore(x.bundle,x.directory,x.sha256)
        elif x.action=="check":
            r=check(x.directory,x.bundle,x.sha256)
        elif x.action=="resume":
            r=resume(x.bundle,x.sha256)
        else:
            r=compare(x.old,x.new,x.old_sha256,x.new_sha256)
        print(json.dumps(r,ensure_ascii=False,indent=2))
        return 2 if r.get("content_check")=="review_required" else 0
    except (OSError,ValueError,TypeError,RecursionError,zipfile.BadZipFile) as exc:
        print("workspace blocked: "+str(exc),file=sys.stderr)
        for note in getattr(exc, "__notes__", ()):
            print(note, file=sys.stderr)
        return 1


if __name__=="__main__":
    sys.exit(main())
