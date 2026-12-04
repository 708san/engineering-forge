"""Actual simultaneous isolated stdio servers from two distinct staged commits."""
import asyncio
from contextlib import AsyncExitStack
import json
from pathlib import Path
import sys
import tempfile
import tomllib

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forge_distribution_store import stage, launch_config, codex_toml
from test_distribution_store import two_candidates


async def main():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        a, b = two_candidates(root)
        store, empty = root / "store", root / "empty"
        store.mkdir()
        empty.mkdir()
        async with AsyncExitStack() as stack:
            sessions = []
            for name, meta in [("a", a), ("b", b)]:
                commit, digest = meta["source_commit"], meta["manifest_sha256"]
                stage(store, root / ("candidate-" + name), commit, digest)
                config = launch_config(store, commit, digest, sys.executable)
                conf = next(iter(tomllib.loads(codex_toml(config, commit))["mcp_servers"].values()))
                params = StdioServerParameters(command=conf["command"], args=conf["args"],
                    cwd=conf["cwd"], env={"PATH": str(empty)})
                read, write = await stack.enter_async_context(stdio_client(params))
                session = await stack.enter_async_context(ClientSession(read, write))
                await session.initialize()
                sessions.append((session, commit))
            for i, (session, commit) in enumerate(sessions):
                v = await session.call_tool("get_version", {})
                assert not v.isError, v
                version = v.structuredContent or json.loads(v.content[0].text)
                assert version["source_commit"] == commit
                data = await session.call_tool("get_start", {"source_commit":commit})
                assert not data.isError
                start = data.structuredContent or json.loads(data.content[0].text)
                assert ("Synthetic second version." in start["content"]) == (i == 1)
                other = await session.call_tool("get_start", {"source_commit":sessions[1-i][1]})
                assert other.isError
            print("Parallel staged MCP versions passed: two distinct pins, generated config, cross-version rejection")


if __name__ == "__main__":
    asyncio.run(main())
