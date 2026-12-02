"""A cancelled `async with client` still stops the client's session.

Client.__aexit__ takes the session lock before it signals the session task to stop. In a cancelled task that lock
wait is cancelled first unless the exit is shielded, and the session task then runs until the process exits.
"""

from __future__ import annotations

import asyncio

import anyio
import pytest

from fastmcp import Client, Context, FastMCP
from fastmcp.client.transports import FastMCPTransport
from fastmcp.server.proxy import FastMCPProxy, ProxyClient


def _backend() -> FastMCP:
    server = FastMCP(name="backend")

    @server.tool
    async def wait(seconds: float, ctx: Context) -> str:
        await asyncio.sleep(seconds)
        return ctx.session_id

    return server


@pytest.mark.parametrize("fresh", [True, False], ids=["client per call", "shared client"])
async def test_cancelled_proxy_calls_leave_no_backend_session_running(fresh: bool):
    base = ProxyClient(transport=FastMCPTransport(_backend()))
    handed_out: list[Client] = []

    def factory() -> Client:
        client = base.new() if fresh else base
        handed_out.append(client)
        return client

    proxy = FastMCPProxy(client_factory=factory, name="proxy")
    async with Client(proxy) as client:
        for _ in range(3):
            with anyio.move_on_after(0.2):
                await client.call_tool("wait", {"seconds": 5})
    assert handed_out
    assert [c for c in handed_out if c.is_connected()] == []
