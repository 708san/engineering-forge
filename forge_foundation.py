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


def observe_local(plan, observation, expected, directory, quality_plan, binding,
                  expected_binding, *, execute=False):
    """Join retained requirements to a fresh observation of selected local files/checks.
    The binding is a reviewer-supplied projection, not a semantic decision or sandbox.
    """
    from forge_target_gate import inspect, validate, canonical, sha
    report=review(plan,observation,expected)
    if fingerprint(binding)!=expected_binding:
        raise ValueError("retained local binding fingerprint mismatch")
    exact(binding,("plan_sha256","quality_plan_sha256","mappings"))
    if binding["plan_sha256"]!=expected:
        raise ValueError("binding refers to a different foundation plan")
    validate(quality_plan)
    if binding["quality_plan_sha256"]!=sha(canonical(quality_plan)):
        raise ValueError("quality plan differs from retained binding")
    if quality_plan["project"]!=plan["project"]:
        raise ValueError("quality plan project mismatch")
    needs={n["id"]:n for n in plan["needs"]}
    mappings=rows(binding["mappings"],("id","assets","checks"))
    if set(mappings)!=set(needs):
        raise ValueError("binding must cover every due need")
    available={c["id"] for c in quality_plan["checks"]}
    for name,mapping in mappings.items():
        refs(mapping["assets"],quality_plan["inputs"])
        checks=mapping["checks"]
        if checks==[]:
            if needs[name]["level"] in ("used","enforced"):
                raise ValueError("used or enforced need requires local check mapping")
        else:
            refs(checks,available)
    observed=inspect(directory,quality_plan,execute=execute)
    by_id={r["id"]:r for r in observed["checks"]}
    gaps=list(report["gaps"])
    if observation["foundation_revision"]!=observed["input_revision"]:
        gaps.append("declared_revision_differs_from_local_inputs")
    gaps.extend("local_gate:"+g for g in observed["gaps"])
    if observed["assessment"]!="checks_passed":
        gaps.append("local_gate_not_passed")
    declared = {r["id"]: r for r in observation["responses"]}
    rows_out=[]
    for name,mapping in mappings.items():
        claim = declared.get(name)
        if (claim and claim["state"] in ("constructed", "used", "enforced")
                and claim["asset"] not in mapping["assets"]):
            gaps.append("asset_not_in_binding:"+name)
        results=[by_id[k] for k in mapping["checks"]]
        for check in results:
            if check["state"]!="pass" or check["revision"]!=observed["input_revision"]:
                gaps.append("local_check_unresolved:"+name+":"+check["id"])
        if claim and claim["state"] in ("used", "enforced") and not results:
            gaps.append("claimed_use_without_local_check:"+name)
        if needs[name]["level"]=="enforced" or (claim and claim["state"]=="enforced"):
            gaps.append("enforcement_not_observed_locally:"+name)
        rows_out.append({"id":name,"asset_hashes":{
            p:observed["input_hashes"][p] for p in mapping["assets"]},
            "checks":results,"semantic_use_verified":False})
    return {**report,"gaps":sorted(set(gaps)),
            "assessment":"review_required" if gaps else "local_review_candidate",
            "binding_sha256":expected_binding,"local_input_revision":observed["input_revision"],
            "local_observation":observed,"local_mappings":rows_out,
            "selected_inputs_only":True,"native_use_verified":False,
            "enforcement_verified":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan")
    p.add_argument("observation",nargs="?")
    p.add_argument("--expect")
    p.add_argument("--target",help="trusted local target directory")
    p.add_argument("--quality-plan",help="approved local check plan")
    p.add_argument("--binding",help="reviewer-retained need-to-asset/check mapping")
    p.add_argument("--expect-binding",help="independently retained canonical binding fingerprint")
    p.add_argument("--execute",action="store_true",help="run only separately approved trusted local commands")
    a=p.parse_args()
    try:
        plan=load(a.plan)
        local=(a.target,a.quality_plan,a.binding,a.expect_binding)
        if any(local) and not all(local):
            raise ValueError("local observation requires target, quality plan, binding and its fingerprint")
        if a.execute and not all(local):
            raise ValueError("execute requires full local observation arguments")
        if a.observation is None:
            if a.expect or any(local):
                raise ValueError("fingerprint mode only")
            result={"plan_sha256":fingerprint(plan),"approval_verified":False}
        else:
            if not a.expect:
                raise ValueError("independently retained plan fingerprint required")
            observation=load(a.observation)
            if all(local):
                result=observe_local(plan,observation,a.expect,a.target,load(a.quality_plan),
                    load(a.binding),a.expect_binding,execute=a.execute)
            else:
                result=review(plan,observation,a.expect)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (OSError,ValueError,TypeError,RecursionError) as exc:
        print("foundation review blocked: "+str(exc),file=sys.stderr)
        return 1
    return 2 if result.get("assessment")=="review_required" else 0


if __name__=="__main__":
    sys.exit(main())
