"""Three original sample cases. Preview by default; --live invokes the selected provider."""
import argparse
import csv
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from course_assistant.demo import demo_paths
from course_assistant.rag import DEFAULT_MODEL, answer_question, gemini_generate
from course_assistant.vector import E5Encoder, VectorIndex


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='Send original demo excerpts to the selected provider')
    parser.add_argument('--provider', choices=['gemini', 'codex'], default='gemini')
    parser.add_argument('--model')
    parser.add_argument('--case-id', action='append', help='Run only the selected original sample case(s)')
    args = parser.parse_args()
    if args.live and args.provider == 'gemini' and not os.environ.get('GEMINI_API_KEY', '').strip():
        parser.exit(1, 'GEMINI_API_KEY is missing. No requests were made.\n')
    project = Path(__file__).resolve().parents[1]
    with (project / 'examples/rag_demo/review_template.csv').open(encoding='utf-8', newline='') as stream:
        cases = list(csv.DictReader(stream))
    if args.case_id:
        selected = set(args.case_id)
        known = {row['case_id'] for row in cases}
        if selected - known:
            parser.exit(1, 'Unknown case ID. No requests were made.\n')
        cases = [row for row in cases if row['case_id'] in selected]
    if args.provider == 'codex':
        from course_assistant.codex_provider import codex_generate
        generator = lambda payload: codex_generate(payload, model=args.model)
    else:
        generator = lambda payload: gemini_generate(payload, model=args.model or DEFAULT_MODEL)
    pages, keyword, vector = demo_paths(project)
    encoder = E5Encoder(project / 'models/multilingual-e5-small')
    prompt = (project / 'prompts/rag_system.md').read_text(encoding='utf-8')
    results = []
    attempted = 0
    with VectorIndex(vector, keyword, pages, encoder) as index:
        for case in cases:
            hits = index.search(case['question'], 3)
            if args.live:
                attempted += 1
            try:
                result = answer_question(case['question'], hits, prompt, source_kind='demo',
                                         dry_run=not args.live, generate=generator)
                results.append({'case_id': case['case_id'], 'expected_status': case['expected_status'],
                                'result': result,
                                'status_matches_expected': result['answer']['status'] == case['expected_status'] if args.live else None})
            except ValueError as exc:
                results.append({'case_id': case['case_id'], 'error': str(exc)})
    report = {
        'mode': f'live_{args.provider}_demo' if args.live else 'dry_run_no_api_call',
        'selected_provider': args.provider,
        'source': 'original_shareable_demo_only', 'generation_call_attempts': attempted,
        'case_count': len(cases),
        'valid_generated_answer_count': sum('result' in row for row in results) if args.live else None,
        'expected_status_match_count': sum(row.get('status_matches_expected') is True for row in results) if args.live else None,
        'answer_accuracy': 'not_automatically_measured_requires_human_review',
        'citation_entailment': 'not_automatically_measured_requires_human_review',
        'results': results,
    }
    folder = project / 'evaluation/results/rag'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (f'demo_live_evaluation_{args.provider}.json' if args.live else 'demo_evaluation_preview.json')
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f"Mode: {report['mode']}; cases: {len(cases)}; generation call attempts: {attempted}.")
    print('Generation correctness and semantic citation support require manual review.')
    print(f'Local report: {path}')


if __name__ == '__main__':
    main()
