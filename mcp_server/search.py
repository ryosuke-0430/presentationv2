"""業務データに依存しない検索・詳細取得。"""
import json
from pathlib import Path
DATA = json.loads(Path(__file__).with_name('documents.json').read_text(encoding='utf-8'))

def search_documents(query: str, dataset: str, limit: int = 3) -> dict:
    if dataset not in DATA:
        raise ValueError('unknown dataset')
    if not 1 <= limit <= 10:
        raise ValueError('limit must be 1–10')
    q = query.casefold().strip()
    hits = []
    for doc in DATA[dataset]:
        score = sum(tag.casefold() in q for tag in doc['tags'])
        if score:
            hits.append((score,doc))
    hits.sort(key=lambda h: (-h[0],h[1]['id']))
    return {'dataset': dataset, 'documents': [{**{k: v for k, v in doc.items() if k not in ('detail', 'tags')}, 'matched_tags': score} for score, doc in hits[:limit]]}

def get_document(dataset: str, document_id: str) -> dict:
    if dataset not in DATA:
        raise ValueError('unknown dataset')
    for doc in DATA[dataset]:
        if doc['id']==document_id:
            return doc
    raise ValueError('unknown document')
