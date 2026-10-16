"""Compare reports only when questions, source pages, split and k agree."""
import json
from pathlib import Path


def compare(keyword, vector):
    for key in ('questions_sha256', 'split', 'top_k', 'question_count'):
        if keyword[key] != vector[key]:
            raise ValueError(f'Cannot compare reports with different {key}')
    for key in ('pages_sha256', 'chunk_words', 'overlap_words', 'chunk_count'):
        if keyword['index_metadata'][key] != vector['index_metadata'][key]:
            raise ValueError(f'Cannot compare reports with different source/chunk {key}')
    before = {row['question_id']: row for row in keyword['results']}
    after = {row['question_id']: row for row in vector['results']}
    if before.keys() != after.keys():
        raise ValueError('Question ID sets differ')
    changes = []
    for qid, row in before.items():
        a, b = row['recall_at_k'], after[qid]['recall_at_k']
        if a is not None and a != b:
            changes.append({'question_id': qid, 'keyword_recall': a, 'vector_recall': b})
    return {'split': keyword['split'], 'questions_sha256': keyword['questions_sha256'],
            'keyword_page_recall_at_5': keyword['macro_page_recall_at_k'],
            'vector_page_recall_at_5': vector['macro_page_recall_at_k'],
            'changed_questions': changes,
            'vector_incomplete_questions': [row['question_id'] for row in vector['results']
                                             if row['recall_at_k'] is not None and row['recall_at_k'] < 1],
            'limitations': 'AI draft page labels, small dev set, no generated-answer evaluation.'}


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1] / 'evaluation/results'
    keyword = json.loads((root / 'dev.json').read_text(encoding='utf-8'))
    vector = json.loads((root / 'dev_vector.json').read_text(encoding='utf-8'))
    result = compare(keyword, vector)
    (root / 'comparison.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
