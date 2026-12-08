"""Thin AG-UI adapter for a real MAF Workflow; no simulated transport."""
import asyncio
import dataclasses
from uuid import uuid4
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from ag_ui.core import (RunAgentInput, EventType, RunStartedEvent, RunFinishedEvent, RunErrorEvent,
    StepStartedEvent, StepFinishedEvent, TextMessageStartEvent, TextMessageContentEvent,
    TextMessageEndEvent, CustomEvent)
from ag_ui.core.events import RunFinishedInterruptOutcome
from ag_ui.core.types import Interrupt
from ag_ui.encoder import EventEncoder
from agent_framework import InMemoryCheckpointStorage, WorkflowRunState
from .workflow import build_workflow
from .mcp_client import resource, document, URI, URL

class DocumentRequest(BaseModel):
    document_id: str


def create_app(config, workflow_factory=build_workflow, extra_resources=None):
    resources = {URI: URL, **(extra_resources or {})}
    # Pause/resume: MAF request_info <-> AG-UI interrupt. A paused run is kept as a
    # MAF checkpoint (in memory; lost on restart) and resumed by the next request.
    storage, pending = InMemoryCheckpointStorage(), {}
    app = FastAPI(title=config.title)
    app.add_middleware(CORSMiddleware,allow_origins=['http://127.0.0.1:5173','http://127.0.0.1:5174'],allow_methods=['GET','POST'],allow_headers=['*'])

    @app.get('/health')
    async def health():
        return {'title':config.title,'dataset':config.dataset,'model':'stub'}

    @app.get('/api/ui')
    async def ui(uri: str):
        if uri not in resources: raise HTTPException(400,'unknown resource')
        return await resource(uri, resources[uri])

    @app.post('/api/document')
    async def get_doc(req: DocumentRequest):
        return await document(config.dataset,req.document_id)

    @app.post('/api/source')
    async def get_source(req: DocumentRequest):
        return await document(config.dataset,req.document_id,'get_document_source')

    @app.post('/api/chat')
    async def chat(req: RunAgentInput):
        resume = req.resume[0] if req.resume else None
        if resume:
            if resume.interrupt_id not in pending or resume.status!='resolved':
                raise HTTPException(409,'unknown or cancelled interrupt')
            checkpoint_id, paused_name = pending.pop(resume.interrupt_id)
            start = lambda wf: wf.run(checkpoint_id=checkpoint_id,checkpoint_storage=storage,responses={resume.interrupt_id:resume.payload})
        else:
            user = next((m for m in reversed(req.messages) if m.role=='user'),None)
            raw = user.content if user else None
            query = raw if isinstance(raw,str) else ' '.join(str(c.get('text','') if isinstance(c,dict) else getattr(c,'text','')) for c in raw) if isinstance(raw,list) else ''
            if not query.strip():
                raise HTTPException(400,'text input required')
            start, paused_name = (lambda wf: wf.run(query,checkpoint_storage=storage)), None
        encoder = EventEncoder()
        ids = {'thread_id':req.thread_id,'run_id':req.run_id}
        queue = asyncio.Queue()
        async def emit(kind,payload):
            if kind=='start': event=StepStartedEvent(type=EventType.STEP_STARTED,step_name=payload)
            elif kind=='finish': event=StepFinishedEvent(type=EventType.STEP_FINISHED,step_name=payload)
            else: event=CustomEvent(type=EventType.CUSTOM,name=kind,value=payload)
            await queue.put(event)
        async def run():
            try:
                workflow = workflow_factory(config,emit)
                result = await start(workflow)
                outputs = result.get_outputs()
                if not outputs or not isinstance(outputs[-1],str):
                    raise RuntimeError('Workflow produced no text')
                msg = str(uuid4())
                await queue.put(TextMessageStartEvent(type=EventType.TEXT_MESSAGE_START,message_id=msg,role='assistant'))
                text=outputs[-1]
                await queue.put(TextMessageContentEvent(type=EventType.TEXT_MESSAGE_CONTENT,message_id=msg,delta=text))
                await queue.put(TextMessageEndEvent(type=EventType.TEXT_MESSAGE_END,message_id=msg))
                outcome = None
                if result.get_final_state()==WorkflowRunState.IDLE_WITH_PENDING_REQUESTS:
                    checkpoint = await storage.get_latest(workflow_name=workflow.name)
                    interrupts = []
                    for request in result.get_request_info_events():
                        pending[request.request_id] = (checkpoint.checkpoint_id, workflow.name)
                        data = dataclasses.asdict(request.data) if dataclasses.is_dataclass(request.data) else request.data
                        interrupts.append(Interrupt(id=request.request_id,reason=type(request.data).__name__,metadata={'request':data}))
                    outcome = RunFinishedInterruptOutcome(interrupts=interrupts)
                else:
                    for name in {workflow.name, paused_name} - {None}:
                        for old in await storage.list_checkpoint_ids(workflow_name=name):
                            await storage.delete(old)
                await queue.put(RunFinishedEvent(type=EventType.RUN_FINISHED,**ids,outcome=outcome))
            except Exception as exc:
                import traceback; traceback.print_exc()
                await queue.put(RunErrorEvent(type=EventType.RUN_ERROR,message=f'{type(exc).__name__}: {exc}'))
            finally:
                await queue.put(None)
        async def stream():
            yield encoder.encode(RunStartedEvent(type=EventType.RUN_STARTED,**ids))
            task = asyncio.create_task(run())
            try:
                while (event:=await queue.get()) is not None:
                    yield encoder.encode(event)
            finally:
                if not task.done(): task.cancel()
                await asyncio.gather(task,return_exceptions=True)
        return StreamingResponse(stream(),media_type='text/event-stream',headers={'Cache-Control':'no-cache','X-Accel-Buffering':'no'})
    return app
