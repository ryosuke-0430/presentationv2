"""Real MCP SDK / Streamable HTTP. One service is used by both apps."""
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from mcp_server.search import search_documents as search, get_document as detail, get_document_source as source

URI = 'ui://documents/search-results.html'
VIEW = Path(__file__).resolve().parents[1] / '.mcp-view.html'
mcp = FastMCP('document-service', host='127.0.0.1', port=9000, stateless_http=True, json_response=True)

@mcp.tool(meta={'ui': {'resourceUri': URI}})
def search_documents(query: str, dataset: str, limit: int = 3) -> dict:
    """Search a document collection and return matches."""
    return search(query, dataset, limit)

@mcp.tool()
def get_document(dataset: str, document_id: str) -> dict:
    """Return a document in the specified collection."""
    return detail(dataset, document_id)

@mcp.tool()
def get_document_source(dataset: str, document_id: str) -> dict:
    """Return the original PDF of a document and the passage to highlight."""
    return source(dataset, document_id)

@mcp.resource(URI, mime_type='text/html;profile=mcp-app')
def search_results_ui() -> str:
    return VIEW.read_text(encoding='utf-8')

if __name__ == '__main__':
    if not VIEW.is_file():
        raise SystemExit('Run npm run build:view first')
    mcp.run(transport='streamable-http')
