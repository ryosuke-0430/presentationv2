"""Business-specific MCP service: added with App B, independent from common document server."""
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from apps.app_b.business import evaluate

URI = 'ui://purchase/review.html'
VIEW = Path(__file__).resolve().parents[2] / '.mcp-review.html'
mcp = FastMCP('purchase-review-service', host='127.0.0.1', port=9001, stateless_http=True, json_response=True)

@mcp.tool(meta={'ui': {'resourceUri': URI}})
def review_purchase(query: str, documents: list[dict]) -> dict:
    """Evaluate a fictional purchase application against the retrieved rule data."""
    return evaluate(query, documents)

@mcp.resource(URI, mime_type='text/html;profile=mcp-app')
def review_ui() -> str:
    return VIEW.read_text(encoding='utf-8')

if __name__ == '__main__':
    if not VIEW.is_file():
        raise SystemExit('Run node scripts/build-view.mjs b first')
    mcp.run(transport='streamable-http')
