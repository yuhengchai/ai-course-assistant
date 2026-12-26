import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
from unittest.mock import Mock
import unittest

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from course_assistant.retrieval import build_index
    from course_assistant.vector import E5Encoder, VectorIndex, build_vector_index, mean_pool_normalize


class FakeEncoder:
    """Deterministic vectors test plumbing only, not model semantic quality."""
    fingerprint = {'model_id': 'synthetic-test-encoder', 'dimension': 2}
    truncated_inputs = 0

    def encode(self, texts, kind):
        vectors = [[1.0, 0.0] if 'orchard' in text else [0.0, 1.0] for text in texts]
        return np.asarray(vectors, dtype=np.float32)


@unittest.skipIf(np is None, 'Optional vector dependencies are not installed')
class VectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.pages, self.keyword, self.vector = root / 'pages.jsonl', root / 'keyword.sqlite', root / 'vector.sqlite'
        self.rows = [
            {'source_file': 'synthetic.pdf', 'pdf_page': 1, 'text': 'orchard apples grow on trees. ' * 20},
            {'source_file': 'synthetic.pdf', 'pdf_page': 2, 'text': 'Sailing vessels cross deep blue oceans. ' * 20},
        ]
        self.pages.write_text(''.join(json.dumps(row) + '\n' for row in self.rows), encoding='utf-8')
        build_index(self.pages, self.keyword, size=20, overlap=5)
        self.encoder = FakeEncoder()
        build_vector_index(self.keyword, self.pages, self.vector, self.encoder)

    def index(self, encoder=None):
        return VectorIndex(self.vector, self.keyword, self.pages, encoder or self.encoder)

    def test_attention_mask_excludes_padding_and_normalizes(self):
        hidden = np.asarray([[[3., 0.], [0., 4.], [999., 999.]]], dtype=np.float32)
        actual = mean_pool_normalize(hidden, [[1, 1, 0]])
        np.testing.assert_allclose(actual, [[0.6, 0.8]], atol=1e-6)

    def test_zero_and_nonfinite_vectors_are_rejected(self):
        for hidden in [np.zeros((1, 1, 2)), np.full((1, 1, 2), np.nan)]:
            with self.assertRaises(ValueError):
                mean_pool_normalize(hidden, [[1]])

    def test_cosine_ranking_page_deduplication_and_original_spans(self):
        with self.index() as index:
            hits = index.search('orchard', top_k=2)
        self.assertEqual([hit['pdf_page'] for hit in hits], [1, 2])
        self.assertAlmostEqual(hits[0]['score'], 1.0)
        for hit in hits:
            original = self.rows[hit['pdf_page'] - 1]['text']
            self.assertEqual(hit['text'], original[hit['char_start']:hit['char_end']])

    def test_chinese_reaches_encoder_without_keyword_filtering(self):
        with self.index() as index:
            self.assertTrue(index.search('中文查询'))
            with self.assertRaises(ValueError):
                index.search(' ')
            with self.assertRaises(ValueError):
                index.search('orchard', top_k=21)

    def test_changed_chunk_configuration_invalidates_vector_index(self):
        build_index(self.pages, self.keyword, size=40, overlap=5)
        with self.assertRaisesRegex(ValueError, 'chunks changed'):
            self.index()

    def test_changed_model_identity_is_rejected(self):
        encoder = FakeEncoder()
        encoder.fingerprint = {'model_id': 'different-model', 'dimension': 2}
        with self.assertRaisesRegex(ValueError, 'Encoder differs'):
            self.index(encoder)

    def test_changed_extracted_text_is_rejected(self):
        self.pages.write_text(self.pages.read_text(encoding='utf-8') + '\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'pages changed'):
            self.index()

    def test_vector_output_cannot_overwrite_keyword_index(self):
        previous = self.keyword.read_bytes()
        with self.assertRaisesRegex(ValueError, 'must not overwrite'):
            build_vector_index(self.keyword, self.pages, self.keyword, self.encoder)
        self.assertEqual(previous, self.keyword.read_bytes())

    def test_encoder_counts_only_current_batch_sequence(self):
        encoder = E5Encoder.__new__(E5Encoder)
        encoder.tokenizer = Mock()
        encoder.session = Mock()
        encoder.session.run.return_value = [np.ones((1, 1, 2))]
        token = SimpleNamespace(ids=[1], attention_mask=[1], type_ids=[0], overflowing=[1])
        encoder.tokenizer.encode_batch.return_value = [token]
        encoder.encode(['one', 'two'], 'query', batch_size=1)
        self.assertEqual(encoder.truncated_inputs, 2)
        token.overflowing = []
        encoder.encode(['short'], 'passage')
        self.assertEqual(encoder.truncated_inputs, 0)

    def test_empty_vector_table_has_rebuild_hint(self):
        with sqlite3.connect(self.vector) as db:
            db.execute('DELETE FROM vectors')
        db.close()
        with self.assertRaisesRegex(ValueError, 'empty.*Rebuild'):
            self.index()

    def test_empty_keyword_table_preserves_vector_index(self):
        previous = self.vector.read_bytes()
        with sqlite3.connect(self.keyword) as db:
            db.execute('DELETE FROM chunks')
        db.close()
        with self.assertRaisesRegex(ValueError, 'empty.*Rebuild'):
            build_vector_index(self.keyword, self.pages, self.vector, self.encoder)
        self.assertEqual(self.vector.read_bytes(), previous)


if __name__ == '__main__':
    unittest.main()
