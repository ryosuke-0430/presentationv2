import React,{useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import './layout.css';
import {useWorkspace,SearchView,ExtraView,ReuseInspector} from '../../shared/frontend/ChatWorkspace.jsx';

const textOf=m=>m?.parts?.filter(p=>p.type==='text').map(p=>p.content).join('')??'';

function App(){
  const ws=useWorkspace({endpoint:'http://127.0.0.1:8001',example:'多要素認証の導入要件に対する回答案を作成してください。'});
  const [draft,setDraft]=useState(''),[base,setBase]=useState(''),[pending,setPending]=useState(''),[copied,setCopied]=useState('');
  // A new answer never silently replaces text the user has edited.
  const lastId=ws.messages.filter(m=>m.role==='assistant').at(-1)?.id;
  useEffect(()=>{if(!ws.answer)return;setCopied('');if(draft===base){setDraft(ws.answer);setBase(ws.answer);setPending('')}else setPending(ws.answer)},[lastId,ws.answer]);
  const replace=()=>{setDraft(pending);setBase(pending);setPending('')};
  const request=textOf(ws.messages.filter(m=>m.role==='user').at(-1));
  const copy=()=>navigator.clipboard.writeText(draft).then(()=>setCopied('コピーしました'),()=>setCopied('コピーできませんでした'));
  return <main className="app-a">
    <header className="a-head">
      <h1>要件回答支援</h1>
      <p>顧客の要求に、過去事例を根拠にした回答案を作ります。</p>
      <p className="a-conn">応答はスタブ（実LLMなし）{ws.override?`。接続先は ${ws.override.toUpperCase()} のサーバー`:''}</p>
    </header>
    <form className="a-ask" onSubmit={ws.submit} data-own="A固有：要求の入力">
      <label htmlFor="a-input">顧客からの要求</label>
      <textarea id="a-input" aria-label="業務入力" value={ws.input} onChange={e=>ws.setInput(e.target.value)} rows={2} placeholder="例：多要素認証の導入要件に対する回答案を作成してください。"/>
      {ws.notice&&<p role="alert" className="a-error">{ws.notice}</p>}
      <div className="a-actions">
        <button type="button" className="ghost" onClick={()=>ws.setInput(ws.example)}>入力例</button>
        {ws.isLoading?<button type="button" onClick={ws.stop}>停止</button>:<button className="primary" type="submit">実行する</button>}
      </div>
    </form>
    <div className="editor-layout">
      <section className="a-doc" data-own="A固有：回答書エディタ">
        <div className="a-doc-head"><h2>回答案</h2><span role="status">{copied}</span><button onClick={copy} disabled={!draft}>コピー</button></div>
        {request&&<p className="a-request"><span>対象の要求</span>{request}</p>}
        {pending&&<div className="a-pending" role="status">編集中の回答案があるため、新しい回答案は反映していません。<button onClick={replace}>新しい回答案に置き換える</button><button className="ghost" onClick={()=>setPending('')}>今の編集を残す</button></div>}
        <textarea aria-label="回答案編集" value={draft} onChange={e=>setDraft(e.target.value)} placeholder="要求を実行すると、ここに回答案が入ります。そのまま編集できます。"/>
        <ExtraView ws={ws}/>
      </section>
      <aside className="a-side">
        <h2>参照した過去事例</h2>
        <SearchView ws={ws} empty="実行すると、検索した過去事例がここに並びます。"/>
      </aside>
    </div>
    <ReuseInspector ws={ws} app={{id:'A',name:'回答書エディタ',color:'#2563eb'}}/>
  </main>;
}
createRoot(document.getElementById('root')).render(<App/>);
