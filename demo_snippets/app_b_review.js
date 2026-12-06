import {App} from '@modelcontextprotocol/ext-apps';
const app=new App({name:'Purchase review',version:'1.0.0'});
const $=id=>document.getElementById(id);
const money=n=>n==null?'—':Number(n).toLocaleString('ja-JP')+'円';
app.ontoolresult=result=>{
  try{
    if(result.isError) throw Error('判定ツールエラー');
    const data=result.structuredContent??JSON.parse(result.content.find(c=>c.type==='text').text);
    $('verdict').textContent=data.verdict;
    $('verdict').dataset.status=data.status;
    $('amount').textContent=money(data.amount_yen);
    $('threshold').textContent=money(data.threshold_yen);
    $('basis').textContent=data.rule_id?`${data.rule_id} ${data.summary}`:'有効な規定・入力を確認してください。';
    $('next').textContent=data.next_action;
    $('checklist').hidden=data.status==='hold';
    $('approval-row').hidden=data.status!=='required';
    for(const c of document.querySelectorAll('input[type=checkbox]')) c.checked=false;
    update();
  }catch(e){$('verdict').textContent=String(e)}
};
function update(){const checks=[...document.querySelectorAll('#checklist label:not([hidden]) input')];$('progress').textContent=`確認済み ${checks.filter(c=>c.checked).length}/${checks.length}（この画面内のみ）`;}
$('checklist').addEventListener('change',update);
app.connect().catch(e=>$('verdict').textContent=String(e));
