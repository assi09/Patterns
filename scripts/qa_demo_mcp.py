"""Read the README's synthetic weekly report through the local MCP HTTP server."""

import asyncio
import json
import os
from getpass import getpass

import httpx2
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def read_tool(session: ClientSession, name: str, args: dict) -> dict:
    result = await session.call_tool(name, args)
    if result.is_error:
        raise ValueError(f"{name} was refused. Check the local supervisor token.")
    return json.loads(result.content[0].text)


async def check(token: str) -> None:
    async with (
        httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {token}"}, trust_env=False, timeout=30
        ) as http,
        streamable_http_client("http://localhost:8000/mcp/", http_client=http) as streams,
        ClientSession(streams[0], streams[1]) as session,
    ):
        await session.initialize()
        tools = {tool.name for tool in (await session.list_tools()).tools}
        if not {"who_am_i", "team_overview"} <= tools:
            raise ValueError("The local server did not advertise both required tools.")
        identity = await read_tool(session, "who_am_i", {})
        if identity["role"] != "supervisor":
            raise ValueError("Use a token from the README's local supervisor account.")
        teams = [t for t in identity["teams"] if t["name"] == "Demo team (synthetic data)"]
        if len(teams) != 1:
            raise ValueError("Expected one team named 'Demo team (synthetic data)'.")
        overview = await read_tool(session, "team_overview", {"team_id": teams[0]["team_id"]})
        report = overview.get("weekly_report")
        if not report or report["status"] != "ready" or not report["figures"]:
            raise ValueError("Expected a ready weekly report. Run the README's weekly command.")
        print(f"PASS: supervisor read the ready weekly report for {report['week_start']} via MCP.")


if __name__ == "__main__":
    local_token = os.environ.get("PATTERNS_LOCAL_TEST_TOKEN") or getpass(
        "Local supervisor MCP token (hidden): "
    )
    asyncio.run(check(local_token.strip()))
