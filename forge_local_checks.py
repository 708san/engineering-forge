"""Data-only optional local checks. No project path arguments or network."""
from pathlib import Path
from forge_sources import committed_blob
from forge_json import loads

MAX_INPUT = 128 * 1024
RUNTIME_FILES = ("forge_local_checks.py", "forge_validate.py", "forge_json.py",
                 "forge_progress.py", "forge_mcp.py", "forge_sources.py", "forge_catalog.py")


def runtime_matches(repo, commit):
    # Observed byte equality at startup, not sandboxing or proof of trusted execution.
    root = Path(repo).resolve()
    try:
        return all(not (root / p).is_symlink() and
                   (root / p).read_bytes() == committed_blob(root, commit, p)
                   for p in RUNTIME_FILES)
    except (OSError, ValueError):
        return False


def parse(text):
    if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_INPUT:
        raise ValueError("JSON input exceeds 128 KiB or is not text")
    try:
        return loads(text)
    except RecursionError as exc:
        raise ValueError("JSON too deeply nested") from exc


def blueprint(catalog, commit, candidate_json, mode, baseline_json=None):
    from forge_validate import validate
    if mode not in ("new_proposal", "compare_baseline"):
        raise ValueError("explicit validation mode required")
    if (mode == "compare_baseline") != (baseline_json is not None):
        raise ValueError("baseline required only for compare_baseline")
    schema = loads(catalog.read(commit, "schemas/blueprint.schema.json")["content"])
    candidate = parse(candidate_json)
    baseline = parse(baseline_json) if baseline_json is not None else None
    if mode == "compare_baseline" and baseline is None:
        raise ValueError("null baseline")
    errors = validate(candidate, baseline, schema=schema)
    return {"source_commit": commit, "structural_check": "fail" if errors else "pass",
            "baseline_comparison": "supplied" if baseline_json is not None else "not_performed",
            "approval_verified": False, "runtime_verified": False,
            "semantic_review_required": True, "error_count": len(errors),
            "errors": [e[:500] for e in errors[:50]]}


def progress(catalog, commit, ledger_json, revision):
    from forge_progress import inspect
    # Pin the source before checking supplied project data.
    catalog.read(commit, "START.md")
    if not isinstance(revision, str) or len(revision) > 200:
        raise ValueError("invalid revision")
    result = inspect(parse(ledger_json), revision, revision_observed=False)
    return {"source_commit": commit, "project_revision_observed": False,
            "inspection": result, "approval_verified": False}
