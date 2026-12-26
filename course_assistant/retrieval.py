"""Page-bounded chunks and SQLite FTS5/BM25 keyword retrieval."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile


STOP_WORDS = frozenset('''a an the and or of to in on at for from with by as is are was were
be been being do does did how what which who why when where can could would should
this that these those it its my me i you your we our they their according course
slides supplied provided explain describe list name'''.split())


def chunk_spans(text: str, size: int = 180, overlap: int = 30):
    """Yield exact character ranges; never join text from different PDF pages."""
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError('Require chunk size > 0 and 0 <= overlap < size.')
    words = list(re.finditer(r'\S+', text))
    for start in range(0, len(words), size - overlap):
        end = min(start + size, len(words))
        yield words[start].start(), words[end - 1].end()
        if end == len(words):
            break


def build_index(pages_path: Path, index_path: Path, size=180, overlap=30) -> dict:
    # Validate parameters even if the input file contains no useful pages.
    list(chunk_spans('', size, overlap))
    payload = pages_path.read_bytes()
    pages = [json.loads(line) for line in payload.decode('utf-8').splitlines() if line.strip()]
    if not pages:
        raise ValueError('No page records found. Run scripts/prepare_data.py first.')
    seen = set()
    for page in pages:
        key = (page['source_file'], page['pdf_page'])
        if key in seen or not isinstance(page['pdf_page'], int) or page['pdf_page'] < 1:
            raise ValueError('Page records must have unique file/page pairs and positive page numbers.')
        seen.add(key)
    index_path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(suffix='.sqlite', dir=index_path.parent)
    os.close(handle)
    connection = None
    try:
        connection = sqlite3.connect(temporary)
        connection.execute('CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        connection.execute('''CREATE VIRTUAL TABLE chunks USING fts5(
            chunk_id UNINDEXED, source_file UNINDEXED, pdf_page UNINDEXED,
            char_start UNINDEXED, char_end UNINDEXED, text,
            tokenize='porter unicode61')''')
        count = skipped = 0
        for page in pages:
            text = page['text']
            # Keep the extraction report's threshold explicit and reproducible.
            if len(' '.join(text.split())) < 65:
                skipped += 1
                continue
            for start, end in chunk_spans(text, size, overlap):
                count += 1
                connection.execute('INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?)',
                                   (count, page['source_file'], page['pdf_page'], start, end, text[start:end]))
        if not count:
            raise ValueError('No searchable text remains after low-text filtering.')
        metadata = {
            'schema_version': 1, 'method': 'SQLite FTS5 BM25 / porter unicode61 / OR query',
            'pages_sha256': hashlib.sha256(payload).hexdigest(),
            'chunk_words': size, 'overlap_words': overlap,
            'page_count': len(pages), 'skipped_low_text_pages': skipped, 'chunk_count': count,
            'sqlite_version': sqlite3.sqlite_version,
        }
        connection.executemany('INSERT INTO metadata VALUES (?, ?)',
                               [(key, json.dumps(value)) for key, value in metadata.items()])
        connection.commit()
        connection.close()
        connection = None
        os.replace(temporary, index_path)
        return metadata
    finally:
        if connection is not None:
            connection.close()
        Path(temporary).unlink(missing_ok=True)


def query_terms(query: str) -> list[str]:
    if not query.strip():
        raise ValueError('Question is empty. Enter an English question.')
    if len(query) > 2000:
        raise ValueError('Question is too long (maximum 2000 characters).')
    # In a definition question 'mean by' and final 'mean' use a verb. Keep the noun in
    # 'mean and median', 'k-means', and even 'What does mean mean?'.
    if re.match(r'^\s*what\s+(?:does|do)\s+', query, re.IGNORECASE):
        if re.search(r'\bmean\s+by\b', query, re.IGNORECASE):
            query = re.sub(r'\bmean\s+by\b', ' ', query, count=1, flags=re.IGNORECASE)
        else:
            query = re.sub(r'\s+mean\s*[?.!？]*\s*$', '', query, flags=re.IGNORECASE)
    terms = list(dict.fromkeys(word.lower() for word in re.findall(r'[A-Za-z0-9]+', query)
                               if word.lower() not in STOP_WORDS))
    if not terms:
        raise ValueError('Enter an English keyword or a number. For Chinese questions, select vector search.')
    return terms


class SearchIndex:
    def __init__(self, path: Path, pages_path: Path | None = None):
        if not path.is_file():
            raise ValueError('Search index is missing. Run: python -m course_assistant build')
        self.connection = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
        self.connection.row_factory = sqlite3.Row
        try:
            self.metadata = {row['key']: json.loads(row['value'])
                             for row in self.connection.execute('SELECT key, value FROM metadata')}
            if self.metadata.get('schema_version') != 1:
                raise ValueError('Unsupported index version. Rebuild the index.')
            if pages_path is not None:
                digest = hashlib.sha256(pages_path.read_bytes()).hexdigest()
                if digest != self.metadata['pages_sha256']:
                    raise ValueError('Extracted pages changed. Rebuild the index before searching.')
        except Exception:
            self.connection.close()
            raise

    def __enter__(self):
        return self

    def close(self):
        self.connection.close()

    def __exit__(self, *_):
        self.close()

    def search(self, question: str, top_k: int = 5) -> list[dict]:
        if not 1 <= top_k <= 20:
            raise ValueError('top_k must be between 1 and 20.')
        # Strip user FTS syntax and use parameters; no SQL/FTS operators are accepted.
        match = ' OR '.join('"' + term + '"' for term in query_terms(question))
        rows = self.connection.execute('''SELECT chunk_id, source_file, pdf_page,
            char_start, char_end, text, bm25(chunks) AS rank
            FROM chunks WHERE chunks MATCH ? ORDER BY rank, rowid''', (match,))
        hits, seen = [], set()
        for row in rows:
            key = (row['source_file'], row['pdf_page'])
            if key in seen:
                continue
            seen.add(key)
            hit = dict(row)
            # FTS5 returns negative BM25 values: lower ranks are better.
            hit['score'] = -hit.pop('rank')
            hits.append(hit)
            if len(hits) == top_k:
                break
        return hits
