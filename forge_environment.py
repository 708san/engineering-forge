"""Observe capabilities in an explicitly permitted scratch directory, never a target.
Does not infer host persistence, access authority, or production readiness.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from forge_preview import root


def probe(directory):
    base=root(directory)
    # The caller authorizes scratch file creation and deletion, not target writes.
    report={"scope":"caller_selected_scratch_only","python":sys.version.split()[0],
            "git_executable_present":shutil.which("git") is not None,
            "observations":{},"host_persistence_verified":False,
            "cross_session_verified":False,"operation_authority_verified":False,
            "remote_write_verified":False,"native_loading_verified":False,
            "independent_review_verified":False,"enforcement_verified":False,
            "readiness_verified":False}
    obs=report["observations"]
    for name in ("create","read_back","replace","restore","subprocess","cleanup"):
        obs[name]="not_run"
    first=b"forge scratch original\n"
    second=b"forge scratch changed\n"
    scratch=None
    try:
        scratch=Path(tempfile.mkdtemp(prefix="forge-probe-",dir=base))
        p=scratch/"probe.txt"
        with p.open("xb") as f:
            f.write(first)
        obs["create"]="observed"
        if p.read_bytes()!=first:
            raise ValueError("read-back mismatch")
        obs["read_back"]="observed"
        q=scratch/"replacement.txt"
        with q.open("xb") as f:
            f.write(second)
        q.replace(p)
        if p.read_bytes()!=second:
            raise ValueError("replacement mismatch")
        obs["replace"]="observed"
        p.write_bytes(first)
        if p.read_bytes()!=first:
            raise ValueError("restoration mismatch")
        obs["restore"]="observed"
        # New process reads a fixed synthetic file. No user code, Git or network.
        try:
            proc=subprocess.run([sys.executable,"-I","-B","-c",
                "import hashlib; from pathlib import Path; print(hashlib.sha256(Path('probe.txt').read_bytes()).hexdigest())"],
                cwd=scratch,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=10)
            obs["subprocess"]="observed" if proc.returncode==0 and proc.stdout.strip()==hashlib.sha256(first).hexdigest() else "failed"
        except (OSError,subprocess.TimeoutExpired):
            obs["subprocess"]="failed"
    except (OSError,ValueError) as exc:
        report["failure_type"]=type(exc).__name__
        # No absolute paths or arbitrary system error text in portable output.
        for name in ("create","read_back","replace","restore"):
            if obs[name]=="not_run":
                obs[name]="failed"
                break
    finally:
        if scratch is not None:
            try:
                shutil.rmtree(scratch)
                obs["cleanup"]="observed" if not scratch.exists() else "failed"
            except OSError:
                obs["cleanup"]="failed"
    report["local_roundtrip_observed"]=all(v=="observed" for v in obs.values())
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scratch",required=True,help="existing disposable directory explicitly authorized for probes")
    p.add_argument("--confirm",action="store_true",help="permit temporary synthetic file writes and cleanup")
    a=p.parse_args()
    if not a.confirm:
        p.error("explicit scratch write permission required")
    try:
        report=probe(a.scratch)
        print(json.dumps(report,ensure_ascii=False,indent=2))
    except (OSError,ValueError) as exc:
        print("environment probe blocked: "+str(exc),file=sys.stderr)
        return 1
    return 0 if report["local_roundtrip_observed"] else 2


if __name__=="__main__":
    sys.exit(main())
