"""Prepare or inspect immutable Forge delivery candidates; never installs or publishes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from forge_catalog import Catalog, PackageCatalog
from forge_pack import build
from forge_json import load
from forge_sources import resolve_commit

ROOT = Path(__file__).resolve().parent
REPOSITORY = "708san/engineering-forge"
PACKAGE = "engineering-forge-skills.zip"
DESCRIPTOR = "DELIVERY.json"


def full_commit(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value):
        raise ValueError("full commit required")
    return value


def prepare(repo, ref, output):
    """New output directory only. Both files built from the same resolved commit."""
    commit = resolve_commit(repo, ref)
    data, meta = build(repo, commit)
    digest = hashlib.sha256(data).hexdigest()
    dest = Path(output)
    dest.mkdir(parents=False, exist_ok=False)
    package = dest / PACKAGE
    try:
        with package.open("xb") as f:
            f.write(data)
        packaged = PackageCatalog(package, commit, digest)
        if not Catalog(repo, commit).compare_package(commit, meta)["manifest_match"]:
            raise ValueError("source/package mismatch")
        if packaged.list(commit) != Catalog(repo, commit).list(commit):
            raise ValueError("catalog/package mismatch")
        descriptor = {"format": 1, "source_repository": REPOSITORY,
                      "source_commit": commit, "package": PACKAGE,
                      "package_sha256": digest, "reference_count": packaged.version()["reference_count"],
                      "approval_verified": False, "published": False}
        with (dest / DESCRIPTOR).open("x", encoding="utf-8") as f:
            json.dump(descriptor, f, indent=2, sort_keys=True)
            f.write("\n")
        return descriptor
    except Exception:
        # Do not delete unrelated paths. Absence of completed descriptor signals incomplete output.
        raise


def check_directory(directory, expected_commit, expected_sha256):
    """Caller supplies trusted expectations independently of the candidate directory."""
    commit = full_commit(expected_commit)
    base = Path(directory)
    meta = load(base / DESCRIPTOR)
    keys = {"format", "source_repository", "source_commit", "package", "package_sha256",
            "reference_count", "approval_verified", "published"}
    if (not isinstance(meta, dict) or set(meta) != keys or type(meta["format"]) is not int
            or meta["format"] != 1 or meta["source_repository"] != REPOSITORY
            or meta["source_commit"] != commit or meta["package"] != PACKAGE
            or meta["package_sha256"] != expected_sha256
            or meta["approval_verified"] is not False or meta["published"] is not False):
        raise ValueError("delivery descriptor mismatch")
    catalog = PackageCatalog(base / PACKAGE, commit, expected_sha256)
    if type(meta["reference_count"]) is not int or meta["reference_count"] != catalog.version()["reference_count"]:
        raise ValueError("reference count mismatch")
    return {"source_commit": commit, "content_check": "match",
            "package_sha256": expected_sha256, "installed": False,
            "approval_verified": False, "release_authenticity_verified": False}


def update_status(installed, recommended, project_pin=None):
    """Compare independently supplied versions; never claim a network observation."""
    full_commit(installed)
    full_commit(recommended)
    if project_pin is not None:
        full_commit(project_pin)
    return {"installed_commit": installed, "recommended_commit_supplied": recommended,
            "project_commit": project_pin,
            "status": "match" if installed == recommended else "different",
            "new_project_candidate": recommended,
            "existing_project_version": project_pin,
            "existing_project_update_requires_review": project_pin is not None and project_pin != recommended,
            "remote_current_observed": False, "installed": False,
            "project_changed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build_parser = sub.add_parser("prepare")
    build_parser.add_argument("--ref", required=True)
    build_parser.add_argument("--output-dir", required=True)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("directory")
    verify_parser.add_argument("--commit", required=True)
    verify_parser.add_argument("--sha256", required=True)
    status_parser = sub.add_parser("status")
    status_parser.add_argument("--installed", required=True)
    status_parser.add_argument("--recommended", required=True)
    status_parser.add_argument("--project-pin")
    a = parser.parse_args()
    try:
        if a.command == "prepare":
            result = prepare(ROOT, a.ref, a.output_dir)
        elif a.command == "verify":
            result = check_directory(a.directory, a.commit, a.sha256)
        else:
            result = update_status(a.installed, a.recommended, a.project_pin)
    except (OSError, ValueError, RuntimeError) as exc:
        print("delivery blocked: " + str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
