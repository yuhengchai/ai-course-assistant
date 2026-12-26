"""Pinned local E5 embeddings and exact cosine search over existing chunks."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile

import numpy as np

from .retrieval import SearchIndex

MODEL_ID = 'intfloat/multilingual-e5-small'
REVISION = '614241f622f53c4eeff9890bdc4f31cfecc418b3'
MODEL_SHA256 = 'ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665'
TOKENIZER_SHA256 = '0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39'


def file_digest(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def mean_pool_normalize(hidden, attention_mask):
    mask = np.asarray(attention_mask, dtype=np.float32)[..., None]
    pooled = (hidden * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1)
    norms = np.linalg.norm(pooled, axis=1, keepdims=True)
    if not np.isfinite(pooled).all() or np.any(norms <= 0):
        raise ValueError('Model produced invalid or zero embeddings.')
    return (pooled / norms).astype(np.float32)


class E5Encoder:
    """CPU only, local paths only, no remote code loading or automatic downloads."""
    def __init__(self, model_dir: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        required = {'onnx/model.onnx': MODEL_SHA256, 'tokenizer.json': TOKENIZER_SHA256}
        for name, expected in required.items():
            path = model_dir / name
            if not path.is_file():
                raise ValueError('Local embedding model missing. Run scripts/download_embedding_model.py.')
            if file_digest(path) != expected:
                raise ValueError(f'Model checksum mismatch: {name}. Re-download the pinned model.')
        self.fingerprint = {'model_id': MODEL_ID, 'revision': REVISION,
                            'onnx_sha256': MODEL_SHA256, 'tokenizer_sha256': TOKENIZER_SHA256,
                            'pooling': 'attention-masked mean, L2 normalized',
                            'query_prefix': 'query: ', 'passage_prefix': 'passage: ',
                            'max_tokens': 512, 'dimension': 384}
        self.tokenizer = Tokenizer.from_file(str(model_dir / 'tokenizer.json'))
        self.tokenizer.enable_truncation(max_length=512)
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id('<pad>'), pad_token='<pad>')
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(model_dir / 'onnx/model.onnx'),
                                            sess_options=options, providers=['CPUExecutionProvider'])
        self.truncated_inputs = 0

    def encode(self, texts: list[str], kind: str, batch_size=8):
        if kind not in ('query', 'passage'):
            raise ValueError('Embedding kind must be query or passage.')
        if batch_size < 1:
            raise ValueError('batch_size must be positive.')
        # Count only the current call, even when reusing the encoder for another index.
        self.truncated_inputs = 0
        if not texts:
            return np.empty((0, 384), dtype=np.float32)
        batches = []
        for start in range(0, len(texts), batch_size):
            encoded = self.tokenizer.encode_batch([
                f'{kind}: ' + ' '.join(text.split()) for text in texts[start:start + batch_size]])
            self.truncated_inputs += sum(bool(item.overflowing) for item in encoded)
            inputs = {
                'input_ids': np.asarray([item.ids for item in encoded], dtype=np.int64),
                'attention_mask': np.asarray([item.attention_mask for item in encoded], dtype=np.int64),
                'token_type_ids': np.asarray([item.type_ids for item in encoded], dtype=np.int64),
            }
            hidden = self.session.run(['last_hidden_state'], inputs)[0]
            batches.append(mean_pool_normalize(hidden, inputs['attention_mask']))
        return np.concatenate(batches)


def build_vector_index(keyword_path: Path, pages_path: Path, destination: Path, encoder) -> dict:
    if destination.resolve() == keyword_path.resolve():
        raise ValueError('Vector index must not overwrite the keyword index.')
    with SearchIndex(keyword_path, pages_path) as keyword:
        chunks = [dict(row) for row in keyword.connection.execute(
            'SELECT chunk_id, source_file, pdf_page, char_start, char_end, text FROM chunks ORDER BY rowid')]
        base_metadata = keyword.metadata
    if not chunks:
        raise ValueError('Keyword index is empty. Rebuild it before building vectors.')
    vectors = encoder.encode([row['text'] for row in chunks], 'passage')
    if vectors.shape != (len(chunks), encoder.fingerprint['dimension']):
        raise ValueError('Embedding count or dimension does not match chunks.')
    if not np.isfinite(vectors).all() or not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4):
        raise ValueError('Passage embeddings must be finite unit vectors.')
    metadata = {
        'schema_version': 1, 'method': 'multilingual E5 ONNX CPU / exact cosine / page deduplication',
        'pages_sha256': base_metadata['pages_sha256'],
        'keyword_index_sha256': file_digest(keyword_path),
        'chunk_count': len(chunks), 'chunk_words': base_metadata['chunk_words'],
        'overlap_words': base_metadata['overlap_words'],
        'encoder': encoder.fingerprint, 'truncated_passage_inputs': encoder.truncated_inputs,
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(suffix='.sqlite', dir=destination.parent)
    os.close(handle)
    connection = None
    try:
        connection = sqlite3.connect(temporary)
        connection.execute('CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        connection.execute('''CREATE TABLE vectors (
            chunk_id INTEGER PRIMARY KEY, source_file TEXT, pdf_page INTEGER,
            char_start INTEGER, char_end INTEGER, text TEXT, embedding BLOB)''')
        for row, vector in zip(chunks, vectors):
            connection.execute('INSERT INTO vectors VALUES (?, ?, ?, ?, ?, ?, ?)',
                               (int(row['chunk_id']), row['source_file'], int(row['pdf_page']),
                                int(row['char_start']), int(row['char_end']), row['text'],
                                vector.astype('<f4').tobytes()))
        connection.executemany('INSERT INTO metadata VALUES (?, ?)',
                               [(key, json.dumps(value)) for key, value in metadata.items()])
        connection.commit()
        connection.close()
        connection = None
        os.replace(temporary, destination)
        return metadata
    finally:
        if connection is not None:
            connection.close()
        Path(temporary).unlink(missing_ok=True)


class VectorIndex:
    def __init__(self, path: Path, keyword_path: Path, pages_path: Path, encoder):
        if not path.is_file():
            raise ValueError('Vector index missing. Run: python -m course_assistant build-vector')
        connection = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
        connection.row_factory = sqlite3.Row
        try:
            self.metadata = {row['key']: json.loads(row['value'])
                             for row in connection.execute('SELECT key, value FROM metadata')}
            if self.metadata.get('schema_version') != 1:
                raise ValueError('Unsupported vector index version. Rebuild it.')
            if file_digest(pages_path) != self.metadata['pages_sha256']:
                raise ValueError('Extracted pages changed. Rebuild keyword and vector indexes.')
            if file_digest(keyword_path) != self.metadata['keyword_index_sha256']:
                raise ValueError('Keyword chunks changed. Rebuild the vector index.')
            if encoder.fingerprint != self.metadata['encoder']:
                raise ValueError('Encoder differs from indexed embeddings. Rebuild the vector index.')
            rows = connection.execute('SELECT * FROM vectors ORDER BY chunk_id').fetchall()
            if not rows:
                raise ValueError('Vector index is empty. Rebuild the vector index.')
            dimension = encoder.fingerprint['dimension']
            if any(not isinstance(row['embedding'], bytes) or len(row['embedding']) != 4 * dimension for row in rows):
                raise ValueError('Invalid stored embedding dimensions.')
            self.chunks = [{key: row[key] for key in row.keys() if key != 'embedding'} for row in rows]
            self.embeddings = np.stack([np.frombuffer(row['embedding'], dtype='<f4') for row in rows])
            if self.embeddings.shape != (self.metadata['chunk_count'], encoder.fingerprint['dimension']):
                raise ValueError('Invalid stored embedding dimensions.')
            self.encoder = encoder
        finally:
            connection.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def search(self, question: str, top_k=5):
        if not question.strip() or len(question) > 2000:
            raise ValueError('Question must contain 1 to 2000 characters.')
        if not 1 <= top_k <= 20:
            raise ValueError('top_k must be between 1 and 20.')
        query = self.encoder.encode([question], 'query')[0]
        similarities = self.embeddings @ query
        order = np.argsort(-similarities, kind='stable')
        hits, seen = [], set()
        for index in order:
            row = self.chunks[index]
            key = (row['source_file'], row['pdf_page'])
            if key not in seen:
                seen.add(key)
                hits.append({**row, 'score': float(similarities[index])})
                if len(hits) == top_k:
                    break
        return hits
