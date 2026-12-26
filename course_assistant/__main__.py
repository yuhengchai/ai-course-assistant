import argparse
import json
import os
from pathlib import Path
import sqlite3

from .evaluation import evaluate
from .retrieval import SearchIndex, build_index, query_terms


def main():
    project = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description='Local retrieval and opt-in Gemini/Codex grounded answers.')
    parser.add_argument('--pages', type=Path, default=project / 'data/processed/pages.jsonl')
    parser.add_argument('--index', type=Path, default=project / 'data/index/keyword.sqlite')
    parser.add_argument('--vector-index', type=Path, default=project / 'data/index/vector.sqlite')
    parser.add_argument('--model-dir', type=Path, default=project / 'models/multilingual-e5-small')
    sub = parser.add_subparsers(dest='command', required=True)
    build = sub.add_parser('build', help='Split page text and build a local search index')
    build.add_argument('--chunk-words', type=int, default=180)
    build.add_argument('--overlap-words', type=int, default=30)
    sub.add_parser('build-vector', help='Embed existing keyword chunks with the pinned local model')
    sub.add_parser('prepare-demo', help='Build isolated indexes for original shareable sample text')
    ask = sub.add_parser('ask', help='Retrieve and generate a cited answer with a selected provider; demo source by default')
    ask.add_argument('question')
    ask.add_argument('--source', choices=['demo', 'course'], default='demo')
    ask.add_argument('--top-k', type=int, default=3)
    ask.add_argument('--dry-run', action='store_true', help='Preview exact request locally without API call')
    ask.add_argument('--allow-course-upload', action='store_true', help='Explicitly permit sending retrieved course excerpts')
    ask.add_argument('--json', action='store_true')
    ask.add_argument('--provider', choices=['gemini', 'codex'], default='gemini')
    ask.add_argument('--model', help='Gemini model ID or an accessible Codex model ID; omitted uses provider default')
    ask.set_defaults(method='vector')
    search = sub.add_parser('search', help='Find original passages for an English question')
    search.add_argument('question')
    search.add_argument('--top-k', type=int, default=5)
    search.add_argument('--json', action='store_true')
    search.add_argument('--method', choices=['keyword', 'vector'], default='keyword')
    evaluation = sub.add_parser('evaluate', help='Evaluate page recall on local labels')
    evaluation.add_argument('--questions', type=Path, default=project / 'evaluation/questions.local.csv')
    evaluation.add_argument('--split', choices=['dev', 'test'], default='dev')
    evaluation.add_argument('--top-k', type=int, default=5)
    evaluation.add_argument('--output', type=Path)
    evaluation.add_argument('--method', choices=['keyword', 'vector'], default='keyword')
    args = parser.parse_args()
    try:
        if args.command == 'ask':
            if not 1 <= args.top_k <= 5:
                raise ValueError('RAG top_k must be between 1 and 5.')
            if args.source == 'course' and not args.dry_run and not args.allow_course_upload:
                raise ValueError('Course data remain local. Review cloud permission before --allow-course-upload.')
            if not args.dry_run and args.provider == 'gemini' and not os.environ.get('GEMINI_API_KEY', '').strip():
                raise ValueError('GEMINI_API_KEY is not configured. Set it locally; never paste it into chat.')
            if args.source == 'demo':
                from .demo import demo_paths
                args.pages, args.index, args.vector_index = demo_paths(project)
        if args.command == 'build':
            print(json.dumps(build_index(args.pages, args.index, args.chunk_words, args.overlap_words), indent=2))
            return
        if args.command in ('build-vector', 'prepare-demo') or getattr(args, 'method', 'keyword') == 'vector':
            try:
                from .vector import E5Encoder, VectorIndex, build_vector_index
            except ImportError as exc:
                raise ValueError('Vector dependencies missing. Install requirements-vector.txt.') from exc
            encoder = E5Encoder(args.model_dir)
            if args.command == 'prepare-demo':
                from .demo import prepare_demo
                print(json.dumps(prepare_demo(project, encoder), indent=2))
                return
            if args.command == 'build-vector':
                print(json.dumps(build_vector_index(args.index, args.pages, args.vector_index, encoder), indent=2))
                return
            backend = VectorIndex(args.vector_index, args.index, args.pages, encoder)
        else:
            backend = SearchIndex(args.index, args.pages)
        with backend as index:
            if args.command == 'ask':
                from .rag import DEFAULT_MODEL, answer_question, gemini_generate, render_answer
                if args.provider == 'codex':
                    from .codex_provider import codex_generate
                    generator = lambda payload: codex_generate(payload, model=args.model)
                else:
                    generator = lambda payload: gemini_generate(payload, model=args.model or DEFAULT_MODEL)
                hits = index.search(args.question, args.top_k)
                prompt = (project / 'prompts/rag_system.md').read_text(encoding='utf-8')
                result = answer_question(args.question, hits, prompt,
                    source_kind=args.source, allow_course_upload=args.allow_course_upload,
                    dry_run=args.dry_run,
                    generate=generator)
                result['selected_provider'] = args.provider
                result['selected_model'] = args.model or (DEFAULT_MODEL if args.provider == 'gemini' else 'codex_default')
                folder = project / 'evaluation/results/rag'
                folder.mkdir(parents=True, exist_ok=True)
                output = folder / ('pending_request.json' if args.dry_run else 'latest_answer.json')
                output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
                print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else render_answer(result))
                print(f'Local record: {output.resolve()}')
            elif args.command == 'search':
                hits = index.search(args.question, args.top_k)
                if args.json:
                    print(json.dumps({'question': args.question, 'method': args.method,
                                      'results': hits, 'warning': 'Passages only; not an answer or proof of answerability.'},
                                     ensure_ascii=False, indent=2))
                else:
                    print('Original passages only. Ranking scores are not confidence probabilities.')
                    print('Method:', args.method)
                    if args.method == 'keyword':
                        print('Search terms:', ', '.join(query_terms(args.question)))
                    if not hits:
                        print('No matches. This does not prove the answer is absent from the source.')
                    for rank, hit in enumerate(hits, 1):
                        print(f"\n[{rank}] {hit['source_file']} | PDF page {hit['pdf_page']} | score {hit['score']:.4f}")
                        print(hit['text'])
            else:
                report = evaluate(index, args.questions, args.split, args.top_k)
                output = args.output or project / f'evaluation/results/{args.split}{"_vector" if args.method == "vector" else ""}.json'
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
                print(json.dumps({key: value for key, value in report.items() if key != 'results'},
                                 ensure_ascii=False, indent=2))
                print(f'Local report: {output.resolve()}')
    except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
        parser.exit(1, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
