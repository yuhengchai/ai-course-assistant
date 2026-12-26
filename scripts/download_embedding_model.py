"""Download pinned official model artifacts only; never send course data."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import urllib.error
import urllib.request
from http.client import HTTPException

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from course_assistant.embedding_spec import FILES, MODEL_ID, REVISION


def checksum(path, kind):
    digest = hashlib.sha256() if kind == 'sha256' else hashlib.sha1()
    if kind == 'git_blob':
        digest.update(f'blob {path.stat().st_size}\0'.encode())
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def download(destination, name, kind, expected):
    url = f'https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/{name}'
    request = urllib.request.Request(url, headers={'User-Agent': 'course-assistant-local-project'})
    print(f'Downloading {name} ...', flush=True)
    partial = None
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=destination.name + '.',
                                             suffix='.part', delete=False) as stream:
                partial = Path(stream.name)
                total = response.headers.get('Content-Length', '')
                size = f' / {int(total) / 1_000_000:.1f}' if total.isdigit() else ''
                received = 0
                next_report = 1_000_000
                while block := response.read(1024 * 1024):
                    stream.write(block)
                    received += len(block)
                    if received >= next_report:
                        print(f'  {name}: {received / 1_000_000:.1f}{size} MB', flush=True)
                        next_report += 10_000_000
        if checksum(partial, kind) != expected:
            raise ValueError(f'Checksum mismatch for {name}. The original was preserved. Retry the download.')
        partial.replace(destination)
    finally:
        if partial is not None:
            partial.unlink(missing_ok=True)


def prepare_model(root):
    records = {}
    for name, (kind, expected) in FILES.items():
        destination = root / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.is_file() or checksum(destination, kind) != expected:
            download(destination, name, kind, expected)
        # Reuse the verified digest for large artifacts. Git blob IDs use a different format.
        sha256 = expected if kind == 'sha256' else checksum(destination, 'sha256')
        records[name] = {'sha256': sha256, 'size_bytes': destination.stat().st_size}
        print(f'Verified {name}', flush=True)
    manifest = {'model_id': MODEL_ID, 'revision': REVISION, 'license': 'MIT', 'files': records}
    (root / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'Model ready locally: {root}', flush=True)


def main():
    try:
        prepare_model(Path(__file__).resolve().parents[1] / 'models/multilingual-e5-small')
    except urllib.error.HTTPError as exc:
        raise SystemExit(f'Model download failed (HTTP {exc.code}). Check access to Hugging Face and retry.') from None
    except (urllib.error.URLError, TimeoutError, ConnectionError, HTTPException):
        raise SystemExit('Model download interrupted. Check your network and retry.') from None
    except OSError:
        raise SystemExit('Could not prepare the model. Check disk space and folder permissions.') from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    except KeyboardInterrupt:
        raise SystemExit('Download cancelled. Run the script again to resume setup.') from None


if __name__ == '__main__':
    main()
