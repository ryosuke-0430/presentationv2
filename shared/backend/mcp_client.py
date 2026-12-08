import json
from contextlib import asynccontextmanager
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pydantic import AnyUrl

URL = 'http://127.0.0.1:9000/mcp'
URI = 'ui://documents/search-results.html'

@asynccontextmanager
async def session(url=URL):
    async with streamable_http_client(url) as (read, write, _):
        async with ClientSession(read, write) as client:
            await client.initialize()
            yield client

def wire(obj):
    return obj.model_dump(by_alias=True, exclude_none=True, mode='json')

def unpack(result):
    if result.get('isError'):
        raise RuntimeError(str(result.get('content')))
    if result.get('structuredContent') is not None:
        return result['structuredContent']
    return json.loads(next(c['text'] for c in result['content'] if c['type']=='text'))

async def search(query, dataset):
    async with session() as client:
        tools = wire(await client.list_tools())['tools']
        tool = next(t for t in tools if t['name']=='search_documents')
        uri = tool['_meta']['ui']['resourceUri']
        if uri != URI:
            raise RuntimeError('unexpected UI resource')
        args = {'query':query, 'dataset':dataset, 'limit':3}
        result = wire(await client.call_tool('search_documents',args))
        unpack(result)
        return {'uri':uri,'arguments':args,'result':result}

async def resource(uri=URI, url=URL):
    async with session(url) as client:
        result = await client.read_resource(AnyUrl(uri))
        return wire(result)

async def document(dataset, document_id, tool='get_document'):
    async with session() as client:
        result = wire(await client.call_tool(tool, {'dataset':dataset,'document_id':document_id}))
        unpack(result)
        return result


async def call_with_ui(url, name, args, expected_uri):
    async with session(url) as client:
        tools = wire(await client.list_tools())['tools']
        tool = next(t for t in tools if t['name']==name)
        uri = tool['_meta']['ui']['resourceUri']
        if uri != expected_uri:
            raise RuntimeError('unexpected UI resource')
        result = wire(await client.call_tool(name,args))
        unpack(result)
        return {'uri':uri,'arguments':args,'result':result,'tool':name}
