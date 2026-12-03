"""Read-only probe: public GitHub API and raw content, without credentials.

Run on a network-enabled host. No tokens, no GitHub client, no external mirror.
Output is diagnostic evidence, not evidence of ChatGPT web access.
"""
import argparse
import base64
import hashlib
import json
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, build_opener, ProxyHandler

REPO = "708san/engineering-forge"
API = "https://api.github.com/repos/" + REPO
RAW = "https://raw.githubusercontent.com/" + REPO
OPENER = build_opener(ProxyHandler({}))
REQUIRED = (
    "START.md", "requirements.md", "architect-v0.5.md",
    ".agents/skills/architect-project/SKILL.md",
    "bootstrap/context-discovery.md", "bootstrap/continuity.md",
    "bootstrap/engineering-cycle.md", "bootstrap/contract.md",
    "bootstrap/portable-project.md", "bootstrap/current.md",
    "examples/calibration-allocation/allocation.py",
    "distribution/plugin.json", ".github/workflows/tests.yml",
)


def get(url, accept="*/*"):
    request = Request(url, headers={"User-Agent": "Engineering-Forge-public-access-probe/1",
                                    "Accept": accept})
    try:
        with OPENER.open(request, timeout=15) as response:
            data = response.read(2_000_001)
            print(json.dumps({"url": url, "status": response.status,
                              "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                              "rate_remaining": response.headers.get("X-RateLimit-Remaining")}), flush=True)
            if len(data) > 2_000_000:
                raise ValueError("response too large")
            if response.status != 200:
                raise ValueError("unexpected status")
            return data
    except HTTPError as e:
        print(json.dumps({"url": url, "status": e.code,
                          "rate_remaining": e.headers.get("X-RateLimit-Remaining"),
                          "rate_reset": e.headers.get("X-RateLimit-Reset")}), flush=True)
        raise
    except URLError as e:
        print(json.dumps({"url": url, "network_error": str(e.reason)}), flush=True)
        raise


def api(path):
    return json.loads(get(API + path, "application/vnd.github+json"))


def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--branch', default='current')
    parser.add_argument('--expected-commit')
    parser.add_argument('--check-index', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]*', args.branch):
        raise ValueError('invalid branch')
    if args.expected_commit and not re.fullmatch(r'[0-9a-f]{40}', args.expected_commit):
        raise ValueError('invalid expected commit')
    print("Anonymous direct HTTP probe: no Authorization, cookies or API key", flush=True)
    control = get("https://raw.githubusercontent.com/octocat/Hello-World/master/README")
    if b"Hello World" not in control:
        raise ValueError("control body mismatch")
    repo = api("")
    if repo.get("private") is not False:
        raise ValueError("repository not public")
    branch = api("/branches/" + quote(args.branch, safe=""))
    commit = branch["commit"]["sha"]
    tree = branch["commit"]["commit"]["tree"]["sha"]
    if not all(re.fullmatch(r"[0-9a-f]{40}", v) for v in (commit, tree)):
        raise ValueError("invalid commit/tree")
    if args.expected_commit and commit != args.expected_commit:
        raise ValueError("branch changed or unexpected commit")
    listing = api("/git/trees/" + tree + "?recursive=1")
    if listing["truncated"] or listing["sha"] != tree:
        raise ValueError("incomplete or wrong tree")
    entries = {x["path"]: x for x in listing["tree"] if x["type"] == "blob"}
    print(json.dumps({"commit": commit, "tree": tree, "files": len(entries)}), flush=True)
    required = REQUIRED + (("INDEX.md", "bootstrap/acquisition.md", "USAGE.md") if args.check_index else ())
    for path in required:
        data = get(RAW + "/" + commit + "/" + quote(path))
        if blob_sha(data) != entries[path]["sha"]:
            raise ValueError("raw content mismatch: " + path)
        content = data.decode("utf-8")
        if path == "INDEX.md":
            indexed = re.findall(r"^- `([^`]+)`$", content, flags=re.M)
            if len(indexed) != len(set(indexed)) or set(indexed) != set(entries):
                raise ValueError("source index differs from fixed tree")
    path = "START.md"
    response = api("/contents/" + path + "?ref=" + commit)
    if response["encoding"] != "base64":
        raise ValueError("unexpected contents encoding")
    data = base64.b64decode(response["content"])
    if blob_sha(data) != entries[path]["sha"] or response["sha"] != entries[path]["sha"]:
        raise ValueError("API content mismatch")
    print(json.dumps({"result": "anonymous_http_verified", "commit": commit,
                      "branch": args.branch, "pinned_raw_files": len(required),
                      "source_index_verified": args.check_index, "api_contents_verified": True,
                      "chatgpt_web_verified": False}), flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as e:
        print("probe failed: " + str(e), file=sys.stderr)
        sys.exit(1)
