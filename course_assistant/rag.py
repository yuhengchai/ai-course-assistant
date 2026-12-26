"""Grounded generation with strict citation structure checks, not entailment verification."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from time import perf_counter
import urllib.error
import urllib.request

DEFAULT_MODEL = 'gemini-3.8-flash'
SCHEMA = {
    'type': 'object',
    'properties': {
        'status': {'type': 'string', 'enum': ['answered', 'partial', 'insufficient']},
        'statements': {'type': 'array', 'items': {
            'type': 'object', 'properties': {
                'text': {'type': 'string'},
                'citations': {'type': 'array', 'items': {
                    'type': 'object', 'properties': {
                        'source_id': {'type': 'string'}, 'quote': {'type': 'string'}},
                    'required': ['source_id', 'quote']}},
            }, 'required': ['text', 'citations']}},
        'limitations': {'type': 'string'},
    }, 'required': ['status', 'statements', 'limitations'],
}


def evidence_from_hits(hits, source_kind='course'):
    return [{
        'source_id': f'S{index}', 'source_file': hit['source_file'],
        'location': {'kind': 'paragraph' if source_kind == 'demo' else 'pdf_page',
                     'number': int(hit['pdf_page'])},
        'text': hit['text'], 'retrieval_score': hit['score'],
    } for index, hit in enumerate(hits, 1)]


def build_request(question, evidence, system_prompt):
    if not question.strip() or len(question) > 2000:
        raise ValueError('Question must contain 1 to 2000 characters.')
    if len(evidence) > 5:
        raise ValueError('RAG context is limited to five excerpts per request.')
    # Send no original file paths, page metadata, corpus, answer labels or keys in the body.
    content = {'question': question,
               'evidence': [{'source_id': row['source_id'], 'text': row['text']} for row in evidence]}
    if sum(len(row['text']) for row in evidence) > 20000:
        raise ValueError('Retrieved context exceeds the 20000-character request limit.')
    return {
        'systemInstruction': {'parts': [{'text': system_prompt}]},
        'contents': [{'role': 'user', 'parts': [{'text': json.dumps(content, ensure_ascii=False)}]}],
        'generationConfig': {
            'candidateCount': 1, 'maxOutputTokens': 2048,
            # Use the established v1beta JSON-schema fields for compatibility.
            'responseMimeType': 'application/json', 'responseJsonSchema': SCHEMA,
        },
    }


def safe_api_error(error, key):
    """Extract only known codes and request field names, never raw server text."""
    notes = []
    try:
        raw = error.read(65537)
        if len(raw) > 65536:
            return ''
        envelope = json.loads(raw)
        detail = envelope.get('error', {})
        if not isinstance(detail, dict):
            return ''
        statuses = {'INVALID_ARGUMENT', 'UNAUTHENTICATED', 'PERMISSION_DENIED',
                    'NOT_FOUND', 'RESOURCE_EXHAUSTED', 'FAILED_PRECONDITION',
                    'UNAVAILABLE', 'INTERNAL'}
        if detail.get('status') in statuses:
            notes.append(detail['status'])
        reasons = {'API_KEY_INVALID', 'API_KEY_EXPIRED', 'API_KEY_SERVICE_BLOCKED',
                   'API_KEY_HTTP_REFERRER_BLOCKED', 'API_KEY_IP_ADDRESS_BLOCKED',
                   'API_KEY_ANDROID_APP_BLOCKED', 'API_KEY_IOS_APP_BLOCKED',
                   'CONSUMER_INVALID', 'SERVICE_DISABLED', 'BILLING_DISABLED',
                   'LOCATION_POLICY_VIOLATED'}
        for entry in detail.get('details', []):
            if isinstance(entry, dict) and entry.get('reason') in reasons:
                notes.append(entry['reason'])
            if not isinstance(entry, dict):
                continue
            if entry.get('@type') == 'type.googleapis.com/google.rpc.RetryInfo':
                delay = str(entry.get('retryDelay', ''))
                if re.fullmatch(r'[0-9]{1,7}(?:\.[0-9]{1,9})?s', delay):
                    notes.append('retry_after=' + delay)
            if entry.get('@type') == 'type.googleapis.com/google.rpc.QuotaFailure':
                for violation in entry.get('violations', []):
                    if not isinstance(violation, dict):
                        continue
                    identifier = (str(violation.get('quotaId', '')) + ' ' +
                                  str(violation.get('quotaMetric', ''))).lower()
                    # Describe categories only; do not expose project IDs, raw
                    # descriptions, dimensions or arbitrary metadata strings.
                    if 'perday' in identifier or 'per_day' in identifier:
                        notes.append('quota_window=daily')
                    elif 'perminute' in identifier or 'per_minute' in identifier:
                        notes.append('quota_window=minute')
                    if 'token' in identifier:
                        notes.append('quota_resource=tokens')
                    elif 'request' in identifier:
                        notes.append('quota_resource=requests')
                    value = str(violation.get('quotaValue', ''))
                    if re.fullmatch(r'[0-9]{1,12}', value):
                        notes.append('quota_limit=' + value)
        message = detail.get('message', '')
        if isinstance(message, str):
            unknown = re.findall(r'''Unknown name ["'](responseFormat|response_format|responseMimeType|response_mime_type|responseJsonSchema|response_json_schema|candidateCount|maxOutputTokens|systemInstruction)["']''', message)
            notes.extend('unknown_field=' + name for name in dict.fromkeys(unknown))
            # Some API-key errors omit ErrorInfo details.
            if re.search(r'API key not valid|API_KEY_INVALID', message, re.IGNORECASE):
                notes.append('API_KEY_INVALID')
        notes = list(dict.fromkeys(notes))
        if 'API_KEY_INVALID' in notes or 'API_KEY_EXPIRED' in notes:
            notes.append('Check the key copied from AI Studio; do not share it in chat.')
        elif any(reason in notes for reason in reasons):
            notes.append('Check API-key/project restrictions in AI Studio.')
        result = '; '.join(notes)
        return result.replace(key, '[REDACTED]') if key else result
    except (OSError, ValueError, TypeError, AttributeError):
        return ''


def gemini_generate(payload, api_key=None, model=DEFAULT_MODEL):
    key = (api_key if api_key is not None else os.environ.get('GEMINI_API_KEY', '')).strip()
    if not key:
        raise ValueError('GEMINI_API_KEY is not configured. Set it locally; never paste the key into chat.')
    if '\r' in key or '\n' in key or not re.fullmatch(r'gemini-[a-zA-Z0-9.\-]+', model):
        raise ValueError('Invalid API key format or model ID.')
    request = urllib.request.Request(
        f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
        data=json.dumps(payload, ensure_ascii=False).encode('utf-8'), method='POST',
        headers={'Content-Type': 'application/json', 'x-goog-api-key': key},
    )
    try:
        # One request, no automatic retry or model fallback that may duplicate charges.
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError('Gemini response exceeds the local size limit.')
        envelope = json.loads(raw)
    except urllib.error.HTTPError as exc:
        messages = {400: 'Request rejected; check the current model/schema support.',
                    401: 'API authentication failed.', 403: 'API permission or regional access denied.',
                    404: 'Model unavailable. Choose an accessible Gemini model using Model ID or --model.',
                    429: 'Quota/rate limit reached. No automatic retry was made.'}
        diagnostic = safe_api_error(exc, key)
        # Raw messages/metadata may echo keys or context, so never print them.
        message = f'Gemini HTTP {exc.code}: ' + messages.get(exc.code, 'Service request failed.')
        if diagnostic:
            message += ' Diagnostic: ' + diagnostic
        raise ValueError(message) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ValueError('Gemini connection failed or timed out. No automatic retry was made.') from None
    except json.JSONDecodeError:
        raise ValueError('Gemini returned invalid JSON.') from None
    if not isinstance(envelope, dict):
        raise ValueError('Gemini response envelope is not a JSON object.')
    candidates = envelope.get('candidates', [])
    if not isinstance(candidates, list) or not candidates or not isinstance(candidates[0], dict):
        raise ValueError('Gemini did not return a complete answer.')
    if candidates[0].get('finishReason') == 'MAX_TOKENS':
        raise ValueError('Gemini reached the token limit before returning a complete answer. '
                         'Try a narrower question or fewer passages. No automatic retry was made.')
    if candidates[0].get('finishReason') != 'STOP':
        raise ValueError('Gemini did not finish a complete answer (blocked, truncated, or missing).')
    content = candidates[0].get('content')
    parts = content.get('parts') if isinstance(content, dict) else None
    if not isinstance(parts, list) or any(not isinstance(part, dict) or
                                         not isinstance(part.get('text', ''), str) for part in parts):
        raise ValueError('Gemini returned malformed answer content.')
    text = ''.join(part.get('text', '') for part in parts if not part.get('thought', False))
    try:
        answer = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        raise ValueError('Gemini answer is not a complete JSON object.') from None
    return answer, {'model': model, 'model_version': envelope.get('modelVersion'),
                    'usage': envelope.get('usageMetadata', {})}


def _text(value, name, required=True):
    if not isinstance(value, str) or len(value) > 6000 or (required and not value.strip()):
        raise ValueError(f'Invalid generated {name}.')
    return value


def validate_answer(answer, evidence):
    """Validate IDs and exact quote provenance; semantic support remains unverified."""
    if not isinstance(answer, dict) or set(answer) != {'status', 'statements', 'limitations'}:
        raise ValueError('Invalid generated answer fields.')
    status, statements = answer['status'], answer['statements']
    if status not in ('answered', 'partial', 'insufficient'):
        raise ValueError('Invalid generated answer status.')
    if not isinstance(statements, list) or len(statements) > 12:
        raise ValueError('Invalid generated statement list.')
    limitations = _text(answer['limitations'], 'limitations', required=status != 'answered')
    if status == 'insufficient' and statements:
        raise ValueError('Insufficient-evidence response must not contain factual statements.')
    if status in ('answered', 'partial') and not statements:
        raise ValueError('An answered or partial response needs cited statements.')
    if status == 'answered' and limitations.strip():
        raise ValueError('Use partial when an answer has evidence limitations.')
    sources = {row['source_id']: row for row in evidence}
    checked = []
    for statement in statements:
        if not isinstance(statement, dict) or set(statement) != {'text', 'citations'}:
            raise ValueError('Invalid generated statement fields.')
        text = _text(statement['text'], 'statement')
        refs = statement['citations']
        if not isinstance(refs, list) or not 1 <= len(refs) <= 5:
            raise ValueError('Every statement needs one to five citations.')
        citations = []
        for ref in refs:
            if not isinstance(ref, dict) or set(ref) != {'source_id', 'quote'}:
                raise ValueError('Invalid generated citation fields.')
            source_id = ref['source_id']
            if not isinstance(source_id, str) or source_id not in sources:
                raise ValueError('Generated citation refers to an unknown evidence ID.')
            quote = _text(ref['quote'], 'quote')
            normalized_quote = ' '.join(quote.split())
            source = sources[source_id]
            if len(normalized_quote) < 12 or normalized_quote not in ' '.join(source['text'].split()):
                raise ValueError('Generated quote is too short or absent from the cited excerpt.')
            citations.append({'source_id': source_id, 'quote': quote,
                              'source_file': source['source_file'], 'location': source['location']})
        checked.append({'text': text, 'citations': citations})
    return {'status': status, 'statements': checked, 'limitations': limitations,
            'citation_checks': 'passed: evidence IDs, source locations and verbatim quote provenance',
            'semantic_support': 'not automatically verified; requires human review'}


def answer_question(question, hits, system_prompt, source_kind='demo', allow_course_upload=False,
                    dry_run=False, generate=None):
    if source_kind not in ('demo', 'course'):
        raise ValueError('Source must be demo or course.')
    if source_kind == 'course' and not dry_run and not allow_course_upload:
        raise ValueError('Course excerpts remain local. Confirm redistribution/cloud permission before using --allow-course-upload.')
    evidence = evidence_from_hits(hits, source_kind)
    payload = build_request(question, evidence, system_prompt)
    if dry_run:
        return {'mode': 'dry_run_no_api_call', 'question': question, 'source': source_kind,
                'evidence': evidence, 'request': payload}
    if not evidence:
        checked = validate_answer({'status': 'insufficient', 'statements': [],
                                   'limitations': '当前检索到的片段不足以回答。'}, evidence)
        provider = {'provider': 'local_no_evidence', 'usage': {}}
    else:
        started = perf_counter()
        raw, provider = (generate or gemini_generate)(payload)
        checked = validate_answer(raw, evidence)
        provider['generation_and_validation_ms'] = (perf_counter() - started) * 1000
    return {'mode': 'generated', 'source': source_kind, 'question': question,
            'created_at_utc': datetime.now(timezone.utc).isoformat(),
            'provider': provider, 'answer': checked,
            'manual_review': {'answer_correctness': None, 'citation_entailment': None,
                              'coverage': None, 'abstention_appropriate': None},
            'evidence': evidence}


def render_answer(result):
    if result['mode'] == 'dry_run_no_api_call':
        return 'Dry run only: no API call.\n' + json.dumps(result, ensure_ascii=False, indent=2)
    answer = result['answer']
    source_label = '项目原创示例资料' if result['source'] == 'demo' else '课程讲义'
    lines = [f"本次问题：{result['question']}", f'资料来源：{source_label}',
             f"回答状态：{answer['status']}"]
    for statement in answer['statements']:
        ids = ', '.join(ref['source_id'] for ref in statement['citations'])
        lines.append(f"\n{statement['text']} [{ids}]")
        for ref in statement['citations']:
            location = ref['location']
            label = 'PDF 页序号' if location['kind'] == 'pdf_page' else '示例段落'
            lines.append(f"  [{ref['source_id']}] {ref['source_file']} | {label} {location['number']}")
            lines.append('  原文：' + ref['quote'])
    if answer['limitations']:
        lines.append('\n依据限制：' + answer['limitations'])
    lines.append('\n引用编号和引文已检查；结论是否受到引文支持仍需人工核对。')
    return '\n'.join(lines)
