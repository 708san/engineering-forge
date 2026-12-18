"""Standalone, optional project-local check runner for trusted, explicitly approved plans.
No Forge, Git, or network dependency. Not a sandbox or an approval authority.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import unicodedata

MAX_PLAN = 128 * 1024
MAX_INPUT = 64 * 1024 * 1024
MAX_TOTAL = 256 * 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def digest_ok(value):
    return isinstance(value,str) and re.fullmatch("[0-9a-f]{64}",value) is not None


def exact(value, fields):
    if not isinstance(value,dict) or set(value)!=set(fields):
        raise ValueError("unexpected or missing fields")


def nonempty(value):
    return isinstance(value,str) and bool(value.strip()) and len(value)<=4096 and "\x00" not in value


def safe_name(name):
    if not nonempty(name) or len(name.encode())>512:
        raise ValueError("invalid input path")
    p=PurePosixPath(name)
    if p.is_absolute() or p.as_posix()!=name or not p.parts or ".." in p.parts:
        raise ValueError("unsafe input path")
    for part in p.parts:
        if (part.casefold()==".git" or part.endswith((" ",".")) or
                any(ord(ch)<32 or ch in '\\:<>"|?*' for ch in part) or
                part.split(".")[0].upper() in {"CON","PRN","AUX","NUL",
                    *(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}):
            raise ValueError("unsafe input component")
    return p.parts


def normalized(s):
    return unicodedata.normalize("NFC",s).casefold()


def regular(path,maximum):
    st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size>maximum:
        raise ValueError("not a bounded regular file: "+str(path))
    with path.open("rb") as f:
        b=f.read(maximum+1)
    if len(b)>maximum:
        raise ValueError("file size limit")
    return b


def parse(raw):
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:
                raise ValueError("duplicate key: "+k)
            d[k]=v
        return d
    def invalid(value):
        raise ValueError("invalid JSON constant: "+value)
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=invalid)


def validate(plan):
    exact(plan,("format","project","entrypoint","inputs","protected","checks"))
    if type(plan["format"]) is not int or plan["format"]!=1 or not nonempty(plan["project"]):
        raise ValueError("invalid plan identity")
    names=plan["inputs"]
    if not isinstance(names,list) or not 1<=len(names)<=500:
        raise ValueError("explicit input list required")
    seen={}
    leaves=set()
    for name in names:
        parts=safe_name(name)
        for i in range(1,len(parts)+1):
            prefix="/".join(parts[:i])
            n=normalized(prefix)
            if n in seen and seen[n]!=prefix:
                raise ValueError("ambiguous path")
            seen[n]=prefix
        n=normalized(name)
        if n in leaves:
            raise ValueError("duplicate input")
        leaves.add(n)
    if any("/".join(k.split("/")[:i]) in leaves for k in leaves for i in range(1,len(k.split("/")))):
        raise ValueError("file/directory collision")
    if plan["entrypoint"] not in names:
        raise ValueError("entrypoint missing from inputs")
    protected=plan["protected"]
    if (not isinstance(protected,dict) or not protected or not set(protected)<=set(names)
            or not all(digest_ok(h) for h in protected.values())):
        raise ValueError("protected baseline must be explicit and included in inputs")
    checks=plan["checks"]
    if not isinstance(checks,list) or not 1<=len(checks)<=40:
        raise ValueError("explicit nonempty check list required")
    ids=set()
    for c in checks:
        fields = ("id", "argv", "timeout_seconds")
        if isinstance(c, dict) and "required_unittest" in c:
            fields += ("required_unittest",)
        exact(c, fields)
        if not nonempty(c["id"]) or c["id"] in ids:
            raise ValueError("duplicate or empty check id")
        ids.add(c["id"])
        a=c["argv"]
        if (not isinstance(a,list) or not 2<=len(a)<=64 or not all(nonempty(s) for s in a)
                or (a[0]!="python" and not Path(a[0]).is_absolute())):
            raise ValueError("explicit Python or absolute executable and arguments required")
        if "required_unittest" in c:
            required = c["required_unittest"]
            if (not isinstance(required, list) or not 1 <= len(required) <= 500
                    or not all(nonempty(s) for s in required) or len(set(required)) != len(required)):
                raise ValueError("provide unique required unittest IDs")
            if a[:4] != ["python", "-m", "unittest", "discover"]:
                raise ValueError("required_unittest needs Python unittest discovery")
            if (len(a) - 4) % 2 or len(set(a[4::2])) != len(a[4::2]):
                raise ValueError("invalid discovery options")
            for flag, value in zip(a[4::2], a[5::2]):
                if flag not in ("-s", "-p", "-t") or value.startswith("-"):
                    raise ValueError("unsupported discovery option")
                if flag != "-p" and value != ".":
                    safe_name(value)
        if type(c["timeout_seconds"]) is not int or not 1<=c["timeout_seconds"]<=300:
            raise ValueError("timeout outside 1..300 seconds")
    return plan


def read_plan(path, expected):
    raw=regular(Path(path),MAX_PLAN)
    if not digest_ok(expected) or sha(raw)!=expected:
        raise ValueError("independently retained plan digest required and must match")
    return validate(parse(raw))


def snapshot(directory,names):
    p=Path(directory)
    if p.is_symlink() or not p.is_dir():
        raise ValueError("real target directory required")
    base=p.resolve(strict=True)
    values={}
    total=0
    for name in names:
        p=base
        for part in safe_name(name):
            matches=[x for x in p.iterdir() if normalized(x.name)==normalized(part)]
            if len(matches)!=1 or matches[0].name!=part or matches[0].is_symlink():
                raise ValueError("missing, linked, or ambiguous input: "+name)
            p=matches[0]
        b=regular(p,MAX_INPUT)
        total+=len(b)
        if total>MAX_TOTAL:
            raise ValueError("total input size limit")
        values[name]=sha(b)
    return values


def observe_unittest(output, arguments):
    """Child process only. Count actual successful outcomes, never parse console text."""
    import unittest

    class Results(unittest.TextTestResult):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.success_ids = []

        def addSuccess(self, test):
            super().addSuccess(test)
            self.success_ids.append(test.id())

    sys.path.insert(0, os.getcwd())
    runner = unittest.TextTestRunner(resultclass=Results)
    program = unittest.main(module=None, argv=["python -m unittest", *arguments],
                            testRunner=runner, exit=False)
    result = program.result
    with open(output, "xb") as stream:
        stream.write(canonical({"ran": result.testsRun, "success": result.success_ids}))
    return 0 if result.wasSuccessful() else 1


def record_unittest(row, report, required):
    # An early successful exit (e.g. during module import) must not pass.
    try:
        data = parse(regular(report, MAX_INPUT))
        exact(data, ("ran", "success"))
        ids = data["success"]
        if (type(data["ran"]) is not int or not isinstance(ids, list)
                or not all(nonempty(s) for s in ids) or data["ran"] < len(ids)):
            raise ValueError("invalid unittest observations")
    except (OSError, ValueError, TypeError, RecursionError):
        row.update(state="fail", unittest_report="unavailable")
        return
    passed = set(ids)
    missing = sorted(set(required) - passed)
    row.update(tests_run=data["ran"], tests_passed=len(ids), required_not_passed=missing)
    if missing or len(ids) != len(passed):
        row["state"] = "fail"
        row["duplicate_success_ids"] = len(ids) != len(passed)


def inspect(directory, plan, *, execute=False):
    validate(plan)
    base=Path(directory).resolve()
    initial=snapshot(directory,plan["inputs"])
    revision=sha(canonical(initial))
    gaps=["protected_changed:"+p for p,h in sorted(plan["protected"].items()) if initial[p]!=h]
    rows=[]
    for check in plan["checks"]:
        row={"id":check["id"],"state":"not_run","revision":revision}
        if execute and not gaps:
            command=list(check["argv"])
            if command[0]=="python":
                command=[sys.executable,"-E","-s","-B",*command[1:]]
            try:
                # Approved local commands can have side effects. No shell or sandbox.
                with tempfile.TemporaryFile() as log, tempfile.TemporaryDirectory() as tmp:
                    if "required_unittest" in check:
                        report = Path(tmp).resolve() / "result.json"
                        child = ("import runpy,sys; "
                                 "observe=runpy.run_path(sys.argv[1])['observe_unittest']; "
                                 "sys.exit(observe(sys.argv[2], sys.argv[3:]))")
                        command = [sys.executable, "-I", "-B", "-c", child,
                                   str(Path(__file__).resolve()), str(report), *check["argv"][3:]]
                    proc=subprocess.run(command,cwd=base,stdin=subprocess.DEVNULL,stdout=log,
                        stderr=subprocess.STDOUT,timeout=check["timeout_seconds"],check=False)
                    size=log.tell()
                    log.seek(0)
                    row.update(state="pass" if proc.returncode==0 else "fail",
                        returncode=proc.returncode,output_bytes=size,
                        output_sha256=hashlib.file_digest(log,"sha256").hexdigest())
                    if "required_unittest" in check:
                        record_unittest(row, report, check["required_unittest"])
            except subprocess.TimeoutExpired:
                row["state"]="timeout"
            except OSError:
                row["state"]="execution_error"
            try:
                after=snapshot(directory,plan["inputs"])
                changed=sorted(p for p in initial if after[p]!=initial[p])
                if changed:
                    gaps.extend("input_changed_during_check:"+p for p in changed)
            except (OSError,ValueError):
                gaps.append("input_unavailable_after_check")
            # Stop subsequent execution on observed input mutation; prior observations
            # are not sufficient for a successful result.
        rows.append(row)
    if execute and not gaps:
        try:
            after=snapshot(directory,plan["inputs"])
            gaps.extend("input_changed_during_check:"+p for p in initial if after[p]!=initial[p])
        except (OSError,ValueError):
            gaps.append("input_unavailable_after_check")
    candidate=execute and not gaps and all(r["state"]=="pass" for r in rows)
    return {"project":plan["project"],"input_revision":revision,"input_hashes":initial,
            "checks":rows,"gaps":sorted(set(gaps)),
            "assessment":"checks_passed" if candidate else "review_required",
            "selected_inputs_only":True,"semantic_review_required":True,
            "authority_verified":False,"independent_review_verified":False,
            "formal_acceptance_verified":False,"enforcement_verified":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory")
    p.add_argument("plan")
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--execute",action="store_true",help="run only separately approved local commands")
    args=p.parse_args()
    try:
        plan=read_plan(args.plan,args.plan_sha256)
        result=inspect(args.directory,plan,execute=args.execute)
        result["plan_sha256"]=args.plan_sha256
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (OSError,ValueError,TypeError,RecursionError) as exc:
        print("target gate blocked: "+str(exc),file=sys.stderr)
        return 1
    return 0 if result["assessment"]=="checks_passed" else 2


if __name__=="__main__":
    sys.exit(main())
