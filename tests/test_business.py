import unittest
from mcp_server.search import search_documents,get_document,get_document_source
from apps.app_a.business import draft as draft_a
from demo_snippets.app_b_business import draft as draft_b, evaluate
class Tests(unittest.TestCase):
    def test_a(self):
        docs=search_documents('多要素認証の導入要件','past_cases')['documents'];self.assertEqual(docs[0]['id'],'CASE-001');self.assertIn('CASE-001',draft_a('多要素認証',docs))
    def test_b(self):
        for q,expected in [('15万円のPC購入申請','部門長承認が必要'),('10万円のPC購入申請','部門長承認が必要'),('9万円のPC購入申請','金額条件による部門長承認は不要'),('150,000円のPC購入','部門長承認が必要'),('PC購入','保留')]:
            self.assertIn(expected,draft_b(q,search_documents(q,'company_rules')['documents']))
    def test_ambiguous_or_out_of_scope(self):
        for q in ('出張申請 12万円', '-15万円のPC購入', 'PC購入 ,円', 'PC購入 1,2円', 'PC購入 0円', 'PC購入 9万円か15万円'):
            with self.subTest(q=q):
                self.assertIn('保留',draft_b(q,search_documents(q,'company_rules')['documents']))

    def test_structured_review(self):
        for q,state,amount in [('15万円のPC購入申請','required',150000),('9万円のPC購入申請','not_required',90000),('PC購入','hold',None)]:
            with self.subTest(q=q):
                r=evaluate(q,search_documents(q,'company_rules')['documents'])
                self.assertEqual((r['status'],r['amount_yen']),(state,amount))
                if amount is not None:self.assertEqual(r['threshold_yen'],100000)
    def test_detail_is_fetched_separately(self):
        row=search_documents('多要素認証','past_cases')['documents'][0]
        self.assertNotIn('detail',row)
        self.assertIn('detail',get_document('past_cases',row['id']))

    def test_source_pdf(self):
        source=get_document_source('company_rules','RULE-001')
        self.assertEqual(source['page'],2)
        self.assertIn('100000円',source['quote'])
        self.assertTrue(source['pdf_base64'].startswith('JVBERi'))  # base64 of %PDF-
        self.assertNotIn('source',search_documents('PC購入','company_rules')['documents'][0])
        with self.assertRaises(ValueError):get_document_source('company_rules','../documents')

    def test_no_results(self):self.assertEqual(search_documents('宇宙船','past_cases')['documents'],[])
    def test_wrong_dataset(self):
        with self.assertRaises(ValueError):get_document('company_rules','CASE-001')
    def test_detail(self):self.assertIn('部門長',get_document('company_rules','RULE-001')['detail'])
    def test_limit(self):
        with self.assertRaises(ValueError):search_documents('購入','company_rules',0)
if __name__=='__main__':unittest.main()
