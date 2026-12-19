"""Immutable reference snapshot shared by local delivery adapters."""
import hashlib
from pathlib import Path
from types import MappingProxyType
from forge_sources import REFERENCES, references_for, PREFIX, committed_sources, resolve_commit

MAX_FILE = 1024 * 1024
MAX_TOTAL = 16 * 1024 * 1024
CORE = ("START.md", "requirements.md", "architect-v0.5.md",
        ".agents/skills/architect-project/SKILL.md", "bootstrap/context-discovery.md",
        "bootstrap/continuity.md", "bootstrap/adaptive-operations.md", "bootstrap/activation.md", "bootstrap/design-assurance.md", "bootstrap/project-foundation.md", "knowledge/practical-engineering.md", "bootstrap/target-quality.md", "bootstrap/engineering-cycle.md", "bootstrap/operational-cycle.md",
        "bootstrap/contract.md", "bootstrap/portable-project.md")


class Catalog:
    """Resolve once; cache only explicitly approved foundation documents."""
    def __init__(self, repo, ref):
        self.commit = resolve_commit(Path(repo).resolve(), ref)
        blobs = committed_sources(repo, self.commit)
        items = {}
        total = 0
        for path in references_for(self.commit):
            data = blobs[path]
            total += len(data)
            if len(data) > MAX_FILE or total > MAX_TOTAL:
                raise ValueError("reference size limit")
            items[path] = data
        self._load_items(items, {
            "plugin.json": blobs["distribution/plugin.json"],
            PREFIX + "SKILL.md": blobs["distribution/SKILL.md"],
        })

    def _load_items(self, items, entrypoints):
        if set(references_for(self.commit)) != items.keys():
            raise ValueError("required reference missing")
        self._items = MappingProxyType(items)
        self._package_hashes = MappingProxyType({
            **{p: hashlib.sha256(d).hexdigest() for p, d in entrypoints.items()},
            **{PREFIX + "references/" + p: hashlib.sha256(d).hexdigest() for p, d in items.items()}
        })

    delivery = "local_committed_snapshot"

    def _pin(self, commit):
        if commit != self.commit:
            raise ValueError("source commit mismatch; call get_version and use that commit")

    def version(self):
        return {"source_commit": self.commit, "source_repository": "708san/engineering-forge",
                "delivery": self.delivery, "reference_count": len(self._items),
                "current_verified": False, "runtime_verified": False,
                "approval_verified": False}

    def list(self, commit):
        self._pin(commit)
        return {"source_commit": self.commit,
                "references": [{"path": p, "sha256": hashlib.sha256(d).hexdigest(),
                                "bytes": len(d), "core": p in CORE}
                               for p, d in sorted(self._items.items())]}

    def read(self, commit, path):
        self._pin(commit)
        if not isinstance(path, str) or path not in self._items:
            raise ValueError("reference not in curated catalog")
        data = self._items[path]
        return {"source_commit": self.commit, "path": path,
                "sha256": hashlib.sha256(data).hexdigest(), "content": data.decode("utf-8")}

    def search(self, commit, query, limit=10):
        self._pin(commit)
        if not isinstance(query, str) or not query.strip() or len(query) > 200:
            raise ValueError("query must contain 1-200 characters")
        if type(limit) is not int or not 1 <= limit <= 20:
            raise ValueError("limit must be 1-20")
        # Literal casefolded matching: no regex, execution, network or semantic relevance claim.
        needle = query.strip().casefold()
        found = []
        for path, data in self._items.items():
            lines = data.decode("utf-8").splitlines()
            matches = [(i, line) for i, line in enumerate(lines, 1) if needle in line.casefold()]
            if needle in path.casefold() or matches:
                found.append({"path": path, "path_match": needle in path.casefold(),
                              "match_lines": len(matches),
                              "excerpts": [{"line": i, "text": line[:240]} for i, line in matches[:3]]})
        found.sort(key=lambda x: (not x["path_match"], -x["match_lines"], x["path"]))
        return {"source_commit": self.commit, "search_mode": "literal_casefold",
                "total_matches": len(found), "results": found[:limit]}

    def compare_package(self, commit, manifest):
        self._pin(commit)
        fields = {"source_commit", "source_repository", "sha256", "runtime_verified", "approval_verified"}
        if not isinstance(manifest, dict) or set(manifest) != fields:
            raise ValueError("invalid package manifest")
        if manifest["source_repository"] != "708san/engineering-forge":
            raise ValueError("unexpected source repository")
        if manifest["runtime_verified"] is not False or manifest["approval_verified"] is not False:
            raise ValueError("invalid package provenance flags")
        supplied = manifest["sha256"]
        if not isinstance(supplied, dict) or not all(isinstance(v, str) for v in supplied.values()):
            raise ValueError("invalid package digest map")
        expected = self._package_hashes
        missing = sorted(expected.keys() - supplied.keys())
        extra = sorted(supplied.keys() - expected.keys())
        changed = sorted(p for p in expected.keys() & supplied.keys() if expected[p] != supplied[p])
        same_commit = manifest["source_commit"] == self.commit
        return {"source_commit": self.commit, "commit_match": same_commit,
                "manifest_match": same_commit and not (missing or extra or changed),
                "missing": missing, "extra": extra, "changed": changed,
                "package_bytes_verified": False, "runtime_verified": False,
                "approval_verified": False}


class PackageCatalog(Catalog):
    """Read only verified package bytes; no Git repository or project path needed."""
    delivery = "verified_package_snapshot"

    def __init__(self, package_path, expected_commit, expected_sha256):
        from forge_package_check import verified_entries
        entries, _ = verified_entries(package_path, expected_commit, expected_sha256)
        self.commit = expected_commit
        items = {p: entries[PREFIX + "references/" + p] for p in references_for(self.commit)}
        if any(len(data) > MAX_FILE for data in items.values()):
            raise ValueError("reference size limit")
        self._load_items(items, {p: entries[p] for p in ("plugin.json", PREFIX + "SKILL.md")})
