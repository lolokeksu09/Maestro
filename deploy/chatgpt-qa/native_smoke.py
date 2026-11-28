import asyncio
import os
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    async with stdio_client(StdioServerParameters(command=os.environ["QA_MAESTRO_BIN"],
                                                  args=["mcp", "--no-viewer"])) as (r, w):
        async with ClientSession(r, w) as session:
            await session.initialize()
            tools = {tool.name for tool in (await session.list_tools()).tools}
            assert {"list_devices", "inspect_screen", "take_screenshot", "run"} <= tools, tools
            print("MAESTRO_NATIVE_MCP_DISCOVERY_OK")

asyncio.run(main())
