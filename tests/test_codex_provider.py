import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from course_assistant.codex_provider import codex_generate, find_codex_executable, strict_output_schema
from course_assistant.rag import build_request


class CodexProviderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.payload = build_request('Sample question', [], 'Sample rule')

    def test_schema_is_strict_at_every_object(self):
        schema = strict_output_schema()
        self.assertFalse(schema['additionalProperties'])
        statement = schema['properties']['statements']['items']
        self.assertFalse(statement['additionalProperties'])
        self.assertFalse(statement['properties']['citations']['items']['additionalProperties'])

    def test_subprocess_uses_stdin_readonly_and_removes_api_key_overrides(self):
        def fake_run(command, **kwargs):
            if command[1:] == ['login', 'status']:
                return SimpleNamespace(returncode=0, stdout='', stderr='Logged in using ChatGPT')
            self.assertEqual(command[-1], '-')
            self.assertIn('--ephemeral', command)
            self.assertIn('--ignore-user-config', command)
            self.assertEqual(command[command.index('--sandbox') + 1], 'read-only')
            self.assertNotIn('OPENAI_API_KEY', kwargs['env'])
            self.assertNotIn('CODEX_API_KEY', kwargs['env'])
            self.assertNotIn('GEMINI_API_KEY', kwargs['env'])
            self.assertIn('Sample question', kwargs['input'])
            self.assertNotIn('shell', kwargs)
            destination = Path(command[command.index('--output-last-message') + 1])
            destination.write_text(json.dumps({'status': 'insufficient', 'statements': [],
                'limitations': '当前片段不足。'}), encoding='utf-8')
            return SimpleNamespace(returncode=0, stdout=json.dumps({'type': 'turn.completed',
                'usage': {'input_tokens': 100, 'output_tokens': 20}}), stderr='')
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'not-real', 'CODEX_API_KEY': 'not-real',
                                      'GEMINI_API_KEY': 'not-real'}):
            with patch('subprocess.run', side_effect=fake_run):
                answer, metadata = codex_generate(self.payload, executable='codex.exe', run_root=self.temp.name)
        self.assertEqual(list(Path(self.temp.name).iterdir()), [])
        self.assertEqual(answer['status'], 'insufficient')
        self.assertEqual(metadata['provider'], 'codex_cli')
        self.assertEqual(metadata['usage']['output_tokens'], 20)

    def test_missing_cli_and_bad_model_are_clear_errors(self):
        with patch('course_assistant.codex_provider.find_codex_executable', return_value=None):
            with self.assertRaisesRegex(ValueError, 'was not found'):
                codex_generate(self.payload)
        with self.assertRaisesRegex(ValueError, 'model ID'):
            codex_generate(self.payload, executable='codex.exe', model='--unsafe-option')

    def test_process_failure_does_not_leak_raw_stderr(self):
        with patch('subprocess.run', return_value=SimpleNamespace(returncode=1,
                stdout='', stderr='SECRET_TOKEN private_data')):
            with self.assertRaises(ValueError) as caught:
                codex_generate(self.payload, executable='codex.exe', run_root=self.temp.name)
        self.assertNotIn('SECRET_TOKEN', str(caught.exception))
        self.assertNotIn('private_data', str(caught.exception))

    def test_timeout_has_no_retry(self):
        with patch('subprocess.run', side_effect=subprocess.TimeoutExpired('codex', 1)) as run:
            with self.assertRaisesRegex(ValueError, 'timed out'):
                codex_generate(self.payload, executable='codex.exe', run_root=self.temp.name)
        self.assertEqual(run.call_count, 1)

    def test_generation_timeout_cleans_only_its_own_directory(self):
        root = Path(self.temp.name)
        previous = root / 'previous'
        previous.mkdir()
        auth = SimpleNamespace(returncode=0, stdout='Logged in using ChatGPT', stderr='')
        with patch('subprocess.run', side_effect=[auth, subprocess.TimeoutExpired('codex', 1)]):
            with self.assertRaisesRegex(ValueError, 'timed out'):
                codex_generate(self.payload, executable='codex.exe', run_root=root)
        self.assertEqual(list(root.iterdir()), [previous])

    def test_cli_exit_keeps_private_output_hidden(self):
        auth = SimpleNamespace(returncode=0, stdout='Logged in using ChatGPT', stderr='')
        failed = SimpleNamespace(returncode=2, stdout='private', stderr='private')
        with patch('subprocess.run', side_effect=[auth, failed]):
            with self.assertRaisesRegex(ValueError, 'exit 2') as caught:
                codex_generate(self.payload, executable='codex.exe', run_root=self.temp.name)
        self.assertNotIn('private', str(caught.exception))
        self.assertEqual(list(Path(self.temp.name).iterdir()), [])

    def test_incomplete_turn_does_not_count_as_success(self):
        auth = SimpleNamespace(returncode=0, stdout='', stderr='Logged in using ChatGPT')
        incomplete = SimpleNamespace(returncode=0, stdout='', stderr='')
        with patch('subprocess.run', side_effect=[auth, incomplete]):
            with self.assertRaisesRegex(ValueError, 'did not complete'):
                codex_generate(self.payload, executable='codex.exe', run_root=self.temp.name)

    def test_cached_api_key_auth_is_not_used_for_generation(self):
        auth = SimpleNamespace(returncode=0, stdout='Logged in using an API key', stderr='')
        with patch('subprocess.run', return_value=auth) as run:
            with self.assertRaisesRegex(ValueError, 'with ChatGPT'):
                codex_generate(self.payload, executable='codex.exe', run_root=self.temp.name)
        self.assertEqual(run.call_count, 1)

    def test_desktop_cli_is_found_without_path_entry(self):
        root = Path(self.temp.name)
        executable = root / 'OpenAI/Codex/bin/example-version/codex.exe'
        executable.parent.mkdir(parents=True)
        executable.write_text('synthetic path fixture, not an executable', encoding='utf-8')
        with patch('shutil.which', return_value=None):
            with patch.dict(os.environ, {'LOCALAPPDATA': str(root), 'USERPROFILE': str(root / 'other')}):
                self.assertEqual(Path(find_codex_executable()), executable)

    def test_missing_desktop_cli_does_not_execute_arbitrary_path(self):
        with patch('shutil.which', return_value=None):
            with patch.dict(os.environ, {'LOCALAPPDATA': self.temp.name, 'USERPROFILE': self.temp.name}):
                self.assertIsNone(find_codex_executable())


if __name__ == '__main__':
    unittest.main()
