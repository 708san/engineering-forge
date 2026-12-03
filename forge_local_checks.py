"""Data-only optional local checks. No project path arguments or network."""
from pathlib import Path
from forge_sources import committed_blob
from forge_json import loads

MAX_INPUT = 128 * 1024
RUNTIME_FILES = ("forge_local_checks.py", "forge_validate.py", "forge_json.py",
                 "forge_progress.py", "forge_mcp.py", "forge_sources.py", "forge_catalog.py",
                 "forge_handoff.py", "forge_impact.py", "forge_integrate.py", "forge_preview.py")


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


def handoff(catalog, commit, manifest_json, observed_json):
    from forge_handoff import compare_observed
    catalog.read(commit, "START.md")
    manifest, observed = parse(manifest_json), parse(observed_json)
    result = compare_observed(manifest, observed)
    return {"source_commit": commit, "input_hashes_supplied": True,
            "project_files_observed": False, "result": result}


def change_impact(catalog, commit, manifest_json, observed_json, graph_json):
    from forge_handoff import compare_observed
    from forge_impact import impact_observed
    catalog.read(commit, "START.md")
    manifest, observed = parse(manifest_json), parse(observed_json)
    result = compare_observed(manifest, observed)
    graph = parse(graph_json)
    if isinstance(graph, dict) and isinstance(graph.get("records"), list) and len(graph["records"]) > 500:
        raise ValueError("maximum 500 dependency records")
    return {"source_commit": commit, "input_hashes_supplied": True,
            "project_files_observed": False,
            "result": impact_observed(manifest, result, graph)}
