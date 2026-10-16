"""Prepare isolated retrieval indexes from shareable original sample paragraphs."""
import hashlib
import json
from pathlib import Path

from .retrieval import build_index


def demo_paths(project: Path):
    return (project / 'data/processed/demo_pages.jsonl',
            project / 'data/index/demo_keyword.sqlite', project / 'data/index/demo_vector.sqlite')


def prepare_demo(project: Path, encoder):
    from .vector import build_vector_index
    source = project / 'examples/rag_demo/handbook.txt'
    paragraphs = [part.strip() for part in source.read_text(encoding='utf-8').split('\n\n') if part.strip()]
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    pages, keyword, vector = demo_paths(project)
    pages.parent.mkdir(parents=True, exist_ok=True)
    # pdf_page is the retrieval engine's internal position key. For this text-only
    # sample it means paragraph number; RAG renders it explicitly as a paragraph.
    records = [{'source_file': source.name, 'pdf_page': i, 'text': text,
                'source_sha256': digest, 'location_kind': 'paragraph'}
               for i, text in enumerate(paragraphs, 1)]
    pages.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in records), encoding='utf-8')
    build_index(pages, keyword)
    return build_vector_index(keyword, pages, vector, encoder)
