"""Evaluate page retrieval against local reference labels without generating answers."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import statistics
from time import perf_counter
from typing import Protocol


class RetrievalBackend(Protocol):
    metadata: dict

    def search(self, question: str, top_k: int = 5) -> list[dict]: ...


def evaluate(index: RetrievalBackend, questions_path: Path, split='dev', top_k=5) -> dict:
    if not 1 <= top_k <= 20:
        raise ValueError('top_k must be between 1 and 20.')
    with questions_path.open(encoding='utf-8-sig', newline='') as stream:
        questions = [row for row in csv.DictReader(stream) if row['split'] == split]
    if not questions:
        raise ValueError(f'No questions found for split {split}.')
    results = []
    for row in questions:
        expected = {(ref['source_file'], ref['pdf_page']) for ref in json.loads(row['relevant_pages'])}
        is_unanswerable = row['question_type'] == 'unanswerable'
        if bool(expected) == is_unanswerable:
            raise ValueError(f"Invalid relevance labels for {row['question_id']}")
        started = perf_counter()
        error = None
        try:
            hits = index.search(row['question'], top_k)
        except ValueError as exc:
            hits, error = [], str(exc)
        elapsed = (perf_counter() - started) * 1000
        found = {(hit['source_file'], hit['pdf_page']) for hit in hits}
        results.append({
            'question_id': row['question_id'], 'question': row['question'],
            'question_type': row['question_type'], 'annotation_status': row['annotation_status'],
            'recall_at_k': len(expected & found) / len(expected) if expected else None,
            'latency_ms': elapsed, 'error': error,
            'expected_pages': [{'source_file': file, 'pdf_page': page} for file, page in sorted(expected)],
            'retrieved_pages': [{'source_file': hit['source_file'], 'pdf_page': hit['pdf_page'],
                                 'score': hit['score']} for hit in hits],
        })
    answerable = [row for row in results if row['recall_at_k'] is not None]
    no_answer = [row for row in results if row['question_type'] == 'unanswerable']
    recalls = [row['recall_at_k'] for row in answerable]
    pending_annotations = sum(row['annotation_status'] != 'reviewed' for row in questions)
    limitations = []
    if pending_annotations:
        limitations.append(f'{pending_annotations} question labels are not marked reviewed.')
    limitations.extend([
        'The 20-question dataset is small and does not establish general retrieval performance.',
        'Page retrieval is not answer correctness.',
        'Returned candidates do not establish answerability; no abstention classifier exists.',
        'Keyword baseline does not translate Chinese questions; vector quality must be measured.',
    ])
    return {
        'split': split, 'top_k': top_k, 'question_count': len(results),
        'answerable_count': len(answerable),
        'macro_page_recall_at_k': statistics.mean(recalls) if recalls else None,
        'all_required_pages_found_count': sum(value == 1 for value in recalls),
        'unanswerable_count': len(no_answer),
        'unanswerable_with_candidates_count': sum(bool(row['retrieved_pages']) for row in no_answer),
        'mean_query_latency_ms': statistics.mean(row['latency_ms'] for row in results),
        'annotation_status_counts': dict(Counter(row['annotation_status'] for row in questions)),
        'questions_sha256': hashlib.sha256(questions_path.read_bytes()).hexdigest(),
        'index_metadata': index.metadata,
        'metric_definition': 'Mean over answerable questions of distinct labeled pages found in the first k distinct result pages / all labeled pages. Unsupported-language questions count as zero.',
        'latency_scope': 'Single-run search only, including query tokenization; excludes loading index, extraction, and build. Not a production latency benchmark.',
        'limitations': limitations,
        'results': results,
    }
