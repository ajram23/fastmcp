"""ProxyTool asks its client factory for a client on every call (upstream v3.0.0).

A factory returning a fresh client gives overlapping calls separate backend
sessions; one returning a shared client keeps them on one session.
"""

from __future__ import annotations

import asyncio

from fastmcp import Client, Context, FastMCP
from fastmcp.client.transports import FastMCPTransport
from fastmcp.server.proxy import FastMCPProxy, ProxyClient


def _backend() -> FastMCP:
    server = FastMCP(name="backend")

    @server.tool
    async def session_after(seconds: float, ctx: Context) -> str:
        await asyncio.sleep(seconds)
        return ctx.session_id

    return server


async def _overlapping_session_ids(fresh: bool) -> set[str]:
    base = ProxyClient(transport=FastMCPTransport(_backend()))
    proxy = FastMCPProxy(
        client_factory=base.new if fresh else (lambda: base), name="proxy"
    )
    async with Client(proxy) as client:

        async def call(delay: float, seconds: float) -> str:
            await asyncio.sleep(delay)
            result = await client.call_tool("session_after", {"seconds": seconds})
            return result.data

        return set(await asyncio.gather(call(0, 1), call(0.2, 0)))


async def test_fresh_client_factory_gives_overlapping_calls_separate_sessions() -> None:
    assert len(await _overlapping_session_ids(fresh=True)) == 2


async def test_shared_client_factory_keeps_overlapping_calls_on_one_session() -> None:
    assert len(await _overlapping_session_ids(fresh=False)) == 1
