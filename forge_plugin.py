"""Deterministic portable integration package. No registration, installation or network."""
import hashlib
import io
import json
from urllib.parse import urlsplit
import zipfile
from pathlib import Path
import argparse
import sys

from forge_package_check import verified_entries, MANIFEST, read_regular, MAX_TOTAL
from forge_sources import PREFIX
from forge_json import loads

SCHEMA = "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"
INNER = "server/engineering-forge-skills.zip"
META = "FORGE-INTEGRATION.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def local_config(commit, package_hash):
    root = "${PLUGIN_ROOT}"
    return {"$schema": SCHEMA, "mcpServers": {"engineering_forge": {
        "type": "stdio", "command": "python3", "args": [
            "-E", "-s", "-B", root + "/server/forge_mcp_package.py",
            "--package", root + "/" + INNER, "--commit", commit, "--sha256", package_hash],
        "cwd": root + "/server"}}}


def remote_config(url):
    if not isinstance(url, str) or any(ord(ch) < 33 or ord(ch) > 126 for ch in url):
        raise ValueError("explicit HTTPS endpoint required")
    u = urlsplit(url)
    if (u.scheme != "https" or not u.hostname or u.username is not None or u.password is not None
            or u.query or u.fragment or not u.path.endswith("/mcp") or
            any(ch in url for ch in ("\\", "%", "{", "}"))):
        raise ValueError("HTTPS MCP endpoint without credentials, query or fragment required")
    # This is configuration, not verification or authorization of a destination.
    return {"$schema": SCHEMA, "mcpServers": {"engineering_forge": {
        "type": "streamable-http", "url": url,
        "extensions": {"com.openai": {"auth": {"type": "oauth"}}}}}}


def archive(entries):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for p, data in sorted(entries.items()):
            i = zipfile.ZipInfo(p, (1980, 1, 1, 0, 0, 0))
            i.create_system = 3
            i.external_attr = 0o100644 << 16
            z.writestr(i, data)
    return out.getvalue()


def integrated(package_path, commit, package_hash, *, runtime=None, remote_url=None):
    """Both variants retain identical Skill/reference bytes; local retains verified inner ZIP."""
    if (runtime is None) == (remote_url is None):
        raise ValueError("select exactly one integration transport")
    p = Path(package_path)
    entries, _ = verified_entries(p, commit, package_hash)
    raw = read_regular(p, MAX_TOTAL, label='package')
    if digest(raw) != package_hash:
        raise ValueError("package changed during read")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries[MANIFEST] = z.read(MANIFEST)
    plugin = loads(entries["plugin.json"].decode())
    plugin["name"] = "engineering-forge-local" if runtime is not None else "engineering-forge-remote"
    # Separate installation identity from Skills-only package. SOURCE.json refers to inner original manifest.
    entries["plugin.json"] = encode(plugin)
    if runtime is not None:
        entries["mcp.json"] = encode(local_config(commit, package_hash))
        entries[INNER] = raw
        for name, data in runtime.items():
            entries["server/" + name] = data
    else:
        entries["mcp.json"] = encode(remote_config(remote_url))
    entries[META] = encode({"source_commit": commit, "skills_package_sha256": package_hash,
        "transport": "stdio" if runtime is not None else "streamable-http",
        "source_manifest_scope": "original Skills package, not integration overlay",
        "host_verified": False, "endpoint_verified": False, "installed": False})
    return archive(entries)


def main():
    from forge_release_candidate import check_candidate, bounded_read, runtime_entries, RUNTIME, PACKAGE, MANIFEST as RELEASE
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidate")
    p.add_argument("--commit", required=True)
    p.add_argument("--manifest-sha256", required=True)
    p.add_argument("--remote-url", required=True, help="approved, separately operated HTTPS OAuth MCP endpoint")
    p.add_argument("--output", required=True)
    a = p.parse_args()
    try:
        base = Path(a.candidate)
        check_candidate(base, a.commit, a.manifest_sha256)
        meta = loads(bounded_read(base / RELEASE).decode())
        data = integrated(base / PACKAGE, a.commit, meta["files"][PACKAGE], remote_url=a.remote_url)
        with Path(a.output).open("xb") as stream:
            stream.write(data)
        print(json.dumps({"source_commit": a.commit, "package_sha256": digest(data),
                          "endpoint_verified": False, "installed": False}))
    except (ValueError, OSError, RuntimeError, zipfile.BadZipFile) as exc:
        print("plugin generation blocked: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
