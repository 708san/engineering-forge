"""Optional data-only review of development-cycle observations, not semantic assurance."""
import argparse
import hashlib
import re
import json
import sys
from forge_json import load

CAPABILITIES = ("intent", "architecture", "method", "coordination",
                "change", "quality", "continuity", "improvement")


def object_fields(value, fields, label):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise ValueError("invalid fields: " + label)


def string(value, label):
    if not isinstance(value, str):
        raise ValueError("expected string: " + label)
    return bool(value.strip())


def entries(values, fields, label):
    if not isinstance(values, list):
        raise ValueError("expected list: " + label)
    result = {}
    for v in values:
        object_fields(v, fields, label)
        if not string(v["id"], label) or v["id"] in result:
            raise ValueError("empty or duplicate id: " + label)
        result[v["id"]] = v
    return result


def ids(values, label):
    if not isinstance(values, list) or not all(string(v, label) for v in values):
        raise ValueError("invalid id list: " + label)
    if len(set(values)) != len(values):
        raise ValueError("duplicate expected id: " + label)
    return set(values)


def start_digest(start):
    """Fingerprint the declared start contract, not its approval or authority."""
    return hashlib.sha256(json.dumps(start, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def inspect(doc, retained_start=None, *, expected_start_digest=None):
    if expected_start_digest is not None:
        if (retained_start is None or not isinstance(expected_start_digest, str)
                or not re.fullmatch(r"[0-9a-f]{64}", expected_start_digest)
                or start_digest(retained_start) != expected_start_digest):
            raise ValueError("independently retained start digest required and must match")
    object_fields(doc, ("capabilities", "start", "close"), "cycle")
    caps = doc["capabilities"]
    object_fields(caps, CAPABILITIES, "capabilities")
    gaps = []
    for name in CAPABILITIES:
        item = caps[name]
        object_fields(item, ("state", "reference"), name)
        if item["state"] not in ("observed", "declared", "missing", "unknown"):
            raise ValueError("invalid capability state")
        ref = string(item["reference"], name)
        if item["state"] != "observed" or not ref:
            gaps.append(name + ":" + item["state"] + ("" if ref else ":no_reference"))
    s = doc["start"]
    required = ("revision", "task", "requirements", "method", "quality", "authority")
    object_fields(s, (*required, "check_ids", "impact_ids"), "start")
    start_gaps = [k for k in required if not string(s[k], k)]
    check_ids = ids(s["check_ids"], "check_ids")
    if not check_ids:
        # A manual review can be a check. An empty plan cannot attest one.
        start_gaps.append("check_ids")
    impact_ids = ids(s["impact_ids"], "impact_ids")
    contract_gaps = []
    if retained_start is not None:
        object_fields(retained_start, (*required, "check_ids", "impact_ids"), "retained_start")
        for key in required:
            string(retained_start[key], key)
            if retained_start[key] != s[key]:
                contract_gaps.append("start_changed:" + key)
        for key, actual in (("check_ids", check_ids), ("impact_ids", impact_ids)):
            for name in sorted(ids(retained_start[key], key) - actual):
                contract_gaps.append("start_obligation_removed:" + key + ":" + name)
    close = doc["close"]
    problems, improvements = [], []
    if close is not None:
        object_fields(close, ("revision", "result", "checks", "impact", "continuity", "improvement"), "close")
        for name in ("revision", "result", "continuity"):
            if not string(close[name], name):
                problems.append("close_missing:" + name)
        checks = entries(close["checks"], ("id", "state", "revision", "reference"), "checks")
        impacts = entries(close["impact"], ("id", "state", "reference"), "impact")
        for expected, actual, label in [(check_ids, checks, "check"), (impact_ids, impacts, "impact")]:
            for name in sorted(expected - actual.keys()):
                problems.append("missing_" + label + ":" + name)
            for name in sorted(actual.keys() - expected):
                problems.append("unexpected_" + label + ":" + name)
        for name, item in sorted(checks.items()):
            if item["state"] not in ("pass", "fail", "not_run"):
                raise ValueError("invalid check state")
            ref = string(item["reference"], name)
            string(item["revision"], name)
            if item["state"] != "pass" or not ref or not item["revision"].strip() or item["revision"] != close["revision"]:
                problems.append("check_unresolved:" + name)
        for name, item in sorted(impacts.items()):
            if item["state"] not in ("updated", "unchanged", "unresolved"):
                raise ValueError("invalid impact state")
            ref = string(item["reference"], name)
            if item["state"] == "unresolved" or not ref:
                problems.append("impact_unresolved:" + name)
        imp = close["improvement"]
        object_fields(imp, ("state", "reference"), "improvement")
        if imp["state"] not in ("no_issue", "action_needed", "action_taken", "unknown"):
            raise ValueError("invalid improvement state")
        ref = string(imp["reference"], "improvement")
        if not ref or imp["state"] == "unknown":
            problems.append("improvement_review_unconfirmed")
        if imp["state"] == "action_needed":
            improvements.append("development_system_followup")
    return {"capability_gaps": gaps, "start_gaps": start_gaps,
            "close_gaps": problems, "improvement_followup": improvements,
            "retained_start_compared": retained_start is not None,
            "start_sha256": start_digest(s),
            "retained_start_sha256": start_digest(retained_start) if retained_start is not None else None,
            "retained_start_digest_matched": expected_start_digest is not None,
            "start_contract_gaps": contract_gaps,
            "start_assessment": "review_required" if gaps or start_gaps or contract_gaps else "recorded_candidate",
            "close_assessment": "not_submitted" if close is None else (
                "review_required" if gaps or start_gaps or problems or contract_gaps else "recorded_candidate"),
            "semantic_review_required": True, "evidence_authenticity_verified": False,
            "authority_verified": False, "formal_acceptance_verified": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("observation")
    p.add_argument("--retained-start", help="separately retained original start contract JSON")
    p.add_argument("--expect-start", help="independently retained SHA-256 of original start contract")
    a = p.parse_args()
    try:
        r = inspect(load(a.observation), load(a.retained_start) if a.retained_start else None,
                    expected_start_digest=a.expect_start)
        print(json.dumps(r, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        print("cycle review blocked: " + str(exc), file=sys.stderr)
        return 1
    return 2 if "review_required" in (r["start_assessment"], r["close_assessment"]) else 0


if __name__ == "__main__":
    sys.exit(main())
