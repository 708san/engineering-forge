"""Real MCP process from the minimal runtime archive outside the source checkout."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forge_release_candidate import build_candidate, check_candidate, runtime_entries, RUNTIME, PACKAGE


async def main():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        dest, runtime, empty = root / "candidate", root / "runtime", root / "empty-path"
        runtime.mkdir()
        empty.mkdir()
        meta = build_candidate(ROOT, "HEAD", dest)
        pin = meta["source_commit"]
        check_candidate(dest, pin, meta["manifest_sha256"])
        for path, data in runtime_entries((dest / RUNTIME).read_bytes(), pin).items():
            (runtime / path).write_bytes(data)
        params = StdioServerParameters(command=sys.executable,
            args=["-E", "-s", "-B", str(runtime / "forge_mcp_package.py"),
                  "--package", str(dest / PACKAGE), "--commit", pin,
                  "--sha256", meta["files"][PACKAGE]], cwd=str(runtime),
            env={"PATH": str(empty)})
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                names = {t.name for t in (await session.list_tools()).tools}
                assert names == {"get_version", "get_start", "list_resources", "read_resource",
                                 "search_knowledge", "compare_skills_manifest", "get_capabilities"}, names
                async def call(name, args):
                    result = await session.call_tool(name, args)
                    assert not result.isError, result
                    return result.structuredContent or json.loads(result.content[0].text)
                v = await call("get_version", {})
                assert v["source_commit"] == pin and v["delivery"] == "verified_package_snapshot"
                caps = await call("get_capabilities", {})
                assert not caps["project_read"] and not caps["project_write"] and not caps["validation_tools"]
                start = await call("get_start", {"source_commit": pin})
                assert "Engineering Forge" in start["content"]
                assert "bootstrap/operational-cycle.md" in start["content"]
                operational = await call("read_resource", {"source_commit": pin, "path":"bootstrap/operational-cycle.md"})
                assert operational["content"].encode("utf-8") == (ROOT / "bootstrap/operational-cycle.md").read_bytes()
                catalog = await call("list_resources", {"source_commit": pin})
                assert any(r["path"] == "bootstrap/operational-cycle.md" and r["core"] and r["sha256"] == operational["sha256"] for r in catalog["references"])
                print("Common operational guidance verified through MCP protocol")
                assert "bootstrap/adaptive-operations.md" in start["content"]
                adaptive = await call("read_resource", {"source_commit": pin, "path":"bootstrap/adaptive-operations.md"})
                assert adaptive["content"].encode("utf-8") == (ROOT / "bootstrap/adaptive-operations.md").read_bytes()
                assert any(r["path"] == "bootstrap/adaptive-operations.md" and r["core"] and r["sha256"] == adaptive["sha256"] for r in catalog["references"])
                print("Adaptive operations guidance verified through MCP protocol")
                assert "bootstrap/target-quality.md" in start["content"]
                quality = await call("read_resource", {"source_commit": pin, "path":"bootstrap/target-quality.md"})
                assert quality["content"].encode("utf-8") == (ROOT / "bootstrap/target-quality.md").read_bytes()
                assert any(r["path"] == "bootstrap/target-quality.md" and r["core"] and r["sha256"] == quality["sha256"] for r in catalog["references"])
                print("Target quality guidance verified through MCP protocol")
                assert "bootstrap/activation.md" in start["content"]
                activation = await call("read_resource", {"source_commit": pin, "path":"bootstrap/activation.md"})
                assert activation["content"].encode("utf-8") == (ROOT / "bootstrap/activation.md").read_bytes()
                assert any(r["path"] == "bootstrap/activation.md" and r["core"] and r["sha256"] == activation["sha256"] for r in catalog["references"])
                print("Activation guidance verified through MCP protocol")
                assert "bootstrap/design-assurance.md" in start["content"]
                assurance = await call("read_resource", {"source_commit": pin, "path":"bootstrap/design-assurance.md"})
                assert assurance["content"].encode("utf-8") == (ROOT / "bootstrap/design-assurance.md").read_bytes()
                assert any(r["path"] == "bootstrap/design-assurance.md" and r["core"] and r["sha256"] == assurance["sha256"] for r in catalog["references"])
                print("Design assurance guidance verified through MCP protocol")
                for required in ("bootstrap/project-foundation.md", "knowledge/practical-engineering.md"):
                    assert required in start["content"]
                    guidance = await call("read_resource", {"source_commit": pin, "path":required})
                    assert guidance["content"].encode("utf-8") == (ROOT / required).read_bytes()
                    assert any(r["path"] == required and r["core"] and r["sha256"] == guidance["sha256"] for r in catalog["references"])
                print("Project foundation and practical engineering guidance verified through MCP protocol")
                bad = await session.call_tool("read_resource", {"source_commit": pin, "path": "../secret"})
                assert bad.isError
                print("Isolated package-only MCP passed: no checkout, no Git in PATH, seven read-only tools")


if __name__ == "__main__":
    asyncio.run(main())
