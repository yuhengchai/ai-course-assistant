"""Personal local Codex CLI adapter. Never reads or copies login credentials."""
import copy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from .rag import SCHEMA


def find_codex_executable():
    found = shutil.which('codex')
    if found:
        return found
    # The desktop app's bundled CLI is not necessarily on an ordinary terminal's PATH.
    roots = []
    local_app_data = os.environ.get('LOCALAPPDATA')
    user_profile = os.environ.get('USERPROFILE')
    if local_app_data:
        roots.append(Path(local_app_data))
    if user_profile:
        roots.append(Path(user_profile) / 'AppData/Local')
    candidates = []
    for root in dict.fromkeys(roots):
        app_bin = root / 'OpenAI/Codex/bin'
        try:
            direct = app_bin / 'codex.exe'
            if direct.is_file():
                candidates.append(direct)
            candidates.extend(path for path in app_bin.glob('*/codex.exe') if path.is_file())
        except OSError:
            continue
    if candidates:
        try:
            return str(max(candidates, key=lambda path: path.stat().st_mtime))
        except OSError:
            pass
    return None


def strict_output_schema():
    schema = copy.deepcopy(SCHEMA)

    def visit(node):
        if isinstance(node, dict):
            if node.get('type') == 'object':
                node['additionalProperties'] = False
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)
    visit(schema)
    return schema


def codex_generate(payload, model=None, executable=None, run_root=None, timeout=120):
    cli = executable or find_codex_executable()
    if not cli:
        raise ValueError('Codex CLI was not found on PATH or in the desktop app installation. Check the local installation.')
    if model and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,99}', model):
        raise ValueError('Invalid Codex model ID.')
    project = Path(__file__).resolve().parents[1]
    root = Path(run_root) if run_root is not None else project / 'evaluation/results/rag/codex_runs'
    root.mkdir(parents=True, exist_ok=True)
    # Only clean up the new directory owned by this invocation.
    with tempfile.TemporaryDirectory(dir=root, ignore_cleanup_errors=True) as directory:
        return _run_codex(payload, cli, model, Path(directory), timeout)


def _run_codex(payload, cli, model, run_dir, timeout):
    schema_path, answer_path = run_dir / 'schema.json', run_dir / 'answer.json'
    schema_path.write_text(json.dumps(strict_output_schema()), encoding='utf-8')
    rules = payload['systemInstruction']['parts'][0]['text']
    context = payload['contents'][0]['parts'][0]['text']
    prompt = rules + '\n\nDo not use any tools or read local files. Return only the schema-compliant answer.\n\n' + context
    command = [str(cli), 'exec', '--ignore-user-config', '--ephemeral', '--sandbox', 'read-only',
               '--skip-git-repo-check', '--color', 'never', '--json',
               '--output-schema', str(schema_path.resolve()),
               '--output-last-message', str(answer_path.resolve()),
               '--cd', str(run_dir.resolve())]
    if model:
        command.extend(['--model', model])
    command.append('-')
    environment = os.environ.copy()
    # Choose cached ChatGPT sign-in, not an accidentally inherited billable API key.
    for key_name in ('OPENAI_API_KEY', 'CODEX_API_KEY', 'GEMINI_API_KEY', 'GOOGLE_API_KEY'):
        environment.pop(key_name, None)
    try:
        auth = subprocess.run([str(cli), 'login', 'status'], text=True, encoding='utf-8',
            errors='replace', capture_output=True, timeout=15, env=environment,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        auth_status = (auth.stdout + auth.stderr).lower()
        if auth.returncode != 0 or 'logged in using chatgpt' not in auth_status:
            raise ValueError('Sign Codex CLI in with ChatGPT first. This provider will not use cached API-key authentication.')
        completed = subprocess.run(command, input=prompt, text=True, encoding='utf-8',
            errors='replace', capture_output=True, timeout=timeout, env=environment,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    except subprocess.TimeoutExpired:
        raise ValueError('Codex request timed out. It was not retried; no complete answer is available.') from None
    except OSError:
        raise ValueError('Codex CLI could not start. Check the local CLI installation.') from None
    # Do not print potentially sensitive raw stdout/stderr; retain only usage metadata.
    usage = {}
    turn_completed = False
    for line in completed.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get('type') == 'turn.completed':
            turn_completed = True
            counts = event.get('usage')
            if not isinstance(counts, dict):
                continue
            usage = {name: value for name, value in counts.items()
                     if name in ('input_tokens', 'cached_input_tokens', 'output_tokens')
                     and type(value) is int and value >= 0}
    if completed.returncode != 0:
        raise ValueError(f'Codex CLI did not complete (exit {completed.returncode}). '
                         'Check account limits, network and model availability. No automatic retry was made.')
    if not turn_completed:
        raise ValueError(f'Codex CLI did not complete (exit {completed.returncode}). '
                         'No turn.completed event was received. Check CLI compatibility.')
    if not answer_path.is_file():
        raise ValueError('Codex completed without an answer file. Check CLI compatibility and disk space.')
    try:
        answer = json.loads(answer_path.read_text(encoding='utf-8'))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError('Codex did not produce a complete JSON answer.') from None
    return answer, {'provider': 'codex_cli', 'model': model or 'codex_default',
                    'model_identity_note': 'Requested model or CLI default; not an independently verified server model version.',
                    'auth_mode': 'chatgpt_login_verified_api_key_overrides_removed',
                    'usage': usage, 'local_run_id': run_dir.name}
