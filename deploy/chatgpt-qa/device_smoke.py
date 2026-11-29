"""Exercise the real remote adapter against the disposable CI Android emulator."""

import asyncio
import base64
import json
import os
import sys
from contextlib import suppress
from datetime import timedelta
from pathlib import Path
from secrets import token_hex

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import ImageContent, TextContent

ENDPOINT = "http://127.0.0.1:18083/mcp"
FLOW = "double_tap"
AFTER_TAP = "Double tapped!"


def tool_json(result):
    assert not result.isError, result.content
    assert len(result.content) == 1 and isinstance(result.content[0], TextContent)
    return json.loads(result.content[0].text)


async def wait_for_bridge(process, client):
    for _ in range(50):
        assert process.returncode is None, "Maestro bridge exited during startup"
        try:
            response = await client.post(ENDPOINT, headers={"Authorization": "Bearer invalid"})
        except httpx.ConnectError:
            await asyncio.sleep(0.1)
            continue
        assert response.status_code == 401, response.status_code
        return
    raise AssertionError("Maestro bridge failed to start")


async def verify(client):
    async with streamable_http_client(ENDPOINT, http_client=client) as (read, write, _):
        async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=130)) as session:
            await session.initialize()
            names = {tool.name for tool in (await session.list_tools()).tools}
            assert names == {"list_test_flows", "inspect_test_screen", "capture_test_screen", "run_test_flow"}
            assert tool_json(await session.call_tool("list_test_flows", {})) == [FLOW]

            denied = await session.call_tool("run_test_flow", {"flow": "unapproved"})
            assert denied.isError, denied.content

            for _ in range(5):
                before = tool_json(await session.call_tool("inspect_test_screen", {}))
                assert {"ui_schema", "elements"} <= before.keys(), before.keys()
                if "Flutter Demo Home Page" in json.dumps(before):
                    break
                await asyncio.sleep(1)
            else:
                raise AssertionError("Maestro demo app home screen did not appear")
            assert AFTER_TAP not in json.dumps(before)

            outcome = tool_json(await session.call_tool("run_test_flow", {"flow": FLOW}))
            assert outcome["success"] is True, outcome
            assert outcome["device_id"] == os.environ["QA_DEVICE"], outcome
            assert outcome["total_flows"] == 1 and outcome["total_commands_executed"] >= 4, outcome

            after = tool_json(await session.call_tool("inspect_test_screen", {}))
            assert AFTER_TAP in json.dumps(after)

            capture = await session.call_tool("capture_test_screen", {})
            assert not capture.isError and len(capture.content) == 1
            image = capture.content[0]
            assert isinstance(image, ImageContent) and image.mimeType == "image/jpeg"
            payload = base64.b64decode(image.data, validate=True)
            assert len(payload) > 512 and payload.startswith(b"\xff\xd8") and payload.endswith(b"\xff\xd9")
    print("MAESTRO_ANDROID_HTTP_SMOKE_OK")


async def main():
    token = token_hex(32)
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        str(Path(__file__).with_name("bridge.py")),
        env={**os.environ, "QA_MCP_TOKEN": token},
    )
    try:
        async with httpx.AsyncClient(
            headers={"Authorization": "Bearer " + token},
            timeout=httpx.Timeout(135, connect=2),
            trust_env=False,
        ) as client:
            await wait_for_bridge(process, client)
            await verify(client)
    finally:
        if process.returncode is None:
            with suppress(ProcessLookupError):
                process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=10)
            except TimeoutError:
                with suppress(ProcessLookupError):
                    process.kill()
                await process.wait()


if __name__ == "__main__":
    asyncio.run(main())
