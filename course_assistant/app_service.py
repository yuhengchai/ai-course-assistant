"""UI-facing orchestration; no generation happens during retrieval."""
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid

from .demo import demo_paths
from .rag import DEFAULT_MODEL, answer_question, gemini_generate
from .retrieval import SearchIndex


class StudyService:
    def __init__(self, project: Path, encoder_factory):
        self.project = project
        self.encoder_factory = encoder_factory

    def paths(self, source):
        if source == 'demo':
            return demo_paths(self.project)
        if source == 'course':
            return (self.project / 'data/processed/pages.jsonl',
                    self.project / 'data/index/keyword.sqlite', self.project / 'data/index/vector.sqlite')
        raise ValueError('Unknown material source.')

    def retrieve(self, question, source='course', method='vector', top_k=3):
        pages, keyword, vector = self.paths(source)
        if method == 'keyword':
            with SearchIndex(keyword, pages) as index:
                return index.search(question, top_k)
        if method != 'vector':
            raise ValueError('Unknown retrieval method.')
        from .vector import VectorIndex
        encoder, lock = self.encoder_factory()
        with lock:
            with VectorIndex(vector, keyword, pages, encoder) as index:
                return index.search(question, top_k)

    def generate(self, question, hits, source, provider, model=None, allow_course_upload=False, api_key=None, english=False):
        model = (model or '').strip() or None
        if provider == 'codex':
            from .codex_provider import codex_generate
            generator = lambda payload: codex_generate(payload, model=model)
        elif provider == 'gemini':
            generator = lambda payload: gemini_generate(payload, api_key=api_key, model=model or DEFAULT_MODEL)
        else:
            raise ValueError('Unknown generation provider.')
        prompt = (self.project / 'prompts/rag_system.md').read_text(encoding='utf-8')
        if english:
            prompt += '\n请用英文写结论与限制，保留原文引文。\nWrite statements and limitations in English. Keep quotes verbatim.'
        result = answer_question(question, hits, prompt, source_kind=source,
            allow_course_upload=allow_course_upload, generate=generator)
        result['selected_provider'] = provider
        result['selected_model'] = model or ('codex_default' if provider == 'codex' else DEFAULT_MODEL)
        # A local write failure must not discard an already validated answer.
        try:
            self.save_local(result)
        except OSError:
            result['local_save_failed'] = True
        return result

    def save_local(self, record):
        folder = self.project / 'evaluation/results/ui'
        folder.mkdir(parents=True, exist_ok=True)
        name = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '_' + uuid.uuid4().hex[:8] + '.json'
        destination = folder / name
        partial = destination.with_suffix('.part')
        try:
            partial.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            partial.replace(destination)
        finally:
            partial.unlink(missing_ok=True)
