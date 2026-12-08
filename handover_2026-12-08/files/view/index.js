import { App } from '@modelcontextprotocol/ext-apps';
import { showSource } from './source.js';
const app = new App({name:'Document results',version:'1.0.0'});
const list=document.getElementById('results'), filter=document.getElementById('filter'), status=document.getElementById('status');
let docs=[],dataset='';
function unpack(result){if(result.isError) throw Error('Tool error'); return result.structuredContent ?? JSON.parse(result.content.find(c=>c.type==='text').text)}
function render(){
  list.replaceChildren();
  const hits=docs.filter(d=>(d.title+' '+d.id).includes(filter.value));
  if(!hits.length){list.textContent='該当する文書はありません';return}
  for(const d of hits){
    const item=document.createElement('article'), h=document.createElement('strong'), summary=document.createElement('p'), btn=document.createElement('button'), detail=document.createElement('p');
    h.textContent=`${d.id}  ${d.title}`; summary.textContent=d.summary; btn.textContent='詳細を取得'; detail.hidden=true;
    const view=document.createElement('button');view.textContent='原文を見る';view.className='view';
    view.onclick=async()=>{view.disabled=true; try {await showSource(unpack(await app.callServerTool({name:'get_document_source',arguments:{dataset,document_id:d.id}})));}catch(e){status.textContent=String(e)}finally{view.disabled=false}};
    btn.onclick=async()=>{btn.disabled=true; try {const data=unpack(await app.callServerTool({name:'get_document',arguments:{dataset,document_id:d.id}}));detail.textContent=data.detail;detail.hidden=false;status.textContent='MCPで詳細取得完了';}catch(e){status.textContent=String(e)}finally{btn.disabled=false}};
    item.append(h,summary,btn,view,detail); list.append(item);
  }
}
filter.oninput=render;
app.ontoolresult=(result)=>{try {const data=unpack(result);docs=data.documents;dataset=data.dataset;status.textContent=`${docs.length}件の検索結果`;render()}catch(e){status.textContent=String(e)}};
app.connect().catch(e=>status.textContent=String(e));
