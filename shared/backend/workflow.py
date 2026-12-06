"""Actual MAF Agent and Workflow. ONLY the model response is a stub."""
import json
from typing import Never
from agent_framework import Agent, BaseChatClient, ChatResponse, Message, Executor, WorkflowContext, WorkflowBuilder, handler
from .mcp_client import search, unpack

class StubChatClient(BaseChatClient):
    """No LLM network calls; deterministic business response injected per run."""
    def __init__(self, answer):
        super().__init__()
        self.answer = answer
    async def _inner_get_response(self, *, messages, stream, options, **kwargs):
        if stream:
            raise NotImplementedError("The demo uses non-streaming model responses")
        return ChatResponse(messages=[Message(role='assistant', contents=[self.answer])])


async def run_stub_agent(config, emit, query, answer):
    agent = Agent(client=StubChatClient(answer), name='demo-agent', instructions=config.instructions)
    response = await agent.run(query)
    await emit('agent','Agent.run completed (stub model)')
    return response.text


class SearchStep(Executor):
    def __init__(self, config, emit):
        super().__init__(id='search')
        self.config, self.emit = config, emit
    @handler
    async def handle(self, query: str, ctx: WorkflowContext[str]) -> None:
        await self.emit('start','search')
        payload = await search(query,self.config.dataset)
        await self.emit('mcp',payload)
        await self.emit('finish','search')
        await ctx.send_message(json.dumps({'query':query,'documents':unpack(payload['result'])['documents']},ensure_ascii=False))

class DraftStep(Executor):
    def __init__(self, config, emit):
        super().__init__(id='draft')
        self.config, self.emit = config, emit
    @handler
    async def handle(self, raw: str, ctx: WorkflowContext[Never,str]) -> None:
        await self.emit('start','draft')
        data = json.loads(raw)
        expected = self.config.draft(data['query'],data['documents'])
        response = await run_stub_agent(self.config,self.emit,data['query'],expected)
        await self.emit('finish','draft')
        await ctx.yield_output(response)

def build_workflow(config, emit):
    a,b = SearchStep(config,emit),DraftStep(config,emit)
    return WorkflowBuilder(start_executor=a,output_from=[b]).add_edge(a,b).build()
