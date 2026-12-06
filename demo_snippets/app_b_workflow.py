"""App B: reuse SearchStep and Agent execution; add tool call, MAF conditional edges and an approval pause."""
import json
from dataclasses import dataclass
from typing import Never
from agent_framework import Executor, WorkflowContext, WorkflowBuilder, handler, response_handler, Case, Default
from shared.backend.workflow import SearchStep, run_stub_agent
from shared.backend.mcp_client import call_with_ui, unpack
from apps.app_b.business import format_review

REVIEW_URL = 'http://127.0.0.1:9001/mcp'
REVIEW_URI = 'ui://purchase/review.html'

class ReviewStep(Executor):
    def __init__(self, emit):
        super().__init__(id='review_purchase')
        self.emit = emit
    @handler
    async def handle(self, raw: str, ctx: WorkflowContext[str]) -> None:
        await self.emit('start', self.id)
        data = json.loads(raw)
        payload = await call_with_ui(REVIEW_URL, 'review_purchase', data, REVIEW_URI)
        await self.emit('mcp_ui', payload)
        data['review'] = unpack(payload['result'])
        await self.emit('finish', self.id)
        await ctx.send_message(json.dumps(data, ensure_ascii=False))

class AdviceStep(Executor):
    def __init__(self, config, emit, step_id, advice):
        super().__init__(id=step_id)
        self.config, self.emit, self.advice = config, emit, advice
    @handler
    async def handle(self, raw: str, ctx: WorkflowContext[Never, str]) -> None:
        await self.emit('start', self.id)
        data = json.loads(raw)
        text = format_review(data['review']) + '\n' + self.advice
        response = await run_stub_agent(self.config, self.emit, data['query'], text)
        await self.emit('finish', self.id)
        await ctx.yield_output(response)

@dataclass
class ApprovalRequest:
    query: str
    review: dict

class ApprovalStep(Executor):
    """Pauses the Workflow (MAF request_info) until the department head answers."""
    def __init__(self, config, emit):
        super().__init__(id='approval_required')
        self.config, self.emit = config, emit
    @handler
    async def handle(self, raw: str, ctx: WorkflowContext[Never, str]) -> None:
        await self.emit('start', self.id)
        data = json.loads(raw)
        text = format_review(data['review']) + '\n部門長の承認を待っています。'
        await ctx.yield_output(await run_stub_agent(self.config, self.emit, data['query'], text))
        await self.emit('finish', self.id)
        await ctx.request_info(ApprovalRequest(data['query'], data['review']), dict)
    @response_handler
    async def approved(self, request: ApprovalRequest, answer: dict, ctx: WorkflowContext[Never, str]) -> None:
        await self.emit('start', 'approved')
        if answer.get('decision') != 'approved':
            raise ValueError('only approval is supported in this demo')
        text = format_review(request.review) + '\n部門長が承認しました。申請を確定します。'
        response = await run_stub_agent(self.config, self.emit, request.query, text)
        await self.emit('finish', 'approved')
        await ctx.yield_output(response)


def build_review_workflow(config, emit):
    search = SearchStep(config, emit)
    review = ReviewStep(emit)
    required = ApprovalStep(config, emit)
    normal = AdviceStep(config, emit, 'normal_route', '通常の申請経路を確認してください。')
    hold = AdviceStep(config, emit, 'hold_review', '不足情報を確認し、再入力してください。')
    return (WorkflowBuilder(start_executor=search, output_from=[required, normal, hold])
            .add_edge(search, review)
            .add_switch_case_edge_group(review, [
                Case(condition=lambda raw: json.loads(raw)['review']['status']=='required', target=required),
                Case(condition=lambda raw: json.loads(raw)['review']['status']=='not_required', target=normal),
                Default(target=hold),
            ]).build())
