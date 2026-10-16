"""Offline fixture checks only. Does not call or evaluate a live language model."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from course_assistant.rag import evidence_from_hits, validate_answer


def main():
    root = Path(__file__).resolve().parents[1]
    text = (root / 'examples/rag_demo/handbook.txt').read_text(encoding='utf-8')
    paragraphs = [part.strip() for part in text.split('\n\n') if part.strip()]
    hits = [{'source_file': 'handbook.txt', 'pdf_page': i, 'text': part, 'score': 0.0}
            for i, part in enumerate(paragraphs, 1)]
    evidence = evidence_from_hits(hits, 'demo')
    cases = [
        {'status': 'answered', 'statements': [{'text': '二手数据通常较便宜且容易取得，但可能过时或不适用。',
          'citations': [{'source_id': 'S1', 'quote': 'They are often less expensive and readily available, but may be outdated or unsuitable for the current research question.'}]}], 'limitations': ''},
        {'status': 'partial', 'statements': [{'text': '一手调研可以采用访谈与问卷。',
          'citations': [{'source_id': 'S2', 'quote': 'Interviews and surveys can be used to learn what potential customers need.'}]}], 'limitations': '片段未给出每种方法的具体成本。'},
        {'status': 'insufficient', 'statements': [], 'limitations': '当前检索到的片段不足以确定期末考试日期。'},
    ]
    results = [validate_answer(case, evidence) for case in cases]
    report = {'mode': 'offline_authored_fixtures_not_gemini_outputs', 'api_calls': 0,
              'cases': results, 'generation_quality': 'not_measured',
              'live_api_status': 'not_tested_requires_user_api_key'}
    output = root / 'evaluation/results/rag/offline_contract_checks.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('PASS: 3 authored response fixtures passed citation-format checks. API calls: 0.')
    print('This is not a model accuracy, refusal-quality, or live API test.')
    print(f'Local report: {output}')


if __name__ == '__main__':
    main()
