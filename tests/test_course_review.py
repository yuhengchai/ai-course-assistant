import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.prepare_course_review import export_review


class CourseReviewTests(unittest.TestCase):
    def fixture(self, root):
        pages = root / 'data/processed'
        pages.mkdir(parents=True)
        text = 'Original synthetic passage used to check citation provenance.'
        (pages / 'pages.jsonl').write_text(json.dumps({
            'source_file': 'synthetic.pdf', 'pdf_page': 1, 'text': text}), encoding='utf-8')
        folder = root / 'evaluation/results/ui'
        folder.mkdir(parents=True)
        source = {'source_id': 'S1', 'source_file': 'synthetic.pdf',
                  'location': {'kind': 'pdf_page', 'number': 1}, 'text': text}
        record = {'mode': 'generated', 'source': 'course', 'question': 'Synthetic question',
                  'evidence': [source], 'answer': {'status': 'answered', 'limitations': '',
                  'statements': [{'text': 'Synthetic claim; not a human score.',
                  'citations': [{k: source[k] for k in ('source_id', 'source_file', 'location')} | {'quote': text}]}]}}
        path = folder / 'synthetic.json'
        path.write_text(json.dumps(record), encoding='utf-8')
        return path, record

    def test_export_preserves_existing_review_and_never_invents_accuracy(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            first, summary = export_review(root)
            self.assertEqual(summary['statements_passing_quote_provenance'], 1)
            self.assertIsNone(summary['answer_accuracy'])
            self.assertEqual(summary['human_reviewed'], 0)
            self.assertEqual(summary['generation_calls'], 0)
            (first / 'review.csv').write_text('reviewer entered a score', encoding='utf-8')
            second, _ = export_review(root)
            self.assertNotEqual(first, second)
            self.assertEqual((first / 'review.csv').read_text(encoding='utf-8'), 'reviewer entered a score')

    def test_fabricated_quote_or_source_location_fails_local_check(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path, record = self.fixture(root)
            ref = record['answer']['statements'][0]['citations'][0]
            for field, value in [('quote', 'This quote was invented and is absent.'),
                                 ('source_file', 'different.pdf')]:
                with self.subTest(field=field):
                    original = ref[field]
                    ref[field] = value
                    path.write_text(json.dumps(record), encoding='utf-8')
                    _, summary = export_review(root)
                    self.assertEqual(summary['statements_passing_quote_provenance'], 0)
                    ref[field] = original

    def test_insufficient_answer_keeps_a_review_row(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path, record = self.fixture(root)
            record['answer'] = {'status': 'insufficient', 'statements': [], 'limitations': 'No evidence.'}
            path.write_text(json.dumps(record), encoding='utf-8')
            folder, summary = export_review(root)
            self.assertEqual(summary['statements'], 0)
            self.assertIn('Synthetic question', (folder / 'review.csv').read_text(encoding='utf-8-sig'))
