import re
import unicodedata
from decimal import Decimal
from shared.backend.config import AppConfig

MONEY = re.compile(r"(?<![\d.,+−-])([+-]?\s*[\d,]+(?:\.\d+)?)\s*(万?)円")
HOLD = "【判定（スタブ）】保留：情報機器の購入目的と、単一の有効な購入金額を確認してください。"


def evaluate(query, docs):
    query = unicodedata.normalize("NFKC", query).replace("−", "-")
    rule = next((doc for doc in docs if doc["id"] == "RULE-001"), None)
    if not rule or "購入" not in query or not re.search(r"PC|パソコン|情報機器", query, re.I):
        return {"status":"hold", "verdict":"保留", "amount_yen":None, "threshold_yen":None, "rule_id":None, "summary":"", "next_action":HOLD}
    amounts = MONEY.findall(query)
    if len(amounts) != 1 or query.count("円") != 1:
        return {"status":"hold", "verdict":"保留", "amount_yen":None, "threshold_yen":None, "rule_id":None, "summary":"", "next_action":HOLD}
    value, unit = amounts[0]
    value = value.strip()
    if not re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", value) or len(value) > 16:
        return {"status":"hold", "verdict":"保留", "amount_yen":None, "threshold_yen":None, "rule_id":None, "summary":"", "next_action":HOLD}
    yen = Decimal(value.replace(",", "")) * (10000 if unit else 1)
    if yen <= 0 or yen != yen.to_integral_value():
        return {"status":"hold", "verdict":"保留", "amount_yen":None, "threshold_yen":None, "rule_id":None, "summary":"", "next_action":HOLD}
    threshold = rule["approval_threshold_yen"]
    verdict = "部門長承認が必要" if yen >= threshold else "金額条件による部門長承認は不要"
    return {"status": "required" if yen >= threshold else "not_required",
            "verdict": verdict, "amount_yen": int(yen), "threshold_yen": threshold,
            "rule_id": rule["id"], "summary": rule["summary"],
            "next_action": "購入目的と利用用途を明記してください。"}


def format_review(result):
    if result["status"] == "hold":
        return HOLD
    return (f"【判定（スタブ）】{result['verdict']}\n申請金額：{result['amount_yen']:,}円／承認基準：{result['threshold_yen']:,}円"
            f"\n【根拠】{result['rule_id']} {result['summary']}\n【次の対応】{result['next_action']}")


def draft(query, docs):
    return format_review(evaluate(query, docs))


CONFIG = AppConfig("社内申請レビュー", "company_rules", "情報機器の購入申請を架空の社内規定で判定する。", draft)
