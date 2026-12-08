// 原文PDFの表示と、根拠箇所のハイライト。隔離iframe内で動くため、外部通信もworker URLも使わない。
import * as pdfjs from 'pdfjs-dist/build/pdf.mjs';
import * as worker from 'pdfjs-dist/build/pdf.worker.mjs';
globalThis.pdfjsWorker=worker;

const el=id=>document.getElementById(id);
const box=el('page'), scroll=el('scroll'), note=el('source-status');
let doc=null, source=null, number=1, zoom=1, turn=0;

// Range covering the quote in the text layer, ignoring whitespace and line breaks.
function find(layer,quote){
  const chars=[], walker=document.createTreeWalker(layer,NodeFilter.SHOW_TEXT);
  for(let node;(node=walker.nextNode());)
    for(let i=0;i<node.data.length;i++)
      for(const c of node.data[i].normalize('NFKC'))if(!/\s/.test(c))chars.push({c,node,i});
  const wanted=[...quote.normalize('NFKC').replace(/\s/g,'')];
  // Chrome-made PDFs may map kanji to radical code points that NFKC cannot fold (U+2E80-2EFF).
  const same=(a,b)=>a===b||/[\u2e80-\u2eff]/.test(a);
  const at=chars.findIndex((_,s)=>wanted.every((c,j)=>chars[s+j]&&same(chars[s+j].c,c)));
  if(at<0)return null;
  const range=document.createRange(), last=chars[at+wanted.length-1];
  range.setStart(chars[at].node,chars[at].i);range.setEnd(last.node,last.i+1);
  return range;
}

function mark(range){
  const base=box.getBoundingClientRect(), lines=[];
  for(const r of range.getClientRects()){
    if(r.width<1)continue;
    const mid=r.top+r.height/2, line=lines.find(l=>mid>l.top&&mid<l.bottom);
    if(line){line.left=Math.min(line.left,r.left);line.right=Math.max(line.right,r.right);}
    else lines.push({left:r.left,right:r.right,top:r.top,bottom:r.bottom});
  }
  return lines.map(l=>{
    const d=document.createElement('div');d.className='hl';
    Object.assign(d.style,{left:`${l.left-base.left}px`,top:`${l.top-base.top}px`,width:`${l.right-l.left}px`,height:`${l.bottom-l.top}px`});
    box.append(d);return d;
  });
}

async function draw(){
  const mine=++turn, page=await doc.getPage(number);
  const fit=Math.min(1.5,(scroll.clientWidth-2)/page.getViewport({scale:1}).width);
  const viewport=page.getViewport({scale:fit*zoom}), ratio=window.devicePixelRatio||1;
  const canvas=document.createElement('canvas'), layer=document.createElement('div');
  canvas.width=viewport.width*ratio;canvas.height=viewport.height*ratio;
  canvas.style.width=`${viewport.width}px`;canvas.style.height=`${viewport.height}px`;
  layer.className='textLayer';
  await page.render({canvas,viewport,transform:[ratio,0,0,ratio,0,0]}).promise;
  if(mine!==turn)return;
  box.replaceChildren(canvas,layer);
  box.style.width=`${viewport.width}px`;box.style.height=`${viewport.height}px`;
  box.style.setProperty('--total-scale-factor',viewport.scale);
  await new pdfjs.TextLayer({textContentSource:page.streamTextContent(),container:layer,viewport}).render();
  if(mine!==turn)return;
  el('page-number').textContent=`${number} / ${doc.numPages}`;
  el('prev').disabled=number===1;el('next').disabled=number===doc.numPages;
  if(number!==source.page){note.textContent='このページに根拠箇所はありません';return}
  const range=find(layer,source.quote), marks=range?mark(range):[];
  note.textContent=marks.length?`根拠の箇所をハイライト（${source.page}ページ）`:'根拠の箇所が見つかりません';
  // Scroll only inside the viewer so that the host page does not jump.
  if(marks.length){scroll.scrollTop=Math.max(0,marks[0].offsetTop-60);scroll.scrollLeft=Math.max(0,marks[0].offsetLeft-20);}
}
const redraw=()=>draw().catch(e=>{note.textContent=String(e)});

export async function showSource(data){
  await doc?.loadingTask.destroy();
  source=data;number=data.page;zoom=1;
  el('list-view').hidden=true;el('source-view').hidden=false;
  el('source-title').textContent=`${data.id}  ${data.title}`;
  note.textContent='原文を読み込み中…';box.replaceChildren();
  const bytes=Uint8Array.from(atob(data.pdf_base64),c=>c.charCodeAt(0));
  doc=await pdfjs.getDocument({data:bytes,useWorkerFetch:false}).promise;
  await draw();
}
el('back').onclick=()=>{turn++;el('source-view').hidden=true;el('list-view').hidden=false;};
el('prev').onclick=()=>{number--;redraw()};
el('next').onclick=()=>{number++;redraw()};
el('zoom-in').onclick=()=>{zoom=Math.min(2,zoom+.25);redraw()};
el('zoom-out').onclick=()=>{zoom=Math.max(.75,zoom-.25);redraw()};
el('jump').onclick=()=>{number=source.page;redraw()};
