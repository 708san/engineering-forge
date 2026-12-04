"""Private loopback HTTP adapter. Public hosting requires a separate approved gateway."""
import argparse
import asyncio
import hmac
import os
import re
from forge_catalog import PackageCatalog
from forge_mcp import make_server

MAX_BODY = 256 * 1024
BODY_TIMEOUT_SECONDS = 10
TOKEN_ENV = "FORGE_MCP_GATEWAY_TOKEN"


def token_value(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,256}", value):
        raise ValueError("gateway token must be 32-256 URL-safe ASCII characters")
    return value.encode("ascii")


class GatewayGuard:
    """Pure ASGI guard: auth, local Host/Origin, bounded request body, no tool authority."""
    def __init__(self, app, token, port):
        self.app = app
        self.expected = b"Bearer " + token_value(token)
        self.hosts = {f"127.0.0.1:{port}".encode(), f"localhost:{port}".encode()}
        self.origins = {b"http://" + h for h in self.hosts}

    async def reject(self, send, status):
        headers = [(b"content-type", b"text/plain"), (b"cache-control", b"no-store")]
        if status == 401:
            headers.append((b"www-authenticate", b'Bearer realm="engineering-forge-gateway"'))
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": b"request rejected"})

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        if scope["type"] != "http":
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
            return
        if scope.get("path") != "/mcp":
            return await self.reject(send, 404)
        headers = {}
        for name, value in scope.get("headers", []):
            headers.setdefault(name.lower(), []).append(value)
        if len(headers.get(b"host", [])) != 1 or headers[b"host"][0] not in self.hosts:
            return await self.reject(send, 421)
        origin = headers.get(b"origin", [])
        if origin and (len(origin) != 1 or origin[0] not in self.origins):
            return await self.reject(send, 403)
        auth = headers.get(b"authorization", [])
        if len(auth) != 1 or not hmac.compare_digest(auth[0], self.expected):
            return await self.reject(send, 401)
        length = headers.get(b"content-length", [])
        if length:
            if len(length) != 1 or not length[0].isdigit() or len(length[0]) > 10:
                return await self.reject(send, 400)
            if int(length[0]) > MAX_BODY:
                return await self.reject(send, 413)
        body = bytearray()
        # Bound total receive time, not merely each individual chunk.
        try:
            async with asyncio.timeout(BODY_TIMEOUT_SECONDS):
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    if message["type"] != "http.request":
                        return await self.reject(send, 400)
                    chunk = message.get("body", b"")
                    if len(chunk) > MAX_BODY - len(body):
                        return await self.reject(send, 413)
                    body.extend(chunk)
                    if not message.get("more_body", False):
                        break
        except TimeoutError:
            return await self.reject(send, 408)
        if length and int(length[0]) != len(body):
            return await self.reject(send, 400)
        delivered = False
        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()
        async def safe_send(message):
            if message["type"] == "http.response.start":
                message = dict(message)
                message["headers"] = [(k, v) for k, v in message.get("headers", [])
                                      if k.lower() != b"cache-control"] + [(b"cache-control", b"no-store")]
            await send(message)
        return await self.app(scope, replay, safe_send)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--sha256", required=True)
    p.add_argument("--port", type=int, default=8765)
    a = p.parse_args()
    if not 1024 <= a.port <= 65535:
        p.error("port must be 1024-65535")
    try:
        token = os.environ.get(TOKEN_ENV)
        token_value(token)
    except ValueError as exc:
        p.error(str(exc))
    catalog = PackageCatalog(a.package, a.commit, a.sha256)
    server = make_server(catalog, checks_available=False, transport="streamable-http", port=a.port)
    app = GatewayGuard(server.streamable_http_app(), token, a.port)
    import uvicorn
    # No public bind, trusted forwarding headers, request/access logs or automatic updates.
    uvicorn.run(app, host="127.0.0.1", port=a.port, proxy_headers=False,
                access_log=False, timeout_keep_alive=5, limit_concurrency=32)


if __name__ == "__main__":
    main()
