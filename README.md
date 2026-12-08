# AIアプリ再利用デモ v0.4 — 独自UIとWorkflowの組み替え、承認待ちでの中断・再開

**実LLM・APIキー不要。** 発表資料「AIアプリ開発の共通化・標準化」第13章で実演するデモです。受入リハーサル（単体・結合・ブラウザE2E・差分計測、段階式の追加を含む）は2周とも成功しています（`rehearsal-v11`、2026-12-08、Python 3.12・インストール済みChrome）。その後の構成図の部品数変更は、同じ環境で1周成功を確認しています（`rehearsal-v12`、2周目の開始時に中断したため `summary.json` はありません）。

| ファイル | 内容 |
|---|---|
| `AIアプリ開発の共通化・標準化_発表完成版_v0.4.html` | 発表資料（ブラウザで開く） |
| `AIアプリ開発の共通化・標準化_発表台本_v0.4.md` | 発表台本（セリフ・操作・時間配分） |
| `README.md` | デモのセットアップと操作（本書） |

## 1. 今回の見せ場

Aの検索を持ってきて、Bを段階的に組み立てます。① Aを使う → ② Bの画面に検索をつなぐ（`create-b-search`）→ ③ 判定機能を足す（`create-b`）。伝えるのは「画面は自由」「機能とUIは持っていける」「新しく作るのは新機能だけ」の3つです。

| 技術 | AとBでの使い方 |
|---|---|
| TanStack AI | 画面構成が異なっても共通の `useWorkspace`（useChat、SSE接続、状態管理）を使う |
| AG-UI | 同じ通信契約。承認待ちの中断（interrupt）と再開（resume）。Aの画面からBのバックエンドへの接続切替も維持 |
| MAF | A: SearchStep → DraftStep。B: 同じSearchStep → ReviewStep → 承認必要／不要／保留の分岐。承認必要では request_info で止まり、承認を受けてチェックポイントから再開。共通Agent実行関数を利用 |
| MCP | 既存の文書検索Server（9000）に加え、B固有の購入判定Server（9001）を追加。既存Serverの再起動は不要 |
| MCP Apps | 共通検索結果UI（原文PDFを開いて根拠の箇所をハイライト）を双方で使用し、Bには判定ツールに紐づく業務固有UIも配置 |

**見た目はA・Bで完全に別物、共通化するのは裏側だけ**という構成です。共通部品（`shared/frontend`）は画面を持たない `useWorkspace`（通信・状態）と `McpAppHost`、および「共通部品を表示」パネル（`ReuseInspector`）だけで、ヘッダー・入力欄・配色などの画面はすべて各アプリが持ちます。A＝青をアクセントにした業務SaaS型の回答書エディタ（Inter／Noto Sans JP）、B＝丸ゴシック（Zen Maru Gothic）・臙脂（えんじ）のやわらかい稟議書（チャット入力なし、フォームから `ws.send()`。審査が進むと決裁欄に印が押される）。AとBは方向性を意図的に変えている。

画面右下の「共通部品を表示」を押すと、(1) 画面上の共通部分（灰色の点線）とアプリ固有部分（アプリ色の実線）に枠とラベルが付き、(2) 右側に「画面 → フロント部品 → AG-UI → Workflow(MAF) → バックエンド → MCP Server」の構成図が開きます。構成図のWorkflowとMCPのアプリ固有ノードは実行時の実イベント（STEP_STARTED・mcp_ui）から描画し、ログ（LIVE ACTIVITY）もこのパネル内に表示します。

Aの回答編集画面は通常のReactによる独自UIです。Bの申請フォーム・処理経路・レイアウトもReactで、判定ダッシュボード内の金額・判定・チェック項目はMCP Appが表示します。チェックは画面内だけで完結し、本当の承認や保存は行いません。判定データはMCPツールの実行結果を用い、表示用の固定値を置きません。モデル推論だけはスタブです（業務判定は決定的なPythonコード）。

## 2. 初回セットアップ（Windows PowerShell）

リポジトリを取得し、そのフォルダーで実行します。

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
npm.cmd exec -- playwright install chromium
npm.cmd run build:view
```

原文PDF（`mcp_server/pdf/`、架空の文書）は生成済みのものを同梱しています。作り直すときだけ `node scripts/make-pdfs.mjs` を実行し、受入リハーサルでハイライト位置を確認してください。

リハーサルはPython 3.12と3.14で実施した実績があります。Playwright用のChromiumを導入できない場合は、環境変数 `DEMO_BROWSER` にChromeの実行ファイルを指定します。別のバージョンを使う場合は、次の受入リハーサルで動作を確認してください。

## 3. 先に受入リハーサルを実行

5173、5174、8001、8002、9000、9001の全ポートを空け、Bの追加ファイルが未配置の状態で実行します。

```powershell
.\.venv\Scripts\python.exe -m tests.rehearse --evidence rehearsal-run
```

単体、ビルド、A単独操作、検索だけのBの起動と表示確認、判定機能の追加、Bビルド、結合試験、ChromiumのE2E、差分計測、リセットを2周実施します。`summary.json` の `ok=true` と個別ログを確認してください。Bでは承認必要／不要／保留の分岐と、承認待ちからの再開（同じ承認の二重送信は409で拒否）を結合テストし、ブラウザでは別レイアウト、MCP Appsのチェック操作、Aの回答編集、接続切替、共通検索UIの詳細取得と原文PDFのハイライトを検証します。

## 4. 発表時の操作

| ターミナル | コマンド（各行頭は `.\.venv\Scripts\python.exe`） | 用途 |
|---|---|---|
| 1 | `scripts/demo.py mcp` | 共有MCP Server 9000 |
| 2 | `scripts/demo.py baseline` → `scripts/demo.py a` | AのUI 5173、API 8001 |
| 3 | ② `scripts/demo.py create-b-search` → `scripts/demo.py b` | 画面と検索だけのBを起動（API 8002・UI 5174） |
| 3 | ③ Ctrl+C → `scripts/demo.py create-b` → `scripts/demo.py compare` → `scripts/demo.py b` | 判定機能を追加して起動し直す。B用MCP UIをビルドし、MCP 9001も起動。ブラウザは再読み込み |

A: http://127.0.0.1:5173/ で入力例を実行。右の過去事例の「原文を見る」でPDFの該当箇所を確認し、中央の回答書を編集。右下「共通部品を表示」で構成図と共通部分の枠を表示。

B（②の時点）: http://127.0.0.1:5174/ で「審査にかける」を押すと、Aと同じ検索UIに社内規定が出る。RULE-001の「原文を見る」で10万円の条文が光る。審査結果の欄は空で、共通部品は「共通9・B固有2」（固有は画面と業務設定）。

B（③の後）: http://127.0.0.1:5174/ で申請フォーム（既定値15万円）の「審査にかける」を押す。右上の決裁欄に「受付→照合→審査」の印が押されて部門長欄が「承認待ち」になり、判定MCP Appと共通規定検索UIが表示されることを確認。チェック項目を操作。「9万」ボタンで承認不要側の分岐、「空欄」で保留分岐。15万円では承認待ちでWorkflowが止まる（MAFの request_info → AG-UIの interrupt）。結果の下の「部門長として承認する」を押すと、同じWorkflowがチェックポイントから再開し（AG-UIの resume）、部門長欄が「承認」になる。デモでは申請者の画面で部門長の承認を代行する。チェックポイントはメモリ上のため、Bの再起動で承認待ちは消える。金額を変えると古い結果である旨が出る。「共通部品を表示」は「共通8・B固有6」になる（下書きの工程を判定の工程に差し替えるため、共通が1つ減る）。

接続切替（本編では扱わない補足）: http://127.0.0.1:5173/?agent=b を開いて `9万円のPC購入申請` を実行。A独自レイアウトを維持してBの回答と追加MCP Appを表示する。

リセット: Bの起動ターミナルでCtrl+C。その後 `scripts/demo.py reset-b` → `scripts/demo.py compare`。編集されたBファイルは誤削除防止のためリセットを拒否します。AとMCP Serverは停止せずに再実演できます。AのURLから `?agent=b` を取り除いてください。

## 5. 新規実装と再利用の境界

`demo_snippets/` のB固有ファイルを `apps/app_b/` にコピーします。`business.py`、`workflow.py`、`mcp_service.py`、`review.js`、`review.html`、`layout.css`、`main.py`、`main.jsx` の8ファイルすべてを計上します（画面84行、判定機能220行、つなぎの`main.py` 4行）。②で使う `app_b_main_search_only.py` は `main.py` として置かれ、③で置き換わります。事前に用意した見本・既存のHTMLエントリー・架空の規定データ・起動設定・共通部品の改修はデモ中の追加差分とは別です。

| 共通資産 | ソース |
|---|---|
| TanStack AIの共通hook・汎用UI部品 | `shared/frontend/ChatWorkspace.jsx` |
| MCP Apps Host | `shared/frontend/McpAppHost.jsx` |
| AG-UI/FastAPIの共通エンドポイント | `shared/backend/server.py` |
| MAF SearchStepとAgent実行 | `shared/backend/workflow.py` |
| MCPクライアント共通処理 | `shared/backend/mcp_client.py` |
| 共有文書MCP Server・検索MCP App | `mcp_server/`、`view/` |

`compare` はA完成時点を基準とし、既存資産のSHA-256を比較します。生成済みUI HTML・dist・キャッシュ等は対象外です。物理行数は空行を含み、機能量や工数削減率の指標ではありません。

## 6. 制約

ローカルの架空データ・信頼済みUIのみを扱う技術デモです。実際の承認、認証認可、永続化、実LLMによる推論、自律ツール選択、外部フレームワークとの相互運用、工数削減率は対象外です。判定用MCP Serverは共通検索から受け取った規定データを評価します（本番でのデータ真正性保証は対象外）。承認待ちの状態はメモリ上のチェックポイントに保持し、永続化しません。
