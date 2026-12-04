"""Manager-only staging and launch-config generation; no activation or project access."""
import argparse
import json
import os
from pathlib import Path
import stat
import sys
import tomllib
import zipfile

from forge_delivery import full_commit
from forge_json import loads
from forge_release_candidate import (FILES, MANIFEST, CHECKSUMS, RUNTIME, PACKAGE,
    bounded_read, check_candidate, runtime_entries, encoded)

ASSETS = (*FILES, MANIFEST, CHECKSUMS)
MARKER = "STAGED.json"
SERVER = "engineering_forge"
TOOLS = ("get_version", "get_start", "list_resources", "read_resource",
         "search_knowledge", "compare_skills_manifest", "get_capabilities")


def real_directory(path):
    p = Path(path)
    if not stat.S_ISDIR(p.lstat().st_mode):
        raise ValueError("expected real directory")
    return p.resolve(strict=True)


def new_file(path, data):
    with path.open("xb") as out:
        out.write(data)


def marker(commit, digest):
    return {"format": 1, "source_commit": commit, "manifest_sha256": digest,
            "stage": "prepared", "activated": False, "host_verified": False,
            "approval_verified": False}


def check_payload(version, commit, digest):
    assets = real_directory(version / "assets")
    runtime = real_directory(version / "runtime")
    if set(p.name for p in assets.iterdir()) != set(ASSETS):
        raise ValueError("unexpected staged asset")
    check_candidate(assets, commit, digest)
    entries = runtime_entries(bounded_read(assets / RUNTIME), commit)
    if set(p.name for p in runtime.iterdir()) != set(entries):
        raise ValueError("unexpected runtime entry")
    for name, data in entries.items():
        if bounded_read(runtime / name) != data:
            raise ValueError("runtime content mismatch: " + name)
    return loads(bounded_read(assets / MANIFEST).decode("utf-8"))


def stage(store, candidate, commit, digest):
    """Copy allowlisted assets, verify copied bytes, extract exact runtime, mark complete."""
    commit = full_commit(commit)
    source = real_directory(candidate)
    base = real_directory(store)
    check_candidate(source, commit, digest)
    version = base / commit
    # Never replace an existing version, even after a failed preparation.
    version.mkdir(mode=0o700, exist_ok=False)
    assets, runtime = version / "assets", version / "runtime"
    assets.mkdir(mode=0o700)
    runtime.mkdir(mode=0o700)
    for name in ASSETS:
        new_file(assets / name, bounded_read(source / name))
    check_candidate(assets, commit, digest)
    for name, data in runtime_entries(bounded_read(assets / RUNTIME), commit).items():
        new_file(runtime / name, data)
    check_payload(version, commit, digest)
    new_file(version / MARKER, encoded(marker(commit, digest)))
    return {"source_commit": commit, "directory": str(version),
            "content_check": "match", "prepared": True,
            "activated": False, "installed": False, "approval_verified": False}


def inspect_version(store, commit, digest):
    commit = full_commit(commit)
    version = real_directory(real_directory(store) / commit)
    if set(p.name for p in version.iterdir()) != {"assets", "runtime", MARKER}:
        raise ValueError("incomplete or unexpected staged version")
    if bounded_read(version / MARKER) != encoded(marker(commit, digest)):
        raise ValueError("stage marker mismatch")
    meta = check_payload(version, commit, digest)
    return version, meta


def select_version(recommended, project_pin=None):
    """Policy only: never switch an existing project to a newly recommended version."""
    full_commit(recommended)
    if project_pin is not None:
        full_commit(project_pin)
    return project_pin if project_pin is not None else recommended


def launch_config(store, commit, digest, python_path):
    version, meta = inspect_version(store, commit, digest)
    # Keep the user-selected interpreter path: resolving a venv symlink can lose its venv.
    interpreter = Path(python_path)
    if not interpreter.is_absolute() or not interpreter.is_file() or not os.access(interpreter, os.X_OK):
        raise ValueError("trusted executable absolute Python path required")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in str(interpreter) + str(version)):
        raise ValueError("unsupported control character in path")
    runtime = version / "runtime"
    return {"command": str(interpreter), "args": [
        "-E", "-s", "-B", str(runtime / "forge_mcp_package.py"),
        "--package", str(version / "assets" / PACKAGE),
        "--commit", commit, "--sha256", meta["files"][PACKAGE]],
        "cwd": str(runtime)}


def codex_toml(config, commit):
    # Full commit in server ID allows multiple versions without collisions.
    name = SERVER + "_" + full_commit(commit)
    data = f"[mcp_servers.{name}]\n"
    for key in ("command", "args", "cwd"):
        data += key + " = " + json.dumps(config[key], ensure_ascii=False) + "\n"
    data += "enabled_tools = " + json.dumps(list(TOOLS)) + "\n"
    # Validate serialization rather than writing any existing user config.
    if tomllib.loads(data)["mcp_servers"][name]["args"] != config["args"]:
        raise ValueError("invalid generated TOML")
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    for action in ("stage", "verify", "config"):
        a = sub.add_parser(action)
        a.add_argument("--store", required=True)
        a.add_argument("--commit", required=True)
        a.add_argument("--manifest-sha256", required=True)
        if action == "stage":
            a.add_argument("--candidate", required=True)
        if action == "config":
            a.add_argument("--python", required=True)
            a.add_argument("--format", choices=("codex", "json"), default="codex")
    s = sub.add_parser("select")
    s.add_argument("--recommended", required=True)
    s.add_argument("--project-pin")
    a = p.parse_args()
    try:
        if a.command == "select":
            result = {"source_commit": select_version(a.recommended, a.project_pin),
                      "recommended_commit_supplied": a.recommended,
                      "project_pin": a.project_pin, "remote_current_observed": False,
                      "activated": False}
        elif a.command == "stage":
            result = stage(a.store, a.candidate, a.commit, a.manifest_sha256)
        elif a.command == "verify":
            version, _ = inspect_version(a.store, a.commit, a.manifest_sha256)
            result = {"source_commit": a.commit, "directory": str(version),
                      "content_check": "match", "activated": False,
                      "approval_verified": False}
        else:
            config = launch_config(a.store, a.commit, a.manifest_sha256, a.python)
            if a.format == "codex":
                print(codex_toml(config, a.commit), end="")
                return 0
            result = {"mcpServers": {SERVER + "_" + a.commit: config}}
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
        print("distribution store blocked: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
