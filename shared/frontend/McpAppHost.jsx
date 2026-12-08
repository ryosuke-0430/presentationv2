import React,{useEffect,useRef,useState} from 'react';
import {AppBridge,PostMessageTransport} from '@modelcontextprotocol/ext-apps/app-bridge';
export function McpAppHost({endpoint,payload,log}){
  const frame=useRef(null);const [error,setError]=useState('');
  useEffect(()=>{
    let active=true, bridge;
    async function start(){
      const r=await fetch(`${endpoint}/api/ui?uri=${encodeURIComponent(payload.uri)}`);
      if(!r.ok)throw Error(`resources/read failed: ${r.status}`);
      const resource=await r.json();
      const content=resource.contents.find(c=>c.uri===payload.uri);
      if(!content || content.mimeType!=='text/html;profile=mcp-app')throw Error('Unexpected UI resource');
      if(!active)return;
      log('MCP Apps','resources/read 完了');
      const iframe=frame.current;
      bridge=new AppBridge(null,{name:'Reuse Demo Host',version:'1.0.0'},{serverTools:{}});
      bridge.oncalltool=async({name,arguments:args})=>{
        const route={get_document:'document',get_document_source:'source'}[name];
        if(payload.uri!=='ui://documents/search-results.html'||!route)throw Error('Tool not allowed');
        if(args.dataset!==payload.arguments.dataset)throw Error('Dataset mismatch');
        const result=await fetch(`${endpoint}/api/${route}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({document_id:args.document_id})});
        if(!result.ok)throw Error(`tools/call failed: ${result.status}`);
        const value=await result.json();log('MCP',`tools/call ${name} 完了`);return value;
      };
      bridge.oninitialized=async()=>{
        try{await bridge.sendToolInput({arguments:payload.arguments});await bridge.sendToolResult(payload.result);log('MCP Apps','View 初期化・結果配信完了');}catch(e){if(active)setError(String(e))}
      };
      bridge.onsizechange=({height})=>{if(active&&height)iframe.style.height=`${Math.min(700,Math.max(280,height))}px`};
      await bridge.connect(new PostMessageTransport(iframe.contentWindow,iframe.contentWindow));
      if(active)iframe.srcdoc=content.text;
    }
    start().catch(e=>{if(active)setError(String(e))});
    return ()=>{active=false;if(bridge){void bridge.teardownResource().catch(()=>{}).finally(()=>bridge.close().catch(()=>{}))}};
  },[endpoint,payload,log]);
  const search=payload.uri==='ui://documents/search-results.html';
  return <section className="mcp" data-reuse={search?"search":"extra"} data-shared={search?'共通：検索UI（MCP App）＋Host':'共通Host ＋ 業務固有MCP App'}><div className="mcp-label"><span>MCP Appが描画</span><code>{payload.uri}</code></div>{error&&<p role="alert">{error}</p>}<iframe ref={frame} title={payload.uri==='ui://documents/search-results.html'?'MCP検索結果':'MCP業務固有UI'} sandbox="allow-scripts" style={{width:'100%',height:payload.uri==='ui://documents/search-results.html'?390:540,border:0}}/></section>;
}
