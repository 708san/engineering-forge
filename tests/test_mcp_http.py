import unittest
from forge_mcp_http import token_value, GatewayGuard


class GatewayTests(unittest.TestCase):
    def test_token_policy(self):
        self.assertEqual(token_value("a"*32), b"a"*32)
        for value in (None, "", "a"*31, "a"*257, "a"*31+"\n", "a"*31+"あ"):
            with self.assertRaises(ValueError):
                token_value(value)

    def test_guard_is_local_only(self):
        guard = GatewayGuard(None, "a"*32, 8765)
        self.assertEqual(guard.hosts, {b"127.0.0.1:8765", b"localhost:8765"})


class GatewayBodyTests(unittest.IsolatedAsyncioTestCase):
    async def call_guard(self, messages, length=None, delay=0):
        import asyncio
        from unittest.mock import patch
        from forge_mcp_http import MAX_BODY
        responses = []
        received = []
        headers = [(b"host", b"localhost:8765"), (b"authorization", b"Bearer "+b"a"*32)]
        if length is not None:
            headers.append((b"content-length", str(length).encode()))
        async def app(scope, receive, send):
            received.append((await receive())["body"])
            await send({"type":"http.response.start","status":200,"headers":[]})
            await send({"type":"http.response.body","body":b"ok"})
        async def receive():
            if delay:
                await asyncio.sleep(delay)
            return messages.pop(0)
        async def send(message):
            responses.append(message)
        with patch("forge_mcp_http.BODY_TIMEOUT_SECONDS", 0.05 if delay else 10):
            await GatewayGuard(app, "a"*32, 8765)(
                {"type":"http","path":"/mcp","headers":headers},receive,send)
        return responses,received

    async def test_total_body_timeout(self):
        responses, received = await self.call_guard(
            [{"type":"http.request","body":b"x","more_body":True}]*10, delay=0.02)
        self.assertEqual(responses[0]["status"],408)
        self.assertEqual(received,[])

    async def test_declared_length_mismatch(self):
        responses, received = await self.call_guard(
            [{"type":"http.request","body":b"x"}],length=2)
        self.assertEqual(responses[0]["status"],400)
        self.assertEqual(received,[])

    async def test_chunked_oversize(self):
        from forge_mcp_http import MAX_BODY
        responses, received = await self.call_guard(
            [{"type":"http.request","body":b"x"*MAX_BODY,"more_body":True},
             {"type":"http.request","body":b"x"}])
        self.assertEqual(responses[0]["status"],413)
        self.assertEqual(received,[])

    async def test_valid_chunked_body(self):
        responses, received = await self.call_guard(
            [{"type":"http.request","body":b"a","more_body":True},
             {"type":"http.request","body":b"b"}],length=2)
        self.assertEqual(responses[0]["status"],200)
        self.assertEqual(received,[b"ab"])
        self.assertIn((b"cache-control",b"no-store"),responses[0]["headers"])
