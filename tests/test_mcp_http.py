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
