import json, os, sys
from contextlib import asynccontextmanager
from datetime import timedelta
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from app import core

@asynccontextmanager
async def mcp_session():
    params = StdioServerParameters(command=sys.executable, args=["-m", "procurement_mcp.server"], cwd=str(core.ROOT),
                                   env={**os.environ, "PROCUREMENT_DB": str(core.db_path())})
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w, read_timeout_seconds=timedelta(seconds=20)) as s:
            await s.initialize()
            yield s

async def call(session, name, **args):
    res = await session.call_tool(name, args)
    if res.isError: raise RuntimeError(f"{name}: {res.content[0].text}")
    return res.structuredContent or json.loads(res.content[0].text)
