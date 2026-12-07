from shared.backend.config import AppConfig

def draft(query, docs):
    if not docs:
        return '関連事例が見つかりません。回答案は保留し、個別調査が必要です。'
    refs = '\n'.join(f"・{d['summary']}（{d['id']} {d['title']}）" for d in docs)
    return ('【回答案（スタブ）】\n'
            'ご要望の件につきまして、類似の対応実績をもとに、以下のとおりご提案いたします。\n\n'
            '1. 対応実績\n'
            f'{refs}\n\n'
            '2. 進め方\n'
            '上記の実績を踏まえ、対象範囲を確認したうえで、段階的な導入をご提案いたします。\n\n'
            '3. ご確認いただきたい事項\n'
            '・対象となるシステムと利用者の範囲\n'
            '・ご希望の導入時期\n'
            '・受入条件（完了と判断する基準）\n\n'
            '詳細はお打ち合わせのうえ、確定させていただきます。')

CONFIG = AppConfig('要件回答支援','past_cases','過去事例を根拠に回答案を作成する。',draft)
