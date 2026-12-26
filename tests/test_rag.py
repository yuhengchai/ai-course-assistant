import copy
import io
import json
from unittest.mock import patch
import unittest
import urllib.error

from course_assistant.rag import (answer_question, build_request, evidence_from_hits,
                                  gemini_generate, render_answer, validate_answer)


class RagTests(unittest.TestCase):
    def setUp(self):
        self.hits = [{'source_file': 'original_sample.txt', 'pdf_page': 1,
                      'text': 'Secondary data are often less expensive and readily available, but may be outdated.',
                      'score': 0.8}]
        self.evidence = evidence_from_hits(self.hits, 'demo')
        self.valid = {'status': 'answered', 'statements': [
            {'text': '二手数据通常成本较低且容易取得，但可能过时。', 'citations': [
                {'source_id': 'S1', 'quote': 'less expensive and readily available, but may be outdated.'}]}],
            'limitations': ''}

    def envelope(self, answer=None, finish='STOP'):
        return {'candidates': [{'finishReason': finish, 'content': {'parts': [
            {'text': json.dumps(answer or self.valid, ensure_ascii=False)}]}}],
            'modelVersion': 'synthetic-mock', 'usageMetadata': {'totalTokenCount': 100}}

    def test_valid_quote_resolves_to_trusted_location(self):
        result = validate_answer(self.valid, self.evidence)
        ref = result['statements'][0]['citations'][0]
        self.assertEqual(ref['source_file'], 'original_sample.txt')
        self.assertEqual(ref['location'], {'kind': 'paragraph', 'number': 1})

    def test_unknown_source_or_fabricated_quote_is_rejected(self):
        for field, value in [('source_id', 'S99'), ('quote', 'Invented words not in the source.')]:
            answer = copy.deepcopy(self.valid)
            answer['statements'][0]['citations'][0][field] = value
            with self.assertRaises(ValueError):
                validate_answer(answer, self.evidence)

    def test_whitespace_variation_allowed_without_paraphrase(self):
        answer = copy.deepcopy(self.valid)
        answer['statements'][0]['citations'][0]['quote'] = 'less expensive\nand readily available, but may be outdated.'
        self.assertEqual(validate_answer(answer, self.evidence)['status'], 'answered')

    def test_missing_citations_and_invented_page_fields_are_rejected(self):
        for citations in [[], [{'source_id': 'S1', 'quote': self.hits[0]['text'], 'page': 999}]]:
            answer = copy.deepcopy(self.valid)
            answer['statements'][0]['citations'] = citations
            with self.assertRaises(ValueError):
                validate_answer(answer, self.evidence)

    def test_partial_and_insufficient_have_required_limitations(self):
        partial = copy.deepcopy(self.valid)
        partial.update(status='partial', limitations='片段没有给出具体成本。')
        self.assertEqual(validate_answer(partial, self.evidence)['status'], 'partial')
        insufficient = {'status': 'insufficient', 'statements': [], 'limitations': '当前检索到的片段不足以回答。'}
        self.assertEqual(validate_answer(insufficient, self.evidence)['statements'], [])
        insufficient['statements'] = self.valid['statements']
        with self.assertRaises(ValueError):
            validate_answer(insufficient, self.evidence)
        partial['limitations'] = ''
        with self.assertRaises(ValueError):
            validate_answer(partial, self.evidence)

    def test_quote_presence_does_not_claim_semantic_entailment(self):
        answer = copy.deepcopy(self.valid)
        answer['statements'][0]['text'] = '这条错误结论并未受到引文支持。'
        result = validate_answer(answer, self.evidence)
        self.assertIn('not automatically verified', result['semantic_support'])

    def test_dry_run_never_calls_generator(self):
        def forbidden(_):
            self.fail('Dry-run called a generator')
        result = answer_question('二手数据有什么限制？', self.hits, 'sample system rule',
                                 source_kind='course', dry_run=True, generate=forbidden)
        self.assertEqual(result['mode'], 'dry_run_no_api_call')
        content = json.loads(result['request']['contents'][0]['parts'][0]['text'])
        self.assertEqual(set(content['evidence'][0]), {'source_id', 'text'})

    def test_course_upload_needs_explicit_flag_before_generator(self):
        def forbidden(_):
            self.fail('Course context was sent without permission')
        with self.assertRaisesRegex(ValueError, 'remain local'):
            answer_question('Question', self.hits, 'rule', source_kind='course', generate=forbidden)

    def test_no_evidence_does_not_call_provider(self):
        def forbidden(_):
            self.fail('Empty evidence should not invoke a model')
        result = answer_question('Question', [], 'rule', generate=forbidden)
        self.assertEqual(result['answer']['status'], 'insufficient')
        self.assertEqual(result['provider']['provider'], 'local_no_evidence')

    def test_mocked_rest_request_uses_header_and_structured_schema(self):
        payload = build_request('Question', self.evidence, 'rule')
        with patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(self.envelope()).encode())) as send:
            answer, metadata = gemini_generate(payload, api_key='TEST_KEY_NOT_REAL')
        request = send.call_args.args[0]
        self.assertNotIn('TEST_KEY_NOT_REAL', request.full_url)
        self.assertNotIn('TEST_KEY_NOT_REAL', request.data.decode())
        self.assertEqual(request.get_header('X-goog-api-key'), 'TEST_KEY_NOT_REAL')
        config = json.loads(request.data)['generationConfig']
        self.assertEqual(config['responseMimeType'], 'application/json')
        self.assertIn('responseJsonSchema', config)
        self.assertNotIn('responseFormat', config)
        self.assertEqual(answer['status'], 'answered')
        self.assertEqual(metadata['model_version'], 'synthetic-mock')

    def test_truncated_response_and_auth_error_do_not_become_answers(self):
        with patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(self.envelope(finish='MAX_TOKENS')).encode())):
            with self.assertRaisesRegex(ValueError, 'token limit.*complete answer'):
                gemini_generate({}, api_key='TEST_KEY_NOT_REAL')
        error = urllib.error.HTTPError('https://example.invalid', 429, 'TEST_KEY_NOT_REAL', {}, None)
        with patch('urllib.request.urlopen', side_effect=error) as send:
            with self.assertRaises(ValueError) as caught:
                gemini_generate({}, api_key='TEST_KEY_NOT_REAL')
        self.assertEqual(send.call_count, 1)
        self.assertNotIn('TEST_KEY_NOT_REAL', str(caught.exception))

    def test_end_to_end_mock_result_is_marked_and_pending_manual_review(self):
        def fake_generate(_):
            return self.valid, {'provider': 'unit_test_fixture_not_live_gemini'}
        result = answer_question('Question', self.hits, 'rule', generate=fake_generate)
        self.assertIsNone(result['manual_review']['citation_entailment'])
        self.assertIn('示例段落 1', render_answer(result))
        self.assertEqual(result['provider']['provider'], 'unit_test_fixture_not_live_gemini')

    def test_http400_unknown_field_reports_field_without_raw_context_or_key(self):
        body = {'error': {'status': 'INVALID_ARGUMENT',
                         'message': 'Invalid JSON payload received. Unknown name "responseFormat". TEST_KEY_NOT_REAL private_course_text'}}
        error = urllib.error.HTTPError('https://example.invalid', 400, 'Bad Request', {},
                                       io.BytesIO(json.dumps(body).encode()))
        with patch('urllib.request.urlopen', side_effect=error):
            with self.assertRaises(ValueError) as caught:
                gemini_generate({}, api_key='TEST_KEY_NOT_REAL')
        message = str(caught.exception)
        self.assertIn('INVALID_ARGUMENT', message)
        self.assertIn('unknown_field=responseFormat', message)
        self.assertNotIn('TEST_KEY_NOT_REAL', message)
        self.assertNotIn('private_course_text', message)

    def test_http400_invalid_key_reports_reason_without_secret_or_metadata(self):
        body = {'error': {'status': 'INVALID_ARGUMENT',
                         'message': 'API key not valid. TEST_KEY_NOT_REAL',
                         'details': [{'reason': 'API_KEY_INVALID',
                                      'metadata': {'consumer': 'private_project_info'}}]}}
        error = urllib.error.HTTPError('https://example.invalid', 400, 'Bad Request', {},
                                       io.BytesIO(json.dumps(body).encode()))
        with patch('urllib.request.urlopen', side_effect=error):
            with self.assertRaises(ValueError) as caught:
                gemini_generate({}, api_key='TEST_KEY_NOT_REAL')
        self.assertIn('API_KEY_INVALID', str(caught.exception))
        self.assertNotIn('TEST_KEY_NOT_REAL', str(caught.exception))
        self.assertNotIn('private_project_info', str(caught.exception))

    def test_non_json_error_body_stays_generic(self):
        error = urllib.error.HTTPError('https://example.invalid', 400, 'Bad Request', {},
                                       io.BytesIO(b'private course text TEST_KEY_NOT_REAL'))
        with patch('urllib.request.urlopen', side_effect=error):
            with self.assertRaises(ValueError) as caught:
                gemini_generate({}, api_key='TEST_KEY_NOT_REAL')
        self.assertIn('HTTP 400', str(caught.exception))
        self.assertNotIn('private course', str(caught.exception))
        self.assertNotIn('TEST_KEY_NOT_REAL', str(caught.exception))

    def test_quota_diagnostic_distinguishes_daily_requests_and_retry_delay(self):
        body = {'error': {'status': 'RESOURCE_EXHAUSTED', 'details': [
            {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [
                {'quotaId': 'GenerateRequestsPerDayPerProjectPerModel-FreeTier', 'quotaValue': '20',
                 'description': 'private project TEST_KEY_NOT_REAL',
                 'quotaDimensions': {'model': 'private-model-info'}}]},
            {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '12.5s'}]}}
        error = urllib.error.HTTPError('https://example.invalid', 429, 'Limit', {},
                                       io.BytesIO(json.dumps(body).encode()))
        with patch('urllib.request.urlopen', side_effect=error) as send:
            with self.assertRaises(ValueError) as caught:
                gemini_generate({}, api_key='TEST_KEY_NOT_REAL')
        message = str(caught.exception)
        for expected in ['quota_window=daily', 'quota_resource=requests', 'quota_limit=20', 'retry_after=12.5s']:
            self.assertIn(expected, message)
        self.assertNotIn('private', message)
        self.assertNotIn('TEST_KEY_NOT_REAL', message)
        self.assertEqual(send.call_count, 1)

    def test_quota_diagnostic_handles_minute_token_limit(self):
        body = {'error': {'status': 'RESOURCE_EXHAUSTED', 'details': [
            {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [
                {'quotaMetric': 'generativelanguage.googleapis.com/input_tokens_per_minute', 'quotaValue': '250000'}]}]}}
        error = urllib.error.HTTPError('https://example.invalid', 429, 'Limit', {},
                                       io.BytesIO(json.dumps(body).encode()))
        with patch('urllib.request.urlopen', side_effect=error):
            with self.assertRaises(ValueError) as caught:
                gemini_generate({}, api_key='TEST_KEY_NOT_REAL')
        self.assertIn('quota_window=minute', str(caught.exception))
        self.assertIn('quota_resource=tokens', str(caught.exception))

    def test_malformed_response_is_rejected_without_retry(self):
        for candidate in (None, {'finishReason': 'STOP', 'content': {'parts': [None]}}):
            response = io.BytesIO(json.dumps({'candidates': [candidate]}).encode())
            with patch('urllib.request.urlopen', return_value=response) as send:
                with self.assertRaises(ValueError):
                    gemini_generate({}, api_key='TEST_KEY_NOT_REAL')
                send.assert_called_once()


if __name__ == '__main__':
    unittest.main()
