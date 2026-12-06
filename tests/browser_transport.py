"""Relay browser requests to real ASGI apps in socket-restricted tests only."""
import asyncio
import json
import sys
from urllib.parse import urlsplit
import httpx
from tests.asgi_transport import local_services

async def serve():
    async with local_services() as (apps, _):
        print(json.dumps({"ready":True}), flush=True)
        for line in sys.stdin:
            req=json.loads(line)
            try:
                port=urlsplit(req["url"]).port
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=apps[port])) as client:
                    response=await client.request(req["method"], req["url"],content=req["body"].encode(),headers=req["headers"])
                    reply={"status":response.status_code, "headers":dict(response.headers), "body":response.text}
            except Exception as exc:
                reply={"error":repr(exc)}
            print(json.dumps(reply,ensure_ascii=True),flush=True)

if __name__=="__main__":
    if sys.platform=="win32" and "--pipe-wakeup" in sys.argv:
        from concurrent.futures import ThreadPoolExecutor
        from tests.windows_test_loop import PipeWakeupLoop
        with ThreadPoolExecutor(1) as executor:
            executor.submit(asyncio.run,serve(),loop_factory=PipeWakeupLoop).result()
    else:
        asyncio.run(serve())

