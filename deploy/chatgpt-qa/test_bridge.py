import tempfile
import unittest
from pathlib import Path
from bridge import Policy, AuthenticatedMcp


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "smoke.yaml"
        self.path.write_text("appId: test.fixture\n---\n- launchApp\n")
        self.policy = Policy("emulator-5554", self.root, ["smoke"], "/bin/sh", self.root)

    def test_approved(self):
        self.assertEqual(self.policy.arguments("run_test_flow", {"flow": "smoke"}),
                         {"device_id": "emulator-5554", "files": [str(self.path)]})

    def test_denied_inputs(self):
        for name, args in [
            ("run", {"yaml": "- runScript: evil.js"}),
            ("run_test_flow", {"flow": "../smoke"}),
            ("run_test_flow", {"flow": "smoke", "device_id": "other"}),
            ("run_test_flow", {"flow": "smoke", "env": {"SECRET": "x"}}),
            ("inspect_test_screen", {"device_id": "other"}),
        ]:
            with self.subTest(name=name, args=args), self.assertRaises(ValueError):
                self.policy.arguments(name, args)

    def test_changed_flow(self):
        self.path.write_text("changed")
        with self.assertRaises(ValueError):
            self.policy.arguments("run_test_flow", {"flow": "smoke"})

    def test_symlink(self):
        self.path.unlink()
        self.path.symlink_to("/etc/passwd")
        with self.assertRaises(ValueError):
            self.policy.arguments("run_test_flow", {"flow": "smoke"})

    def test_physical_device_denied(self):
        with self.assertRaises(ValueError):
            Policy("physical-serial", self.root, ["smoke"], "/bin/sh", self.root)


class AuthTests(unittest.IsolatedAsyncioTestCase):
    async def test_denied_request_never_reaches_mcp(self):
        async def app(*_):
            self.fail("Unauthenticated request reached server")
        messages = []
        async def send(event):
            messages.append(event)
        async def receive():
            self.fail("Unauthenticated body read")
        await AuthenticatedMcp(app, "a" * 64)(
            {"type": "http", "path": "/mcp", "method": "POST", "headers": []}, receive, send)
        self.assertEqual(messages[0]["status"], 401)


if __name__ == "__main__":
    unittest.main()
