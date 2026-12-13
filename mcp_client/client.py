
import os
import sys
from pathlib import Path
from contextlib import AsyncExitStack

from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def get_server_parameters(server_module: str):
    env = os.environ.copy()

    env["PYTHONPATH"] = (
        str(PROJECT_ROOT)
        + os.pathsep
        + env.get("PYTHONPATH", "")
    )

    return StdioServerParameters(
        command=sys.executable,
        args=["-m", server_module],
        env=env,
        cwd=str(PROJECT_ROOT)
    )


class MCPToolClient:

    def __init__(self):
        self.servers = {
            "sql": "mcp_servers.sql_server.server",
            "analytics": "mcp_servers.analytics.server"
        }

        self.sessions = {}
        self.exit_stack = None

    async def connect(self):
        if self.sessions:
            return

        self.exit_stack = AsyncExitStack()

        try:
            for server_name, server_module in self.servers.items():

                print(
                    f"Starting {server_name} MCP server...",
                    flush=True
                )

                parameters = get_server_parameters(server_module)

                read, write = await self.exit_stack.enter_async_context(
                    stdio_client(parameters)
                )

                session = await self.exit_stack.enter_async_context(
                    ClientSession(read, write)
                )

                await session.initialize()

                self.sessions[server_name] = session

                print(
                    f"{server_name} MCP connected.",
                    flush=True
                )

        except Exception:
            await self.disconnect()
            raise

    async def disconnect(self):
        if self.exit_stack is not None:
            await self.exit_stack.aclose()

        self.exit_stack = None
        self.sessions.clear()

        print("All MCP connections closed.", flush=True)

    async def call_server(
        self,
        server_name: str,
        action: str,
        arguments=None
    ):
        if server_name not in self.sessions:
            raise RuntimeError(
                f"{server_name} MCP server is not connected."
            )

        session = self.sessions[server_name]

        if action == "list_tools":

            result = await session.list_tools()

            return [
                {
                    "name": tool.name,
                    "description": tool.description or "",
                    "inputSchema": tool.inputSchema
                }
                for tool in result.tools
            ]

        if action == "call_tool":

            arguments = arguments or {}

            tool_name = arguments["tool_name"]
            tool_arguments = arguments.get("arguments", {})

            result = await session.call_tool(
                tool_name,
                arguments=tool_arguments
            )

            if result.isError:
                error_text = "\n".join(
                    getattr(item, "text", "")
                    for item in result.content
                )

                raise RuntimeError(
                    f"MCP tool '{tool_name}' failed: {error_text}"
                )

            return [
                {
                    "type": item.type,
                    "text": getattr(item, "text", "")
                }
                for item in result.content
            ]

        raise ValueError("Unsupported MCP action.")

    async def discover_all_tools(self):
        discovered = {}

        for server_name in self.sessions:
            discovered[server_name] = await self.call_server(
                server_name,
                "list_tools"
            )

        return discovered

    async def execute_tool(
        self,
        server_name: str,
        tool_name: str,
        arguments=None
    ):
        return await self.call_server(
            server_name,
            "call_tool",
            {
                "tool_name": tool_name,
                "arguments": arguments or {}
            }
        )

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        await self.disconnect()
