"""Optional review of requirement-to-foundation traceability; never decides semantic adequacy."""
import argparse
import hashlib
import json
import sys
from forge_json import load


def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,
        separators=(",",":"),allow_nan=False).encode()).hexdigest()


def exact(obj, fields):
    if not isinstance(obj,dict) or set(obj)!=set(fields):
        raise ValueError("unexpected or missing fields")


def nonempty(value):
    return isinstance(value,str) and bool(value.strip()) and len(value)<=4096


def rows(value, fields):
    if not isinstance(value,list) or len(value)>1000:
        raise ValueError("invalid record list")
    out={}
    for row in value:
        exact(row,fields)
        key=row["id"]
        if not nonempty(key) or key in out:
            raise ValueError("invalid or duplicate ID")
        out[key]=row
    return out


def refs(value, allowed):
    if (not isinstance(value,list) or not value or not all(nonempty(x) for x in value)
            or len(set(value))!=len(value) or not set(value)<=set(allowed)):
        raise ValueError("invalid or empty references")
    return set(value)


def review(plan, observation, expected):
    if fingerprint(plan)!=expected:
        raise ValueError("retained plan fingerprint mismatch")
    exact(plan,("project","requirements","needs"))
    if not nonempty(plan["project"]):
        raise ValueError("project required")
    requirements=rows(plan["requirements"],("id","expectation","acceptance"))
    needs=rows(plan["needs"],("id","requirements","capability","criterion","due","level"))
    if not requirements or not needs:
        raise ValueError("product requirements and derived foundation needs required")
    for r in requirements.values():
        if not all(nonempty(r[k]) for k in ("expectation","acceptance")):
            raise ValueError("requirement and acceptance required")
    covered=set()
    for need in needs.values():
        covered.update(refs(need["requirements"],requirements))
        if not all(nonempty(need[k]) for k in ("capability","criterion","due")):
            raise ValueError("capability criterion and due condition required")
        if need["level"] not in ("designed","constructed","used","enforced"):
            raise ValueError("unknown required observation level")
    gaps=["requirement_unmapped:"+key for key in sorted(set(requirements)-covered)]
    exact(observation,("project","foundation_revision","responses"))
    if observation["project"]!=plan["project"] or not nonempty(observation["foundation_revision"]):
        raise ValueError("project mismatch or missing foundation revision")
    response=rows(observation["responses"],("id","method","basis","asset","owner","state","revision","evidence","blocker"))
    if not set(response)<=set(needs):
        raise ValueError("unknown foundation need")
    levels=("missing","designed","constructed","used","enforced")
    result=[]
    for key,need in needs.items():
        r=response.get(key)
        if r is None:
            gaps.append("response_missing:"+key)
            result.append({"id":key,"state":"missing","required_level":need["level"]})
            continue
        state=r["state"]
        if state not in levels or not all(isinstance(r[k],str) and len(r[k])<=4096
                for k in ("method","basis","asset","owner","revision","evidence","blocker")):
            raise ValueError("invalid observation")
        if state!="missing":
            for field in ("method","basis","owner","evidence"):
                if not nonempty(r[field]):
                    gaps.append("missing_"+field+":"+key)
            if levels.index(state)>=levels.index("constructed") and not nonempty(r["asset"]):
                gaps.append("missing_asset:"+key)
        if levels.index(state)<levels.index(need["level"]):
            gaps.append("insufficient_level:"+key)
        if r["revision"]!=observation["foundation_revision"]:
            gaps.append("stale_or_unknown_revision:"+key)
        if r["blocker"].strip():
            gaps.append("blocked:"+key)
        result.append({"id":key,"state":state,"required_level":need["level"]})
    return {"project":plan["project"],"foundation_revision":observation["foundation_revision"],
            "plan_sha256":expected,"requirements":len(requirements),"needs":len(needs),
            "responses":result,"gaps":sorted(set(gaps)),
            "assessment":"review_required" if gaps else "recorded_review_candidate",
            "semantic_adequacy_verified":False,"evidence_authenticity_verified":False,
            "product_acceptance_verified":False,"independent_review_verified":False,
            "enforcement_verified":False,"approval_verified":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan")
    p.add_argument("observation",nargs="?")
    p.add_argument("--expect")
    a=p.parse_args()
    try:
        plan=load(a.plan)
        if a.observation is None:
            if a.expect:
                raise ValueError("fingerprint mode only")
            result={"plan_sha256":fingerprint(plan),"approval_verified":False}
        else:
            if not a.expect:
                raise ValueError("independently retained plan fingerprint required")
            result=review(plan,load(a.observation),a.expect)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (OSError,ValueError,TypeError,RecursionError) as exc:
        print("foundation review blocked: "+str(exc),file=sys.stderr)
        return 1
    return 2 if result.get("assessment")=="review_required" else 0


if __name__=="__main__":
    sys.exit(main())
