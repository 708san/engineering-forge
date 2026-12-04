"""Prepare a standalone target check kit in a NEW directory, never apply it."""
import argparse
import json
from pathlib import Path
import sys
from forge_target_gate import MAX_PLAN, canonical, parse, regular, sha, validate, snapshot

RUNNER=Path(__file__).resolve().with_name("forge_target_gate.py")


def prepare(target, plan_path, output):
    plan=validate(parse(regular(Path(plan_path),MAX_PLAN)))
    hashes=snapshot(target,plan["inputs"])
    if any(hashes[p]!=h for p,h in plan["protected"].items()):
        raise ValueError("protected baseline differs from observed target")
    target=Path(target).resolve()
    dest=Path(output)
    if dest.resolve()==target or target in dest.resolve().parents:
        raise ValueError("candidate must be outside target")
    data=canonical(plan)+b"\n"
    runner=regular(RUNNER,MAX_PLAN)
    dest.mkdir(mode=0o700,exist_ok=False)
    items={"forge_target_gate.py":runner,"quality-plan.json":data}
    meta={"format":1,"project":plan["project"],"files":{k:sha(v) for k,v in items.items()},
          "applied":False,"host_enforcement_verified":False,"approval_verified":False}
    items["KIT.json"]=canonical(meta)+b"\n"
    for name,b in items.items():
        with (dest/name).open("xb") as f:
            f.write(b)
        if (dest/name).read_bytes()!=b:
            raise ValueError("candidate write mismatch")
    return meta


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("target","plan","output"):
        p.add_argument(key)
    a=p.parse_args()
    try:
        print(json.dumps(prepare(a.target,a.plan,a.output),ensure_ascii=False,indent=2))
    except (OSError,ValueError,TypeError,RecursionError) as exc:
        print("target kit blocked: "+str(exc),file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
