import csv
import json
from pathlib import Path
import tempfile
import unittest

from course_assistant.evaluation import evaluate
from course_assistant.retrieval import SearchIndex, build_index, chunk_spans, query_terms


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.pages = root / 'pages.jsonl'
        self.index = root / 'index.sqlite'
        # Original synthetic text, unrelated to restricted course materials.
        self.records = [
            {'source_file': 'sample.pdf', 'pdf_page': 1,
             'text': 'Environmental scanning examines external and internal conditions before decisions. ' * 12},
            {'source_file': 'sample.pdf', 'pdf_page': 2,
             'text': 'Marketing surveys gather customer preferences. Interviews gather fresh research data. ' * 12},
            {'source_file': 'sample.pdf', 'pdf_page': 3, 'text': 'End'},
        ]
        self.pages.write_text(''.join(json.dumps(row) + '\n' for row in self.records), encoding='utf-8')
        build_index(self.pages, self.index, size=30, overlap=5)

    def test_chunks_cover_exact_source_text_with_overlap(self):
        text = '  ' + '\n'.join(f'word{i}' for i in range(65)) + '  '
        spans = list(chunk_spans(text, size=30, overlap=5))
        chunks = [text[start:end].split() for start, end in spans]
        self.assertEqual(chunks[0][-5:], chunks[1][:5])
        self.assertEqual({word for chunk in chunks for word in chunk}, set(text.split()))
        self.assertTrue(all(len(chunk) <= 30 for chunk in chunks))
        self.assertEqual(list(chunk_spans('')), [])
        with self.assertRaises(ValueError):
            list(chunk_spans(text, size=30, overlap=30))

    def test_returns_correct_page_and_exact_quote_without_duplicate_pages(self):
        with SearchIndex(self.index, self.pages) as index:
            hits = index.search('What is environmental scanning?')
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]['pdf_page'], 1)
            hit = hits[0]
            self.assertEqual(hit['text'], self.records[0]['text'][hit['char_start']:hit['char_end']])

    def test_english_stemming(self):
        with SearchIndex(self.index) as index:
            self.assertEqual(index.search('interview')[0]['pdf_page'], 2)

    def test_query_syntax_is_not_executed_and_index_stays_usable(self):
        with SearchIndex(self.index) as index:
            index.search('scanning"; DROP TABLE chunks; -- OR NOT (')
            self.assertEqual(index.search('scanning')[0]['pdf_page'], 1)

    def test_empty_unknown_and_chinese_queries(self):
        with SearchIndex(self.index) as index:
            self.assertEqual(index.search('zxqvnonexistentterm'), [])
            for query in ['', '什么是市场研究？', 'the and or']:
                with self.assertRaises(ValueError):
                    index.search(query)
            with self.assertRaises(ValueError):
                index.search('marketing', top_k=0)

    def test_changed_source_requires_rebuild(self):
        self.pages.write_text(self.pages.read_text(encoding='utf-8') + '\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'changed'):
            SearchIndex(self.index, self.pages)

    def test_failed_rebuild_preserves_previous_index(self):
        previous = self.index.read_bytes()
        self.pages.write_text(json.dumps(self.records[2]), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'No searchable'):
            build_index(self.pages, self.index)
        self.assertEqual(previous, self.index.read_bytes())

    def test_evaluation_counts_unsupported_questions_and_separates_unanswerable(self):
        questions = self.index.parent / 'questions.csv'
        with questions.open('w', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=['question_id', 'question', 'question_type',
                'split', 'relevant_pages', 'annotation_status'])
            writer.writeheader()
            for qid, question, kind, refs in [
                ('A', 'scanning surveys', 'multi_passage', [1, 2]),
                ('B', '什么是市场研究？', 'single_passage', [2]),
                ('C', 'zxqvnonexistentterm', 'unanswerable', []),
            ]:
                writer.writerow({'question_id': qid, 'question': question, 'question_type': kind,
                    'split': 'dev', 'relevant_pages': json.dumps([
                        {'source_file': 'sample.pdf', 'pdf_page': page} for page in refs]),
                    'annotation_status': 'synthetic'})
        with SearchIndex(self.index) as index:
            report = evaluate(index, questions)
        self.assertEqual(report['answerable_count'], 2)
        self.assertEqual(report['macro_page_recall_at_k'], 0.5)
        self.assertEqual(report['unanswerable_count'], 1)
        self.assertEqual(report['unanswerable_with_candidates_count'], 0)

    def test_technical_terms_and_definition_questions(self):
        self.assertEqual(query_terms('mean and median'), ['mean', 'median'])
        self.assertEqual(query_terms('k-means'), ['k', 'means'])
        self.assertEqual(query_terms('What does mean mean?'), ['mean'])
        self.assertEqual(query_terms('What does the author mean by variance?'), ['author', 'variance'])
        self.assertEqual(query_terms('What does variance mean?'), ['variance'])
        with self.assertRaisesRegex(ValueError, 'vector search'):
            query_terms('中文')

    def test_search_single_letters_and_numbers(self):
        page = dict(self.records[0], text='Use R to calculate the mean in 2026. ' * 4)
        self.pages.write_text(json.dumps(page), encoding='utf-8')
        build_index(self.pages, self.index)
        with SearchIndex(self.index) as index:
            for query in ('mean', 'R', '2026'):
                self.assertEqual(index.search(query)[0]['pdf_page'], page['pdf_page'])


if __name__ == '__main__':
    unittest.main()
