"""Stage 1 of App B: no business logic yet.
Only the shared search, wired to the company rules."""
from shared.backend.config import AppConfig
from shared.backend.server import create_app

CONFIG = AppConfig("社内申請レビュー", "company_rules", "社内規定を検索する。",
                   lambda query, docs: "関連する社内規定を表示しました。")
app = create_app(CONFIG)  # default Workflow: the same search -> draft as App A
