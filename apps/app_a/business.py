from shared.backend.config import AppConfig

def draft(query, docs):
    if not docs:
        return '関連事例が見つかりません。回答案は保留し、個別調査が必要です。'
    refs = '\n'.join(f"・{d['id']} {d['summary']}" for d in docs)
    return f'【回答案（スタブ）】\n要件「{query}」について、次の過去事例を参考に実施方法を検討します。適用範囲と受入条件は個別確認が必要です。\n\n【根拠】\n{refs}'

CONFIG = AppConfig('要件回答支援','past_cases','過去事例を根拠に回答案を作成する。',draft)
