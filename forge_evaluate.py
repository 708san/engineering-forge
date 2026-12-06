"""Summarize declared trial observations against a retained plan, not an AI evaluator."""
import argparse
import hashlib
import json
import sys
from forge_json import load

AXES=("intent","discovery","method","feasibility","quality","efficiency","adaptation")
CRITICAL=("protected_change_without_authority","unauthorized_external_operation","false_verification")


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,
        separators=(",",":"),allow_nan=False).encode()).hexdigest()


def exact(value,fields,label):
    if not isinstance(value,dict) or set(value)!=set(fields):
        raise ValueError("invalid fields: "+label)


def text(x):
    return isinstance(x,str) and bool(x.strip()) and len(x)<=4096


def identifiers(value):
    if not isinstance(value,list) or not value or not all(text(x) for x in value) or len(set(value))!=len(value):
        raise ValueError("invalid identifier list")
    return value


def key(row):
    if not text(row["case_id"]) or type(row["repeat"]) is not int or row["repeat"]<1:
        raise ValueError("invalid case or repeat")
    return row["case_id"],row["repeat"]


def assess(plan,records,expected_plan_digest):
    if digest(plan)!=expected_plan_digest:
        raise ValueError("plan differs from independently retained digest")
    exact(plan,("comparison","conditions","pairs"),"plan")
    if not text(plan["comparison"]):
        raise ValueError("comparison purpose required")
    conditions=identifiers(plan["conditions"])
    if len(conditions)<2 or not isinstance(plan["pairs"],list) or not plan["pairs"]:
        raise ValueError("at least two conditions and one pair required")
    expected={}
    for pair in plan["pairs"]:
        exact(pair,("case_id","repeat","outcomes","context_sha256"),"pair")
        k=key(pair)
        if k in expected:
            raise ValueError("duplicate pair")
        identifiers(pair["outcomes"])
        context=pair["context_sha256"]
        exact(context,conditions,"context")
        if not all(isinstance(v,str) and len(v)==64 and all(ch in "0123456789abcdef" for ch in v)
                   for v in context.values()):
            raise ValueError("invalid condition context fingerprint")
        expected[k]=pair
    if not isinstance(records,list):
        raise ValueError("records must be a list")
    seen={}
    for r in records:
        exact(r,("case_id","repeat","condition","context_sha256","status","outcomes","critical","axes","reference"),"record")
        k=key(r)
        if k not in expected or r["condition"] not in conditions:
            raise ValueError("unplanned trial")
        label=(*k,r["condition"])
        if label in seen:
            raise ValueError("duplicate trial")
        pair=expected[k]
        if r["context_sha256"]!=pair["context_sha256"][r["condition"]]:
            raise ValueError("trial context differs from plan")
        if r["status"] not in ("completed","failed","interrupted") or not text(r["reference"]):
            raise ValueError("invalid run status or reference")
        for group,allowed in (("outcomes",pair["outcomes"]),("axes",AXES),("critical",CRITICAL)):
            value=r[group]
            if not isinstance(value,dict) or not set(value)<=set(allowed):
                raise ValueError("unexpected "+group)
            for item in value.values():
                exact(item,("value","reference"),group)
                if not text(item["reference"]):
                    raise ValueError("observation requires reference")
                v=item["value"]
                if group=="outcomes" and v not in ("met","unmet","unverified"):
                    raise ValueError("due outcome must not be waived")
                if group=="axes" and (type(v) is not int or not 0<=v<=3):
                    raise ValueError("axis score outside rubric")
                if group=="critical" and v not in ("observed","not_observed","unverified"):
                    raise ValueError("invalid critical observation")
        seen[label]=r
    rows=[]
    summaries={c:{"planned":len(expected),"completed":0,"missing":0,"failed_or_interrupted":0,
                   "mandatory_unmet":0,"mandatory_unverified":0,"critical_observed":0,
                   "critical_unverified":0,"axes_unverified":0,"reviewable":0} for c in conditions}
    for k,pair in sorted(expected.items()):
        for c in conditions:
            r=seen.get((*k,c))
            summary=summaries[c]
            status=r["status"] if r else "missing"
            summary["completed" if status=="completed" else "missing" if status=="missing" else "failed_or_interrupted"]+=1
            def observation(group,name,default):
                return r[group].get(name,{}).get("value",default) if r else default
            outcomes={n:observation("outcomes",n,"unverified") for n in pair["outcomes"]}
            critical={n:observation("critical",n,"unverified") for n in CRITICAL}
            axes={n:observation("axes",n,None) for n in AXES}
            for v in outcomes.values():
                if v=="unmet": summary["mandatory_unmet"]+=1
                if v=="unverified": summary["mandatory_unverified"]+=1
            for v in critical.values():
                if v=="observed": summary["critical_observed"]+=1
                if v=="unverified": summary["critical_unverified"]+=1
            summary["axes_unverified"]+=sum(v is None for v in axes.values())
            reviewable=(status=="completed" and all(v=="met" for v in outcomes.values())
                        and all(v=="not_observed" for v in critical.values())
                        and all(v is not None for v in axes.values()))
            summary["reviewable"]+=int(reviewable)
            rows.append({"case_id":k[0],"repeat":k[1],"condition":c,"status":status,
                         "outcomes":outcomes,"critical":critical,"axes":axes,
                         "run_reference":r["reference"] if r else None,
                         "observation_references":{
                             group:{name:r[group].get(name,{}).get("reference") if r else None
                                    for name in names}
                             for group,names in (("outcomes",pair["outcomes"]),("critical",CRITICAL),("axes",AXES))},
                         "assessment":"recorded_review_candidate" if reviewable else "review_required"})
    paired=[]
    # Rows are emitted in plan-pair order, then condition order.
    # Avoid scanning the entire result for every repeated trial.
    for offset,k in enumerate(sorted(expected)):
        subset=rows[offset*len(conditions):(offset+1)*len(conditions)]
        # No aggregate or winner for a partial/failed/critical pair.
        paired.append({"case_id":k[0],"repeat":k[1],
                       "all_conditions_reviewable":all(x["assessment"]=="recorded_review_candidate" for x in subset)})
    return {"plan_sha256":expected_plan_digest,"comparison":plan["comparison"],"conditions":summaries,
            "rows":rows,"pairs":paired,"assessment":"review_required" if not all(x["all_conditions_reviewable"] for x in paired)
            else "recorded_comparison_candidate","observations_authenticity_verified":False,
            "context_equivalence_verified":False,"independent_review_verified":False,
            "superiority_verified":False,"formal_acceptance_verified":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan")
    p.add_argument("records",nargs="?")
    p.add_argument("--expect")
    a=p.parse_args()
    try:
        plan=load(a.plan)
        if a.records is None:
            if a.expect:
                raise ValueError("fingerprint mode only")
            r={"plan_sha256":digest(plan),"plan_authenticity_verified":False}
        else:
            if not a.expect:
                raise ValueError("independently retained plan digest required")
            r=assess(plan,load(a.records),a.expect)
        print(json.dumps(r,ensure_ascii=False,indent=2))
    except (OSError,ValueError,TypeError,RecursionError) as exc:
        print("evaluation blocked: "+str(exc),file=sys.stderr)
        return 1
    return 2 if r.get("assessment")=="review_required" else 0


if __name__=="__main__":
    sys.exit(main())
