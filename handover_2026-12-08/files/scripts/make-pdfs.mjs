// 架空の原文PDFを作り直すときだけ実行する（生成物 mcp_server/pdf/ はコミット済み）。
import {mkdir,readFile} from 'node:fs/promises';
import {chromium} from 'playwright';

const data=JSON.parse(await readFile('mcp_server/documents.json','utf8'));
// [表紙の見出し, 1ページ目の本文, 2ページ目の見出し, 引用文の前, 引用文の後]
const pages={
  'CASE-001':['背景と目的',['社外からの利用が増え、パスワードだけの認証では不十分となった。','本件では多要素認証の導入範囲と展開手順を定めた。'],'適用範囲と例外','第4項（適用範囲）','展開は部門ごとに段階的に行い、事前にテストを実施した。'],
  'CASE-002':['背景と目的',['異動後も以前の権限が残っている利用者が確認された。','最小権限の原則に沿って見直すこととした。'],'実施内容','第3項（実施内容）','見直し後は四半期ごとに権限レビューを行う。'],
  'CASE-003':['背景と目的',['監査で、ログの保管期間の根拠を示すよう求められた。','対象ログと保管先を整理した。'],'変更内容','第2項（保存期間）','保管容量と費用への影響を事前に確認した。'],
  'RULE-001':['第1章 総則',['第1条（目的）　情報機器の購入と管理の手続きを定める。','第2条（対象）　PC、周辺機器、通信機器を対象とする。'],'第2章 承認','第6条（承認）','申請者は見積書を添付する。'],
  'RULE-002':['第1章 総則',['第1条（目的）　経費の申請と精算の手続きを定める。','第2条（対象）　業務に必要な支出を対象とする。'],'第2章 申請','第5条（記載事項）','記載に不足がある申請は差し戻す。'],
  'RULE-003':['第1章 総則',['第1条（目的）　出張の手続きと旅費の扱いを定める。','第2条（対象）　国内および海外の出張を対象とする。'],'第2章 手続き','第4条（承認）','帰着後は速やかに旅費を精算する。']
};
await mkdir('mcp_server/pdf',{recursive:true});
const browser=await chromium.launch(process.env.DEMO_BROWSER?{executablePath:process.env.DEMO_BROWSER}:{});
const page=await browser.newPage();
for(const doc of Object.values(data).flat()){
  const [head,intro,section,label,after]=pages[doc.id];
  await page.setContent(`<html lang="ja"><body style="margin:0;font:13pt/1.8 'Yu Gothic',sans-serif">
    <p style="text-align:right;font-size:9pt;margin:0">${doc.id}　架空の文書（デモ用）</p>
    <h1 style="font-size:16pt">${doc.title}</h1><h2 style="font-size:13pt">${head}</h2>${intro.map(t=>`<p>${t}</p>`).join('')}
    <div style="break-before:page"></div>
    <h2 style="font-size:13pt">${section}</h2><p>${label}　${doc.source.quote}</p><p>${after}</p></body></html>`);
  await page.pdf({path:`mcp_server/pdf/${doc.id}.pdf`,format:'A6',margin:{top:'8mm',bottom:'8mm',left:'7mm',right:'7mm'}});
}
await browser.close();
console.log('Built mcp_server/pdf');
