import React,{useEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';

// "共通部品を表示": architecture map built from the live run, linked both ways to the outlined parts of the page.
// Node -> page: a node with `sel` scrolls to and flashes those elements; one without flashes its log lines instead.
// Page -> node: each outlined part gets a clickable badge that scrolls the map to its node.
const SHARED_STEPS={search:['SearchStep','shared/backend/workflow.py'],draft:['DraftStep','shared/backend/workflow.py']};
const srvName=ws=>(ws.override||'').toUpperCase();

function layers(ws,app){
  const used=tech=>ws.events.some(e=>e.tech.includes(tech));
  const x=ws.extra, srv=(ws.override||app.id).toUpperCase(), other=srv!==app.id;
  const mine=n=>({...n,own:true,by:srv,other});
  const has=t=>e=>e.text.includes(t), tech=t=>e=>e.tech.includes(t);
  return [
    {name:'画面',nodes:[
      {key:'screen',sel:'[data-own]',own:true,title:`${app.name}の画面`,sub:'React ／ このアプリで作成',lit:ws.messages.length>0},
      {key:'searchUI',sel:'.mcp[data-reuse=search]',title:'検索結果UI',sub:'MCP App ／ view/',lit:!!ws.payload},
      ...(x?[mine({key:'extraUI',sel:'.mcp[data-reuse=extra]',title:'業務固有UI',sub:x.uri,lit:true})]:[])]},
    {name:'フロント部品',nodes:[
      {key:'hook',log:tech('AG-UI'),title:'useWorkspace',sub:'TanStack AI useChat ／ SSE ／ 状態管理',lit:used('AG-UI')},
      {key:'host',sel:'.mcp',title:'McpAppHost',sub:'MCP Apps AppBridge',lit:used('MCP Apps')}]},
    {name:'通信',nodes:[{key:'agui',log:tech('AG-UI'),title:'AG-UI',sub:`SSE → ${ws.endpoint}/api/chat`,lit:used('AG-UI')}]},
    {name:'Workflow（MAF）',flow:true,nodes:ws.steps.length?ws.steps.map(s=>SHARED_STEPS[s]?{key:'step-'+s,log:has(': '+s),title:SHARED_STEPS[s][0],sub:SHARED_STEPS[s][1],lit:true}:mine({key:'step-'+s,log:has(': '+s),title:s,sub:`${srv}で追加したExecutor`,lit:true}))
      :[{pending:true,title:'実行すると処理経路が表示されます'}]},
    {name:'バックエンド',nodes:[{key:'adapter',log:tech('AG-UI'),title:'AG-UIアダプター',sub:'shared/backend/server.py',lit:used('AG-UI')},{key:'agent',log:has('Agent.run'),title:'Agent実行',sub:'run_stub_agent（モデルはスタブ）',lit:used('MAF')},mine({key:'config',log:has(': search'),title:'業務設定',sub:'AppConfig：検索先・指示・文面',lit:used('MAF')})]},
    {name:'MCP Server',nodes:[{key:'docs',log:e=>/search_documents|get_document/.test(e.text),title:'文書検索 :9000',sub:'search_documents ／ get_document',lit:!!ws.payload},
      ...(x?[mine({key:'tool',log:has(x.tool),title:x.tool,sub:`${srv}固有のMCP Server`,lit:true})]:[])]},
  ];
}

function flash(els){for(const el of els){el.classList.remove('reuse-flash');void el.offsetWidth;el.classList.add('reuse-flash');setTimeout(()=>el.classList.remove('reuse-flash'),1700)}}

// Badges sit on the page over each outlined part; positions follow layout changes while the map is open.
function useMarks(open){
  const [marks,setMarks]=useState([]);
  useEffect(()=>{
    if(!open){setMarks([]);return}
    let timer;const tick=()=>{
      const next=[...document.querySelectorAll('[data-own],[data-shared]')].map((el,i)=>{const r=el.getBoundingClientRect();
        return {i,el,own:el.hasAttribute('data-own'),label:el.getAttribute('data-own')||el.getAttribute('data-shared'),top:r.top+scrollY,left:r.left+scrollX,key:el.dataset.reuse==='search'?'searchUI':el.dataset.reuse==='extra'?'extraUI':'screen'}});
      setMarks(prev=>prev.length===next.length&&prev.every((m,i)=>m.el===next[i].el&&m.top===next[i].top&&m.left===next[i].left)?prev:next);
      timer=setTimeout(tick,250)};
    tick();return ()=>clearTimeout(timer);
  },[open]);
  return marks;
}

export function ReuseInspector({ws,app}){
  const [open,setOpen]=useState(false), drawer=useRef(null), marks=useMarks(open);
  useEffect(()=>{
    document.body.classList.toggle('reuse-on',open);
    document.body.style.setProperty('--reuse-own',app.color);
    document.body.dataset.reuseApp=app.id;
    return ()=>document.body.classList.remove('reuse-on');
  },[open,app.color,app.id]);
  const rows=layers(ws,app), all=rows.flatMap(r=>r.nodes).filter(n=>!n.pending);
  const own=all.filter(n=>n.own&&!n.other).length, other=all.filter(n=>n.other).length;
  function showOnPage(n){
    const els=n.sel?[...document.querySelectorAll(n.sel)]:[];
    if(els.length){els[0].scrollIntoView({behavior:'smooth',block:'center'});flash(els);return}
    const log=drawer.current.querySelector('.reuse-log');log.open=true;
    const hits=[...log.querySelectorAll('.event')].filter((_,i)=>n.log?.(ws.events[i]));
    hits[0]?.scrollIntoView({behavior:'smooth',block:'center'});flash(hits);
  }
  function showInMap(key){const el=drawer.current?.querySelector(`[data-key="${key}"]`);if(el){el.scrollIntoView({behavior:'smooth',block:'center'});flash([el])}}
  return <>
    <button type="button" className="reuse-toggle" aria-pressed={open} onClick={()=>setOpen(o=>!o)}>{open?'共通部品を隠す':'共通部品を表示'}</button>
    {open&&createPortal(<div className="reuse-badges">{marks.map(m=><button type="button" key={m.i} className={'reuse-badge'+(m.own?' own':'')} style={{top:m.top-15,left:m.left+12}} title="構成図で見る" onClick={()=>showInMap(m.key)}>{m.label}</button>)}</div>,document.body)}
    {open&&<aside ref={drawer} className="reuse-drawer" aria-label="共通部品の構成">
      <header><h2>この画面の部品構成</h2>
        <p>灰色の点線は共通部品、色付きは業務ごとに書いた部分です。部品を押すと画面の該当箇所へ、画面のラベルを押すとここへ移動します。</p>
        <div className="reuse-ratio">{[['shared','共通',all.length-own-other],['own',app.id+'固有',own],['other','接続先'+srvName(ws)+'固有',other]].filter(x=>x[2]>0).map(([k,l,n])=>
          <div key={k} className={'reuse-seg '+k} style={{flexGrow:n}}><b>{n}</b><span>{l}</span></div>)}</div></header>
      {rows.map(r=><section key={r.name} className="reuse-layer">
        <h3>{r.name}</h3><div className={'reuse-nodes'+(r.flow?' flow':'')}>{r.nodes.map((n,j)=>n.pending
          ?<div key={j} className="reuse-node pending"><strong>{n.title}</strong></div>
          :<button type="button" key={j} data-key={n.key} className={'reuse-node'+(n.own?' own':'')+(n.other?' other':'')+(n.lit?' lit':'')} title={n.sel?'画面の該当箇所へ移動':'関連する通信ログを表示'} onClick={()=>showOnPage(n)}>
            <em>{n.own?`${n.by||app.id}固有`:'共通'}</em><strong>{n.title}</strong>{n.sub&&<span>{n.sub}</span>}</button>)}</div>
      </section>)}
      <details className="reuse-log" open><summary>LIVE ACTIVITY ／ 実際の通信・処理ログ</summary>
        {ws.events.length===0&&<p className="ws-empty">実行するとイベントが流れます。</p>}
        {ws.events.map((e,i)=><div className="event" key={i}><time>{e.time}</time><div><strong>{e.tech}</strong><p>{e.text}</p></div></div>)}
      </details>
    </aside>}
  </>;
}
