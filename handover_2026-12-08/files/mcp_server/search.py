"""業務データに依存しない検索・詳細取得。"""
import base64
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
    return {'dataset': dataset, 'documents': [{**{k: v for k, v in doc.items() if k not in ('detail', 'tags', 'source')}, 'matched_tags': score} for score, doc in hits[:limit]]}

def get_document(dataset: str, document_id: str) -> dict:
    if dataset not in DATA:
        raise ValueError('unknown dataset')
    for doc in DATA[dataset]:
        if doc['id']==document_id:
            return doc
    raise ValueError('unknown document')

def get_document_source(dataset: str, document_id: str) -> dict:
    """原文PDFと、根拠となる箇所（ページと引用文）を返す。"""
    doc = get_document(dataset, document_id)  # unknown IDs never reach the file system
    pdf = Path(__file__).with_name('pdf') / f"{doc['id']}.pdf"
    return {'id': doc['id'], 'title': doc['title'], **doc['source'], 'pdf_base64': base64.b64encode(pdf.read_bytes()).decode('ascii')}
