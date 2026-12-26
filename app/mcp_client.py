"""Official MCP stdio client helper connecting the LangGraph agent to `app.mcp_server`."""

from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT_DIR = Path(__file__).resolve().parent.parent


def _server_params() -> StdioServerParameters:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT_DIR)
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server"],
        env=env,
        cwd=str(ROOT_DIR),
    )


async def list_mcp_tools() -> list[dict[str, Any]]:
    """Query the Postgres MCP server for its registered tool schemas."""
    async with stdio_client(_server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.list_tools()
            return [
                {
                    "name": tool.name,
                    "description": tool.description or "",
                    "inputSchema": (
                        getattr(tool, "input_schema", None)
                        or getattr(tool, "inputSchema", None)
                        or {"type": "object", "properties": {}}
                    ),
                }
                for tool in result.tools
            ]


async def call_mcp_tool(name: str, arguments: dict[str, Any]) -> str:
    """Invoke a tool on the Postgres MCP server over JSON-RPC stdio."""
    async with stdio_client(_server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(name, arguments=arguments)
            chunks: list[str] = []
            for item in result.content:
                text = getattr(item, "text", None)
                if text is not None:
                    chunks.append(text)
            return "\n".join(chunks) if chunks else "{}"
