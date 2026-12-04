"""Launch the local integrated plugin using its declared command and substituted root."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import zipfile
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forge_release_candidate import build_candidate, check_candidate, INTEGRATED
from forge_sources import PREFIX


async def main():
    with tempfile.TemporaryDirectory() as d:
        dest, plugin = Path(d) / "candidate", Path(d) / "plugin"
        meta = build_candidate(ROOT, "HEAD", dest)
        pin = meta["source_commit"]
        check_candidate(dest, pin, meta["manifest_sha256"])
        plugin.mkdir()
        with zipfile.ZipFile(dest / INTEGRATED) as z:
            for name in z.namelist():
                p = plugin / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(z.read(name))
        cfg = json.loads((plugin / "mcp.json").read_text())["mcpServers"]["engineering_forge"]
        def sub(s):
            return s.replace("${PLUGIN_ROOT}", str(plugin))
        params = StdioServerParameters(command=cfg["command"],
            args=[sub(s) for s in cfg["args"]], cwd=sub(cfg["cwd"]),
            env={"PATH": str(Path(sys.executable).parent)})
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                names = {t.name for t in (await session.list_tools()).tools}
                assert len(names) == 7 and "read_resource" in names
                async def call(name, args):
                    r = await session.call_tool(name, args)
                    assert not r.isError, r
                    return r.structuredContent or json.loads(r.content[0].text)
                v = await call("get_version", {})
                assert v["source_commit"] == pin
                data = await call("read_resource", {"source_commit":pin,"path":"bootstrap/operational-cycle.md"})
                assert data["content"].encode() == (plugin / PREFIX / "references/bootstrap/operational-cycle.md").read_bytes()
                manifest = (plugin / PREFIX / "references/SOURCE.json").read_text()
                match = await call("compare_skills_manifest", {"source_commit":pin,"manifest_json":manifest})
                assert match["manifest_match"]
                print("Integrated plugin config launch passed: pinned MCP, identical Skill guidance, manifest match")


if __name__ == "__main__":
    asyncio.run(main())
