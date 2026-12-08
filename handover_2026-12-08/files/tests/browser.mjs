import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {readFile} from 'node:fs/promises';
import {createInterface} from 'node:readline';
import path from 'node:path';
import {chromium} from 'playwright';

const asgi = process.argv.includes('--asgi');
const launch = process.env.DEMO_BROWSER ? {executablePath:process.env.DEMO_BROWSER} : {};
const browser = await chromium.launch(launch);
const context = await browser.newContext();
let worker;
try {
  if (asgi) {
    worker = spawn(process.env.DEMO_PYTHON || 'python',
      ['-u','-m','tests.browser_transport',...process.argv.filter(x=>x==='--pipe-wakeup')],
      {stdio:['pipe','pipe','inherit'], env:{...process.env,PYTHONUTF8:'1'}});
    const lines = createInterface({input:worker.stdout})[Symbol.asyncIterator]();
    assert.equal(JSON.parse((await lines.next()).value).ready,true);
    let queue = Promise.resolve();
    await context.route('http://127.0.0.1:**/*',async route=>{
      const req = route.request(), url = new URL(req.url());
      if (['5173','5174'].includes(url.port)) {
        const base = path.resolve('apps',url.port==='5173'?'app_a':'app_b','dist');
        const local = path.resolve(base,'.'+(url.pathname==='/'?'/index.html':url.pathname));
        assert(local.startsWith(base+path.sep));
        const contentType = {'.html':'text/html; charset=utf-8','.css':'text/css','.js':'text/javascript'}[path.extname(local)];
        if (!contentType) return route.abort();
        return route.fulfill({body:await readFile(local),contentType});
      }
      const action = queue.then(async()=>{
        worker.stdin.write(JSON.stringify({method:req.method(),url:req.url(),headers:req.headers(),body:req.postData()||''})+'\n');
        const response=JSON.parse((await lines.next()).value);
        assert(!response.error,response.error);
        await route.fulfill(response);
      });
      queue=action.catch(()=>{});
      await action;
    });
  }
  const page = await context.newPage();
  page.setDefaultTimeout(18000);
  page.on('pageerror',err=>console.error('PAGE ERROR',err.message));
  const searchOnly = process.argv.includes('--search-only');
  // 原文PDF：隔離iframe内で描画し、根拠の引用文だけがハイライトされること。
  const checkSource=async(frame,row,quote,file)=>{
    await row.getByRole('button',{name:'原文を見る'}).click();
    await frame.getByText('根拠の箇所をハイライト（2ページ）').waitFor();
    assert.equal(await frame.locator('#page-number').innerText(),'2 / 2');
    assert(await frame.locator('.hl').count()>0);
    // The text under the highlight must be the quoted passage.
    const covered=await frame.locator('#page').evaluate(box=>{
      const marks=[...box.querySelectorAll('.hl')].map(m=>m.getBoundingClientRect());
      const walker=document.createTreeWalker(box.querySelector('.textLayer'),NodeFilter.SHOW_TEXT);let text='';
      for(let node;(node=walker.nextNode());)for(let i=0;i<node.data.length;i++){
        const range=document.createRange();range.setStart(node,i);range.setEnd(node,i+1);const r=range.getBoundingClientRect();
        const x=r.left+r.width/2,y=r.top+r.height/2;
        if(marks.some(m=>x>m.left&&x<m.right&&y>m.top&&y<m.bottom))text+=node.data[i];
      }
      return text.normalize('NFKC').replace(/\s/g,'');
    });
    const expected=[...quote.normalize('NFKC')];
    assert.equal([...covered].length,expected.length,covered);
    assert([...covered].every((c,i)=>c===expected[i]||/[\u2e80-\u2eff]/.test(c)),covered);
    if(process.env.DEMO_SCREENSHOTS) await page.screenshot({path:path.join(process.env.DEMO_SCREENSHOTS,file+'-source.png'),fullPage:true});
    await frame.getByRole('button',{name:'前のページ'}).click();
    await frame.getByText('このページに根拠箇所はありません').waitFor();
    await frame.getByRole('button',{name:'根拠へ'}).click();
    await frame.getByText('根拠の箇所をハイライト（2ページ）').waitFor();
    await frame.getByRole('button',{name:'← 一覧'}).click();
    await row.waitFor();
  };
  const ruleQuote='情報機器の購入金額が100000円以上の場合は、部門長の承認を必要とする。';
  const caseQuote='対象システムの全利用者にMFAを適用し、緊急用アカウントは例外管理した。';
  const counts=async()=>[await page.locator('.reuse-seg.shared b').innerText(),await page.locator('.reuse-seg.own b').innerText()];
  if (searchOnly) {
    await page.goto('http://127.0.0.1:5174');
    await page.getByRole('button',{name:'審査にかける'}).click();
    const frame=page.frameLocator('iframe[title="MCP検索結果"]');
    const row=frame.locator('article').filter({hasText:'RULE-001'});
    await row.getByRole('button',{name:'詳細を取得'}).click();
    await row.getByText('100000円',{exact:false}).waitFor();
    await frame.getByText('MCPで詳細取得完了').waitFor();
    await checkSource(frame,row,ruleQuote,'app-b-search');
    await page.getByText('判定機能はまだありません').waitFor();
    assert.equal(await page.locator('iframe[title="MCP業務固有UI"]').count(),0);
    assert.equal(await page.locator('.b-stamp.on').count(),2);
    assert.equal(await page.locator('.b-next').count(),0);
    await page.getByRole('button',{name:'共通部品を表示'}).click();
    await page.locator('.reuse-node').filter({hasText:'DraftStep'}).waitFor();
    assert.deepEqual(await counts(),['9','2']);
    console.log(JSON.stringify({stage:'search-only',counts:await counts()}));
  }
  for(const [port,suffix,title,query,answer,id,detail] of searchOnly ? [] : [
    [5173,'','要件回答支援',null,'CASE-001','CASE-001','緊急用アカウント'],
    [5174,'','社内申請レビュー',null,'部門長承認が必要','RULE-001','100000円'],
    [5173,'/?agent=b','要件回答支援','9万円のPC購入申請','金額条件による部門長承認は不要','RULE-001','100000円']
  ]) {
    if (process.argv.includes('--only-a') && (port !== 5173 || suffix)) continue;
    await page.goto('http://127.0.0.1:'+port+suffix);
    assert.equal(await page.locator('h1').innerText(),title);
    if(query) await page.getByRole('textbox',{name:'業務入力'}).fill(query);
    const responsePromise=page.waitForResponse(r=>r.url().endsWith('/api/chat'));
    await page.getByRole('button',{name:port===5174?'審査にかける':'実行する'}).click();
    const response=await responsePromise;
    assert.equal(new URL(response.url()).port,port===5174||suffix?'8002':'8001');
    assert.equal(response.status(),200,await response.text());
    const draftHas=t=>page.waitForFunction(t=>document.querySelector('textarea[aria-label="回答案編集"]')?.value.includes(t),t);
    if(port===5174) await page.locator('.b-next').waitFor(); else await draftHas(answer);
    const answerText=async()=>port===5174?page.frameLocator('iframe[title="MCP業務固有UI"]').locator('#verdict').innerText():page.getByRole('textbox',{name:'回答案編集'}).inputValue();
    await page.getByRole('button',{name:'共通部品を表示'}).click();
    const drawer=page.getByRole('complementary',{name:'共通部品の構成'});
    await drawer.locator('.reuse-node:not(.own)').filter({hasText:'SearchStep'}).waitFor();
    await drawer.locator('.reuse-node.own').filter({hasText:port===5174||suffix?'review_purchase':'回答書エディタ'}).first().waitFor();
    if(port===5174) assert.deepEqual(await counts(),['8','6']);
    if(port===5173&&!suffix) assert.deepEqual(await counts(),['9','2']);
    // Map and page are linked both ways.
    await drawer.locator('.reuse-node').filter({hasText:'検索結果UI'}).click();
    await page.locator('.mcp[data-reuse=search].reuse-flash').waitFor();
    await page.locator('.reuse-badge').filter({hasText:'検索UI'}).click();
    await drawer.locator('[data-key=searchUI].reuse-flash').waitFor();
    const frame = page.frameLocator('iframe[title="MCP検索結果"]');
    await frame.locator('#filter').fill(id);
    const row = frame.locator('article').filter({hasText:id});
    await row.getByRole('button',{name:'詳細を取得'}).click();
    await row.getByText(detail,{exact:false}).waitFor();
    await frame.getByText('MCPで詳細取得完了').waitFor();
    await checkSource(frame,row,id==='CASE-001'?caseQuote:ruleQuote,suffix?'switch':port===5173?'app-a':'app-b');
    for(const marker of ['RUN_STARTED','STEP_STARTED: search','tools/list → tools/call search_documents 完了',...(port===5174||suffix?['STEP_STARTED: review_purchase','tools/list → tools/call review_purchase 完了','STEP_STARTED: '+(suffix?'normal_route':'approval_required')]:['STEP_STARTED: draft']),'Agent.run completed','RUN_FINISHED','resources/read 完了','tools/call get_document 完了','tools/call get_document_source 完了']){
      await page.locator('.event').filter({hasText:marker}).first().waitFor();
    }
    if(port===5173&&!suffix){
      const editor=page.getByRole('textbox',{name:'回答案編集'});
      await editor.fill('編集済み回答');
      assert.equal(await editor.inputValue(),'編集済み回答');
      assert.equal(await page.locator('.app-a .editor-layout').count(),1);
      assert.equal(await page.locator('iframe[title="MCP業務固有UI"]').count(),0);
      // A rerun must not overwrite an edited draft.
      await page.getByRole('button',{name:'入力例'}).click();
      await page.getByRole('button',{name:'実行する'}).click();
      await page.locator('.a-pending').waitFor();
      assert.equal(await editor.inputValue(),'編集済み回答');
      await page.getByRole('button',{name:'新しい回答案に置き換える'}).click();
      await draftHas(answer);
      await page.locator('.a-request').filter({hasText:'多要素認証'}).waitFor();
    }else{
      const review=page.frameLocator('iframe[title="MCP業務固有UI"]');
      await review.locator('#verdict').filter({hasText:answer}).waitFor();
      assert.equal(await review.locator('#amount').innerText(),suffix?'90,000円':'150,000円');
      await review.getByRole('checkbox').first().check();
      await review.locator('#progress').filter({hasText:suffix?'確認済み 1/2':'確認済み 1/3'}).waitFor();
      if(port===5174){
        assert.equal(await page.locator('.app-b .b-stamp.wait').filter({hasText:'承認待ち'}).count(),1);
        await page.getByRole('textbox',{name:'金額'}).fill('200000');
        await page.locator('.b-stale').waitFor();
        assert(await page.getByRole('button',{name:'部門長として承認する'}).isDisabled());
        await page.getByRole('button',{name:'15万'}).click();
        assert.equal(await page.locator('.b-stale').count(),0);
        await page.locator('.event').filter({hasText:'RUN_FINISHED（interrupt：再開待ち）'}).waitFor();
        // Resume the paused MAF Workflow through the AG-UI resume array.
        const resumed=page.waitForResponse(r=>r.url().endsWith('/api/chat')&&r.request().postDataJSON()?.resume?.length===1);
        await page.getByRole('button',{name:'部門長として承認する'}).click();
        assert.equal((await resumed).status(),200);
        await page.locator('.app-b .b-stamp.on').filter({hasText:'承認'}).filter({hasText:'部門長'}).waitFor();
        await page.locator('.b-next').filter({hasText:'部門長が承認しました'}).waitFor();
        for(const marker of ['resume → ApprovalRequest','STEP_STARTED: approved'])await page.locator('.event').filter({hasText:marker}).first().waitFor();
        assert.equal(await page.getByRole('button',{name:'部門長として承認する'}).count(),0);
        await review.locator('#verdict').filter({hasText:answer}).waitFor();
      }
    }
    if (process.env.DEMO_SCREENSHOTS) {
      const file = suffix ? 'switch' : port === 5173 ? 'app-a' : 'app-b';
      await page.screenshot({path:path.join(process.env.DEMO_SCREENSHOTS,file+'.png'),fullPage:true});
    }
    console.log(JSON.stringify({mode:asgi?'ASGI relay':'TCP',browser:browser.version(),port,suffix,backend:response.url(),title,answer:await answerText(),detail:await row.innerText(),activity:await page.locator('.event').allInnerTexts()}));
  }
} finally {
  worker?.stdin.end();
  await browser.close();
}

