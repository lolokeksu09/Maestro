"""Single-owner remote QA adapter for the actual Maestro CLI MCP server."""
import asyncio
import hashlib
import hmac
import json
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.types import CallToolResult, TextContent, Tool, ToolAnnotations

MAX_BODY = 32768
MAX_RESULT = 2_000_000
DEVICE = re.compile(r"emulator-[0-9]{4,6}")
FLOW = re.compile(r"[A-Za-z0-9_-]{1,64}")


def fail(message):
    return CallToolResult(isError=True, content=[TextContent(type="text", text=message)])


class Policy:
    def __init__(self, device, root, approved, executable, sdk_root):
        if not DEVICE.fullmatch(device):
            raise ValueError("A dedicated Android emulator serial is required")
        self.device = device
        self.root = Path(root).resolve(strict=True)
        self.executable = Path(executable).resolve(strict=True)
        self.sdk_root = Path(sdk_root).resolve(strict=True)
        self.flows = {}
        for name in approved:
            if not FLOW.fullmatch(name):
                raise ValueError("Invalid approved flow name")
            path = self.root / (name + ".yaml")
            if path.is_symlink() or not path.is_file() or path.resolve().parent != self.root:
                raise ValueError("Invalid approved flow")
            self.flows[name] = hashlib.sha256(path.read_bytes()).digest()
        if not self.flows:
            raise ValueError("At least one reviewed flow is required")

    def arguments(self, name, args):
        if name in ("list_test_flows", "inspect_test_screen", "capture_test_screen"):
            if args:
                raise ValueError("Unexpected arguments")
            return {"device_id": self.device}
        if name != "run_test_flow" or set(args) != {"flow"}:
            raise ValueError("Unknown tool or unexpected arguments")
        flow = args["flow"]
        if not isinstance(flow, str) or flow not in self.flows:
            raise ValueError("Flow is not approved")
        path = self.root / (flow + ".yaml")
        if (path.is_symlink() or not path.is_file() or path.resolve().parent != self.root
                or hashlib.sha256(path.read_bytes()).digest() != self.flows[flow]):
            raise ValueError("Approved flow changed; review and restart")
        return {"device_id": self.device, "files": [str(path)]}


def build_server(policy, native_call):
    server = Server("maestro-remote-qa")
    busy = asyncio.Lock()
    definitions = {
        "list_test_flows": ("List the owner-approved test flow names", True),
        "inspect_test_screen": ("Inspect the dedicated test emulator screen", True),
        "capture_test_screen": ("Capture the dedicated test emulator screenshot", True),
        "run_test_flow": ("Execute one owner-reviewed flow on the dedicated test emulator", False),
    }

    @server.list_tools()
    async def list_tools():
        return [
            Tool(name=name, description=desc,
                 inputSchema={"type": "object", "additionalProperties": False,
                              "properties": {"flow": {"type": "string", "enum": sorted(policy.flows)}}
                              if name == "run_test_flow" else {},
                              "required": ["flow"] if name == "run_test_flow" else []},
                 annotations=ToolAnnotations(readOnlyHint=readonly, destructiveHint=not readonly))
            for name, (desc, readonly) in definitions.items()
        ]

    @server.call_tool()
    async def call_tool(name, arguments):
        try:
            args = policy.arguments(name, arguments or {})
        except (ValueError, OSError):
            return fail("Request denied by QA policy")
        if name == "list_test_flows":
            return CallToolResult(content=[TextContent(type="text", text=json.dumps(sorted(policy.flows)))])
        if busy.locked():
            return fail("A test is already running")
        async with busy:
            try:
                with anyio.fail_after(120):
                    result = await native_call(name, args)
                if len(result.model_dump_json().encode()) > MAX_RESULT:
                    return fail("Maestro result exceeds output limit")
                return result
            except Exception:
                return fail("Maestro failed, timed out, or the dedicated emulator is unavailable")

    return server


async def call_maestro(policy, name, args):
    # The service must be a dedicated OS user/VM with no other adb devices,
    # no production credentials and an operator-owned read-only flow workspace.
    params = StdioServerParameters(
        command=str(policy.executable),
        args=["mcp", "--no-viewer", "--working-dir", str(policy.root)],
        cwd=policy.root,
        env={"ANDROID_HOME": str(policy.sdk_root), "ANDROID_SDK_ROOT": str(policy.sdk_root),
             "MAESTRO_CLI_NO_ANALYTICS": "1"},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            response = await session.call_tool("list_devices", {})
            if response.isError or not response.content:
                raise ValueError("Cannot enumerate devices")
            devices = json.loads(response.content[0].text)["devices"]
            if not any(d["device_id"] == policy.device and d["platform"] == "android"
                       and d["connected"] is True for d in devices):
                raise ValueError("Approved emulator is not connected")
            tool = {"inspect_test_screen": "inspect_screen",
                    "capture_test_screen": "take_screenshot",
                    "run_test_flow": "run"}[name]
            return await session.call_tool(tool, args)


class AuthenticatedMcp:
    def __init__(self, app, token):
        if not re.fullmatch(r"[0-9a-f]{64}", token):
            raise ValueError("Use a random 32-byte hexadecimal key")
        self.app = app
        self.expected = hashlib.sha256(("Bearer " + token).encode()).digest()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def reject(status):
            headers = [(b"content-type", b"application/json"), (b"cache-control", b"no-store")]
            if status == 401:
                headers.append((b"www-authenticate", b"Bearer"))
            await send({"type": "http.response.start", "status": status, "headers": headers})
            await send({"type": "http.response.body", "body": b'{"error":"Request rejected"}'})

        headers = dict(scope["headers"])
        if not hmac.compare_digest(hashlib.sha256(headers.get(b"authorization", b"")).digest(), self.expected):
            return await reject(401)
        if scope["path"] != "/mcp":
            return await reject(404)
        if headers.get(b"origin") not in (None, b"https://chatgpt.com"):
            return await reject(403)
        if scope["method"] != "POST":
            return await reject(405)
        body = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            body.extend(event.get("body", b""))
            if len(body) > MAX_BODY:
                return await reject(413)
            if not event.get("more_body", False):
                break
        delivered = False

        async def replay():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)


def create_app():
    from starlette.applications import Starlette
    from starlette.routing import Mount
    policy = Policy(os.environ["QA_DEVICE"], os.environ["QA_FLOW_ROOT"],
                    os.environ["QA_APPROVED_FLOWS"].split(","),
                    os.environ["QA_MAESTRO_BIN"], os.environ["ANDROID_HOME"])

    async def native(name, args):
        return await call_maestro(policy, name, args)

    manager = StreamableHTTPSessionManager(app=build_server(policy, native),
                                          stateless=True, json_response=True)

    @asynccontextmanager
    async def lifespan(_app):
        async with manager.run():
            yield

    app = Starlette(routes=[Mount("/", app=manager.handle_request)], lifespan=lifespan)
    return AuthenticatedMcp(app, os.environ["QA_MCP_TOKEN"])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(create_app(), host="127.0.0.1", port=18083, workers=1,
                access_log=False, limit_concurrency=8, timeout_keep_alive=5)
