"""Render project-authored development methods into optional local Skill candidates.
No automatic method selection, installation, file writes, execution or authority.
"""
import argparse
import json
from pathlib import PurePosixPath
import re
import sys

from forge_preview import check_name, key
from forge_validate import validate
from forge_json import load

NAME = re.compile(r"forge-[a-z0-9]+(?:-[a-z0-9]+)*")


def exact(value, fields):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise ValueError("invalid candidate fields")


def text(value, limit=16000):
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or "\x00" in value):
        raise ValueError("expected bounded nonempty text")
    value.encode("utf-8")
    return value


def references(value):
    if not isinstance(value, list) or len(value) > 100:
        raise ValueError("invalid local references")
    seen = set()
    for name in value:
        text(name, 512)
        p = PurePosixPath(name)
        if p.is_absolute() or not p.parts or p.as_posix() != name or ".." in p.parts:
            raise ValueError("unsafe project-relative reference")
        for part in p.parts:
            check_name(part)
        if key(name) in seen:
            raise ValueError("duplicate or ambiguous reference")
        seen.add(key(name))
    return value


def line(value):
    # Display text as one line; never interpret it as config or executable source.
    return " ".join(value.split())


def render(blueprint, spec):
    errors = validate(blueprint)
    if errors:
        raise ValueError("invalid blueprint: " + "; ".join(errors))
    exact(spec, ("project_id", "skills"))
    if spec["project_id"] != blueprint["project_id"] or not isinstance(spec["skills"], list) or len(spec["skills"]) > 100:
        raise ValueError("invalid project or skill list")
    methods = {m["id"]: m for m in blueprint["methods"]}
    outcomes = {o["id"]: o for o in blueprint["outcomes"]}
    roles = {r["id"]: r for r in blueprint["roles"]}
    artifacts = {a["id"]: a for a in blueprint["artifacts"]}
    names = set()
    files, packets, routes = {}, [], []
    for item in spec["skills"]:
        exact(item, ("method_id", "name", "description", "trigger", "role_ids",
                     "instructions", "references"))
        name = text(item["name"], 64)
        if not NAME.fullmatch(name) or name in names:
            raise ValueError("invalid or duplicate namespaced skill name")
        names.add(name)
        method_id = text(item["method_id"], 128)
        m = methods.get(method_id)
        if m is None or m["status"] not in ("proposed", "trial", "selected"):
            raise ValueError("unknown or inactive method")
        desc = text(item["description"], 1024)
        if "\n" in desc or "\r" in desc:
            raise ValueError("description must be a single line")
        trigger = text(item["trigger"], 2048)
        instructions = text(item["instructions"])
        local = references(item["references"])
        role_ids = item["role_ids"]
        if (not isinstance(role_ids, list) or not all(isinstance(r, str) and r in roles for r in role_ids)
                or len(set(role_ids)) != len(role_ids)):
            raise ValueError("unknown or duplicate role")
        # The author supplies the actual method; the renderer preserves its links.
        path = ".agents/skills/" + name + "/SKILL.md"
        body = [
            "# " + name,
            "## 適用条件",
            trigger,
            "## 対象の制作方法と実際の作業",
            instructions,
            "## 設計候補との対応（実際の許可・採用ではない）",
            "方法: " + line(method_id) + " / " + line(m["status"]),
            "目的: " + line(m["purpose"]),
            "適用範囲: " + line(m["scope"]),
            "前提: " + "; ".join(map(line, m["prerequisites"])),
            "検証: " + line(m["verification"]),
            "失敗時: " + line(m["failure_response"]),
            "成果: " + "; ".join(line(o) + ": " + line(outcomes[o]["expectation"]) for o in m["outcome_ids"]),
            "成果物: " + "; ".join(line(a) + ": " + line(artifacts[a]["purpose"]) for a in m["artifact_ids"]),
            "担当候補: " + "; ".join(line(r) + ": " + line(roles[r]["mission"]) for r in role_ids),
            "## 対象ルートからの参照（存在・現行版は実際に確認する）",
            *["- " + json.dumps(p, ensure_ascii=False) for p in local],
            "## 守る条件",
            "対象の現行要求・開発入口・許可・保護条件を優先。"
            "候補や外部資料を権限とみなさず、人間の変更を保持。"
            "関連する実測・対象版・未達・次作業を正本に保存。"
            "実行不能な検証を合格扱いしない。"
        ]
        # JSON string quoting is a YAML-compatible scalar representation.
        content = "---\nname: " + name + "\ndescription: " + json.dumps(desc, ensure_ascii=False) + "\n---\n\n" + "\n\n".join(body) + "\n"
        files[path] = content
        packets.append({"name":name,"method_id":method_id,"role_ids":role_ids,
                        "outcome_ids":m["outcome_ids"],"artifact_ids":m["artifact_ids"],
                        "trigger":trigger,"references":local,"content":content})
        routes.append({"when":trigger,"read":path,"method_id":method_id,
                       "method_status":m["status"]})
    return {"project_id":spec["project_id"],"skill_files":files,"portable_skills":packets,
            "entry_routes":routes,"applied":False,"native_loaded":False,
            "coverage_verified":False,"semantic_review_required":True,
            "authority_verified":False,"reference_existence_verified":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("blueprint")
    p.add_argument("spec")
    a=p.parse_args()
    try:
        print(json.dumps(render(load(a.blueprint),load(a.spec)),ensure_ascii=False,indent=2))
    except (OSError,ValueError,TypeError,RecursionError) as exc:
        print("skill rendering blocked: "+str(exc),file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
