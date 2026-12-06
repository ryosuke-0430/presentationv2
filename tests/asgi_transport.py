"""Socket-free test transport, routed to each real MCP ASGI app."""
from contextlib import asynccontextmanager, AsyncExitStack
from unittest.mock import patch
from importlib.util import find_spec
import httpx
from mcp.client.streamable_http import streamable_http_client
from mcp_server.server import mcp
from shared.backend import mcp_client
from apps.app_a.main import app as app_a

@asynccontextmanager
async def local_services():
    calls=[]
    async def observe(request):
        import json
        if request.method=='POST':
            msg=json.loads(await request.aread())
            params=msg.get('params',{})
            calls.append((msg.get('method'),params.get('name') or params.get('uri')))
    async with AsyncExitStack() as stack:
        apps={8001:app_a}
        servers={9000:mcp}
        if find_spec('apps.app_b.main') is not None:
            from apps.app_b.main import app as app_b
            from apps.app_b.mcp_service import mcp as review_mcp
            apps[8002]=app_b
            servers[9001]=review_mcp
        clients={}
        for port, sdk in servers.items():
            server=sdk.streamable_http_app()
            await stack.enter_async_context(server.router.lifespan_context(server))
            clients[port]=await stack.enter_async_context(httpx.AsyncClient(transport=httpx.ASGITransport(app=server),event_hooks={'request':[observe]}))
        def connect(url):
            from urllib.parse import urlsplit
            return streamable_http_client(url,http_client=clients[urlsplit(url).port])
        with patch.object(mcp_client,'streamable_http_client',connect):
            yield apps,calls
