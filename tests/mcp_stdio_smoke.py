"""Mandatory real subprocess integration test in the dedicated MCP workflow."""
import asyncio
import json
from pathlib import Path
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]


async def main():
    params = StdioServerParameters(command=sys.executable,
        args=["-B", str(ROOT / "forge_mcp.py"), "--ref", "HEAD"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            names = {t.name for t in (await session.list_tools()).tools}
            assert names == {"get_version", "get_start", "list_resources", "read_resource",
                             "search_knowledge", "get_capabilities", "validate_blueprint", "get_progress",
                             "compare_skills_manifest", "verify_handoff", "check_change_impact"}, names

            async def call(name, args):
                result = await session.call_tool(name, args)
                assert not result.isError, result
                return result.structuredContent or json.loads(result.content[0].text)

            v = await call("get_version", {})
            commit = v["source_commit"]
            assert len(commit) == 40 and not v["current_verified"]
            start = await call("get_start", {"source_commit": commit})
            assert "Engineering Forge" in start["content"]
            assert "bootstrap/operational-cycle.md" in start["content"]
            operational = await call("read_resource", {"source_commit": commit, "path":"bootstrap/operational-cycle.md"})
            assert operational["content"].encode("utf-8") == (ROOT / "bootstrap/operational-cycle.md").read_bytes()
            catalog = await call("list_resources", {"source_commit": commit})
            assert any(r["path"] == "bootstrap/operational-cycle.md" and r["core"] and r["sha256"] == operational["sha256"] for r in catalog["references"])
            print("Common operational guidance verified through MCP protocol")
            assert "bootstrap/adaptive-operations.md" in start["content"]
            adaptive = await call("read_resource", {"source_commit": commit, "path":"bootstrap/adaptive-operations.md"})
            assert adaptive["content"].encode("utf-8") == (ROOT / "bootstrap/adaptive-operations.md").read_bytes()
            assert any(r["path"] == "bootstrap/adaptive-operations.md" and r["core"] and r["sha256"] == adaptive["sha256"] for r in catalog["references"])
            print("Adaptive operations guidance verified through MCP protocol")
            assert "bootstrap/target-quality.md" in start["content"]
            quality = await call("read_resource", {"source_commit": commit, "path":"bootstrap/target-quality.md"})
            assert quality["content"].encode("utf-8") == (ROOT / "bootstrap/target-quality.md").read_bytes()
            assert any(r["path"] == "bootstrap/target-quality.md" and r["core"] and r["sha256"] == quality["sha256"] for r in catalog["references"])
            print("Target quality guidance verified through MCP protocol")
            assert "bootstrap/activation.md" in start["content"]
            activation = await call("read_resource", {"source_commit": commit, "path":"bootstrap/activation.md"})
            assert activation["content"].encode("utf-8") == (ROOT / "bootstrap/activation.md").read_bytes()
            assert any(r["path"] == "bootstrap/activation.md" and r["core"] and r["sha256"] == activation["sha256"] for r in catalog["references"])
            print("Activation guidance verified through MCP protocol")
            assert "bootstrap/design-assurance.md" in start["content"]
            assurance = await call("read_resource", {"source_commit": commit, "path":"bootstrap/design-assurance.md"})
            assert assurance["content"].encode("utf-8") == (ROOT / "bootstrap/design-assurance.md").read_bytes()
            assert any(r["path"] == "bootstrap/design-assurance.md" and r["core"] and r["sha256"] == assurance["sha256"] for r in catalog["references"])
            print("Design assurance guidance verified through MCP protocol")
            for required in ("bootstrap/project-foundation.md", "knowledge/practical-engineering.md"):
                assert required in start["content"]
                guidance = await call("read_resource", {"source_commit": commit, "path":required})
                assert guidance["content"].encode("utf-8") == (ROOT / required).read_bytes()
                assert any(r["path"] == required and r["core"] and r["sha256"] == guidance["sha256"] for r in catalog["references"])
            print("Project foundation and practical engineering guidance verified through MCP protocol")
            refs = await call("list_resources", {"source_commit": commit})
            assert any(x["path"] == "START.md" and x["sha256"] == start["sha256"] for x in refs["references"])
            search = await call("search_knowledge", {"source_commit": commit, "query": "START.md", "limit": 2})
            assert search["results"] and len(search["results"]) <= 2
            caps = await call("get_capabilities", {})
            assert not caps["project_write"] and not caps["project_read"] and caps["validation_tools"]
            candidate = (ROOT / "examples/portable-candidate/blueprint.json").read_text(encoding="utf-8")
            baseline = (ROOT / "examples/portable-candidate/baseline.example.json").read_text(encoding="utf-8")
            valid = await call("validate_blueprint", {"source_commit": commit, "candidate_json": candidate, "mode": "compare_baseline", "baseline_json": baseline})
            assert valid["structural_check"] == "pass" and not valid["approval_verified"]
            invalid = await call("validate_blueprint", {"source_commit": commit, "candidate_json": "{}", "mode": "new_proposal"})
            assert invalid["structural_check"] == "fail"
            ledger = (ROOT / "examples/progress-ledger.json").read_text(encoding="utf-8")
            state = await call("get_progress", {"source_commit": commit, "ledger_json": ledger, "revision": "synthetic-r1"})
            assert not state["project_revision_observed"]
            # Protocol-level tests for the delivery and hash-only project checks.
            sys.path.insert(0, str(ROOT))
            from forge_pack import build
            from forge_handoff import snapshot
            _, meta = build(ROOT, commit)
            match = await call("compare_skills_manifest", {"source_commit": commit, "manifest_json": json.dumps(meta)})
            assert match["manifest_match"] and not match["package_bytes_verified"]
            meta["source_commit"] = "0"*40
            mismatch = await call("compare_skills_manifest", {"source_commit": commit, "manifest_json": json.dumps(meta)})
            assert not mismatch["manifest_match"]
            spec = {"project":"fixture", "forge_commit":commit, "target_commit":None,
                    "entrypoint":"blueprint.json", "context":["blueprint.json"],
                    "next_actions":["review"], "blockers":[]}
            manifest = snapshot(ROOT / "examples/portable-candidate", spec)
            args = {"source_commit":commit, "manifest_json":json.dumps(manifest),
                    "observed_json":json.dumps(manifest["sha256"])}
            verified = await call("verify_handoff", args)
            assert verified["result"]["context_check"] == "match" and not verified["project_files_observed"]
            args["observed_json"] = json.dumps({"blueprint.json":"0"*64})
            graph = {"records":[{"id":"R1","kind":"requirement","files":["blueprint.json"],"depends_on":[]}]}
            affected = await call("check_change_impact", {**args, "graph_json":json.dumps(graph)})
            assert affected["result"]["direct"] == ["R1"]
            for candidate_json, mode in [('{"x":1,"x":2}', "new_proposal"), ("{}", "compare_baseline")]:
                result = await session.call_tool("validate_blueprint", {"source_commit": commit, "candidate_json": candidate_json, "mode": mode})
                assert result.isError, result
            for pin, path in [(commit, "../secret"), ("0"*40, "START.md")]:
                result = await session.call_tool("read_resource", {"source_commit": pin, "path": path})
                assert result.isError, result
            print("MCP stdio integration passed: initialize, eleven tools, content, version and negative cases")


if __name__ == "__main__":
    asyncio.run(main())
