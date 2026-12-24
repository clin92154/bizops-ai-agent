import asyncio
import os
from contextlib import asynccontextmanager

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from .contracts import Result, delegate


@asynccontextmanager
async def session(token):
    url = os.getenv("MCP_URL", "http://mcp:8000/mcp")
    async with httpx.AsyncClient(headers={"Authorization": "Bearer " + token}, trust_env=False, timeout=3) as http:
        async with streamable_http_client(url, http_client=http) as (read, write, _):
            async with ClientSession(read, write) as client:
                await client.initialize()
                yield client


async def invoke(uid, body, kind, timeout=4):
    try:
        async with asyncio.timeout(timeout):
            async with session(delegate(uid, body.store_id, kind)) as client:
                fields = {"store_id", "start", "end"} if kind == "sales" else {"store_id", "query"}
                response = await client.call_tool(
                    "get_sales" if kind == "sales" else "search_sop", body.model_dump(mode="json", include=fields)
                )
                if response.isError:
                    return Result(status="unavailable")
                result = Result.model_validate(response.structuredContent)
                if result.status != "ok":
                    return Result(status=result.status)
                row = result.sales
                if kind == "sales":
                    if (
                        not row
                        or result.passages
                        or (row.store_id, row.start, row.end) != (body.store_id, body.start, body.end)
                    ):
                        raise ValueError("Mismatched sales scope")
                elif row or not result.passages or any(p.store_id != body.store_id for p in result.passages):
                    raise ValueError("Mismatched SOP scope")
                return result
    except TimeoutError:
        return Result(status="timeout")
    except Exception:
        return Result(status="unavailable")
