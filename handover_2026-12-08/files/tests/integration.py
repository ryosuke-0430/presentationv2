"""Default uses running TCP endpoints. --asgi executes the same assertions in-process."""
import argparse
import asyncio
import base64
from contextlib import AsyncExitStack
import hashlib
import json
from uuid import uuid4
import httpx
from shared.backend.mcp_client import URI, unpack

async def run(apps, port, query, expected, ids, detail_text, branch=None):
    transport = httpx.ASGITransport(app=apps[port]) if apps else None
    async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", transport=transport, timeout=30, trust_env=False) as client:
        health = await client.get("/health")
        health.raise_for_status()
        thread, run_id = str(uuid4()), str(uuid4())
        body = {"threadId":thread, "runId":run_id, "state":{}, "messages":[{"id":str(uuid4()), "role":"user", "content":query}], "tools":[], "context":[], "forwardedProps":{}}
        r = await client.post("/api/chat",json=body)
        r.raise_for_status()
        assert r.headers["content-type"].startswith("text/event-stream")
        events = [json.loads(line[5:]) for line in r.text.splitlines() if line.startswith("data:")]
        assert events[0]["type"]=="RUN_STARTED" and events[-1]["type"]=="RUN_FINISHED",events
        assert not any(e["type"]=="RUN_ERROR" for e in events),events
        assert [(e["threadId"],e["runId"]) for e in (events[0],events[-1])]==[(thread,run_id)]*2
        steps = ['search','review_purchase',branch] if branch else ['search','draft']
        assert [e['stepName'] for e in events if e['type']=='STEP_STARTED']==steps,events
        assert [e['stepName'] for e in events if e['type']=='STEP_FINISHED']==steps,events
        assert any(e.get('name')=='agent' for e in events)
        text = ''.join(e['delta'] for e in events if e['type']=='TEXT_MESSAGE_CONTENT')
        if branch:
            review = next(e['value'] for e in events if e.get('name')=='mcp_ui')
            assert review['uri']=='ui://purchase/review.html' and review['tool']=='review_purchase'
            structured=unpack(review['result'])
            assert structured['status']=={'approval_required':'required','normal_route':'not_required','hold_review':'hold'}[branch]
            r=await client.get('/api/ui',params={'uri':review['uri']});r.raise_for_status()
            content=r.json()['contents'][0]
            assert content['uri']==review['uri'] and content['mimeType']=='text/html;profile=mcp-app'
            assert 'id="verdict"' in content['text']
        assert expected in text, text
        outcome = events[-1].get("outcome")
        if branch=="approval_required":
            # MAF request_info -> AG-UI interrupt; the next run answers it with the AG-UI resume array.
            assert outcome["type"]=="interrupt" and len(outcome["interrupts"])==1, outcome
            interrupt = outcome["interrupts"][0]
            assert interrupt["reason"]=="ApprovalRequest" and interrupt["metadata"]["request"]["review"]["status"]=="required"
            resume = {**body, "runId":str(uuid4()), "parentRunId":run_id, "resume":[{"interruptId":interrupt["id"],"status":"resolved","payload":{"decision":"approved"}}]}
            r = await client.post("/api/chat",json=resume); r.raise_for_status()
            resumed = [json.loads(line[5:]) for line in r.text.splitlines() if line.startswith("data:")]
            assert resumed[0]["type"]=="RUN_STARTED" and resumed[-1]["type"]=="RUN_FINISHED" and not resumed[-1].get("outcome"), resumed
            assert not any(e["type"]=="RUN_ERROR" for e in resumed), resumed
            assert [e["stepName"] for e in resumed if e["type"]=="STEP_STARTED"]==["approved"], resumed
            assert "部門長が承認しました" in "".join(e["delta"] for e in resumed if e["type"]=="TEXT_MESSAGE_CONTENT")
            again = await client.post("/api/chat",json=resume)
            assert again.status_code==409, again.text
        else:
            assert not outcome, outcome
        p = next(e["value"] for e in events if e.get("name")=="mcp")
        docs = unpack(p["result"])["documents"]
        assert [d["id"] for d in docs]==ids
        assert p["uri"]==URI
        r = await client.get("/api/ui",params={"uri":URI});r.raise_for_status()
        content = r.json()["contents"][0]
        assert content["uri"]==URI and content["mimeType"]=="text/html;profile=mcp-app"
        digest = hashlib.sha256(content["text"].encode()).hexdigest()
        if ids:
            r = await client.post("/api/document",json={"document_id":ids[0]});r.raise_for_status()
            assert detail_text in unpack(r.json())["detail"]
            r = await client.post("/api/source",json={"document_id":ids[0]});r.raise_for_status()
            source = unpack(r.json())
            assert source["id"]==ids[0] and source["page"]==2 and source["quote"] and base64.b64decode(source["pdf_base64"]).startswith(b"%PDF-")
        print(json.dumps({"port":port,"query":query,"runId":run_id,"dataset":health.json()["dataset"],"documents":ids,"answer":text,"events":[e["type"] for e in events],"resourceSHA256":digest},ensure_ascii=False))
        return digest

async def main(asgi):
    async with AsyncExitStack() as stack:
        apps=None
        if asgi:
            from tests.asgi_transport import local_services
            apps,calls=await stack.enter_async_context(local_services())
        a=await run(apps,8001,"多要素認証の導入要件に対する回答案を作成してください。","CASE-001",["CASE-001","CASE-002"],"緊急用アカウント")
        b=await run(apps,8002,"15万円の業務用PCの購入申請を確認してください。","部門長承認が必要",["RULE-001","RULE-002"],"100000円", "approval_required")
        c=await run(apps,8002,"9万円のPC購入申請","金額条件による部門長承認は不要",["RULE-001","RULE-002"],"100000円", "normal_route")
        d=await run(apps,8002,"PC購入申請","保留",["RULE-001","RULE-002"],"100000円","hold_review")
        assert a==b==c==d
        if asgi:
            for method,arg in [("tools/list",None),("tools/call","search_documents"),("resources/read",URI),("tools/call","get_document"),("tools/call","get_document_source"),("tools/call","review_purchase"),("resources/read","ui://purchase/review.html")]:
                count = calls.count((method,arg))
                assert (count >= 4 if method == "tools/list" else count == (3 if arg in ("review_purchase","ui://purchase/review.html") else 4)),(method,calls)
            print("MCP wire methods",json.dumps(calls))
        print("PASS", "ASGI" if asgi else "TCP")
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--asgi", action="store_true")
    parser.add_argument("--pipe-wakeup", action="store_true", help="Windows socket-free test loop")
    args=parser.parse_args()
    if args.pipe_wakeup and args.asgi:
        from concurrent.futures import ThreadPoolExecutor
        from tests.windows_test_loop import PipeWakeupLoop
        with ThreadPoolExecutor(1) as pool:
            pool.submit(asyncio.run,main(True),loop_factory=PipeWakeupLoop).result()
    else:
        asyncio.run(main(args.asgi))


