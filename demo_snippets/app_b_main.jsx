import React,{useState} from 'react';
import {createRoot} from 'react-dom/client';
import './layout.css';
import {useWorkspace,SearchView,ExtraView,ReuseInspector} from '../../shared/frontend/ChatWorkspace.jsx';

const ITEMS=['業務用PC','ノートパソコン','情報機器（モニター）'];
// What the approver column shows, and what the applicant can do next, for each workflow branch.
// approval_required pauses the Workflow; the button resumes it (in the demo, the applicant's screen stands in for the head).
const NEXT={approval_required:['承認待ち','wait','部門長として承認する'],approved:['承認','on',null],normal_route:['不要','skip','申請を提出する'],hold_review:['保留','skip',null]};

function App(){
  const ws=useWorkspace({endpoint:'http://127.0.0.1:8002'});
  const [form,setForm]=useState({item:ITEMS[0],amount:'150000',purpose:'開発業務で利用'});
  const [sentForm,setSentForm]=useState(null),[done,setDone]=useState(false);
  const set=k=>e=>setForm({...form,[k]:k==='amount'?e.target.value.replace(/\D/g,''):e.target.value});
  const apply=e=>{e.preventDefault();if(ws.send(`${form.item}の購入申請を確認してください。`+(form.amount?`金額は${form.amount}円。`:'')+`目的：${form.purpose}`)){setSentForm(form);setDone(false)}};
  const branch=ws.steps.findLast(s=>NEXT[s]), next=branch&&NEXT[branch];
  const stale=ws.extra&&sentForm&&JSON.stringify(form)!==JSON.stringify(sentForm);
  const stamps=[['申請',ws.steps.length&&'受付','on'],['規定照合',ws.steps.includes('search')&&'照合','on'],['審査',ws.steps.includes('review_purchase')&&'審査','on'],['部門長',next?.[0],next?.[1]]];
  return <main className="app-b">
    <header className="b-head">
      <div><p className="b-kind">購入稟議書</p><h1>社内申請レビュー</h1><p>情報機器の購入を社内規定に照らして審査します。応答はスタブです。</p></div>
      <div data-own="B固有：決裁欄"><ol className="b-stamps">{stamps.map(([l,s,k])=><li key={l} className={'b-stamp'+(s?' '+k:'')}><span>{l}</span><i>{s||''}</i></li>)}</ol></div>
    </header>
    <div className="b-body">
      <form className="b-form" onSubmit={apply} data-own="B固有：申請書">
        <div className="b-row"><label htmlFor="b-item">品目</label><select id="b-item" value={form.item} onChange={set('item')}>{ITEMS.map(x=><option key={x}>{x}</option>)}</select></div>
        <div className="b-row"><label htmlFor="b-amount">金額</label><div className="b-amount"><input id="b-amount" aria-label="金額" inputMode="numeric" value={form.amount&&Number(form.amount).toLocaleString('ja-JP')} onChange={set('amount')}/><span>円</span>
          {[['15万','150000'],['9万','90000'],['空欄','']].map(([l,v])=><button type="button" key={l} aria-pressed={form.amount===v} onClick={()=>setForm({...form,amount:v})}>{l}</button>)}</div></div>
        <div className="b-row"><label htmlFor="b-purpose">利用目的</label><input id="b-purpose" aria-label="利用目的" value={form.purpose} onChange={set('purpose')}/></div>
        {ws.notice&&<p role="alert">{ws.notice}</p>}
        <button className="b-go" disabled={ws.isLoading}>{ws.isLoading?'審査中…':'審査にかける'}</button>
      </form>
      <section className={'b-result'+(stale?' stale':'')}><h2>審査結果</h2>
        {stale&&<p className="b-stale" role="status">申請内容が審査時から変わっています。もう一度審査にかけてください。</p>}
        {ws.extra?<ExtraView ws={ws}/>:<p className="ws-empty">{ws.steps.includes('draft')?'判定機能はまだありません。ここに追加します。':'申請を審査にかけると、判定がここに出ます。'}</p>}
        {next&&!ws.isLoading&&<div className="b-next" data-own="B固有：次の操作"><p>{ws.answer.split('\n').at(-1)}</p>
          {branch==='approval_required'?ws.interrupt&&<button type="button" className="b-go" disabled={stale} onClick={()=>ws.resume({decision:'approved'})}>{next[2]}</button>
            :next[2]&&(done?<p className="b-done" role="status">{next[2].replace('する','しました')}（デモのため実際には送信していません）</p>
            :<button type="button" className="b-go" disabled={stale} onClick={()=>setDone(true)}>{next[2]}</button>)}</div>}
      </section>
      <section className="b-rules"><h2>根拠にした社内規定</h2><SearchView ws={ws} empty="審査で照合した規定がここに出ます。"/></section>
    </div>
    <ReuseInspector ws={ws} app={{id:'B',name:'稟議書',color:'#a8323e'}}/>
  </main>;
}
createRoot(document.getElementById('root')).render(<App/>);
