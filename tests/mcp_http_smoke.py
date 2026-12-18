"""Test a real loopback HTTP server from the minimal distribution, no public listener."""
import asyncio
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forge_release_candidate import build_candidate, runtime_entries, RUNTIME, PACKAGE


async def main():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        dest, runtime = root / "candidate", root / "runtime"
        runtime.mkdir()
        meta = build_candidate(ROOT, "HEAD", dest)
        pin = meta["source_commit"]
        for path, data in runtime_entries((dest / RUNTIME).read_bytes(), pin).items():
            (runtime / path).write_bytes(data)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}/mcp"
        token = secrets.token_urlsafe(32)
        args = [sys.executable, "-E", "-s", "-B", str(runtime / "forge_mcp_http.py"),
                "--package", str(dest / PACKAGE), "--commit", pin, "--sha256",
                meta["files"][PACKAGE], "--port", str(port)]
        env = {**os.environ, "FORGE_MCP_GATEWAY_TOKEN": token}
        proc = subprocess.Popen(args, cwd=runtime, env=env)
        try:
            async with httpx.AsyncClient(trust_env=False, timeout=5) as client:
                for _ in range(100):
                    if proc.poll() is not None:
                        raise RuntimeError("HTTP server exited")
                    try:
                        response = await client.post(url, content=b"{}")
                        break
                    except httpx.ConnectError:
                        await asyncio.sleep(0.1)
                else:
                    raise RuntimeError("HTTP server not ready")
                assert response.status_code == 401, response.status_code
                assert (await client.post(url, headers={"Authorization":"Bearer wrong"}, content=b"{}")).status_code == 401
                auth = {"Authorization":"Bearer " + token}
                assert (await client.post(url, headers={**auth, "Origin":"https://evil.invalid"}, content=b"{}")).status_code == 403
                assert (await client.post(url, headers={**auth, "Host":"evil.invalid"}, content=b"{}")).status_code == 421
                assert (await client.post(url, headers=auth, content=b"x"*(256*1024+1))).status_code == 413
            async with streamablehttp_client(url, headers=auth) as (read, write, _):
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
                    assert v["source_commit"] == pin
                    caps = await call("get_capabilities", {})
                    assert caps["transport"] == "streamable-http" and caps["inbound_http"]
                    assert not caps["project_read"] and not caps["project_write"] and not caps["validation_tools"]
                    start = await call("get_start", {"source_commit":pin})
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
                    for p, path in [("0"*40,"START.md"),(pin,"../secret")]:
                        result = await session.call_tool("read_resource", {"source_commit":p,"path":path})
                        assert result.isError
            print("Private HTTP MCP passed: seven tools, pin, unauthorized/origin/host/size rejection")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__ == "__main__":
    asyncio.run(main())
