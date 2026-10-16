"""Download pinned official model artifacts only; never send course data."""
import hashlib
import json
from pathlib import Path
import urllib.request

MODEL_ID = 'intfloat/multilingual-e5-small'
REVISION = '614241f622f53c4eeff9890bdc4f31cfecc418b3'
FILES = {
    'onnx/model.onnx': ('sha256', 'ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665'),
    'tokenizer.json': ('sha256', '0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39'),
    'config.json': ('git_blob', '60a2a84020f1d74cc53ea9e8c4e91cf4af6c2b68'),
    'README.md': ('git_blob', 'e56327af55e9742caf76bff9ba83b6904cd2003d'),
}


def checksum(path, kind):
    digest = hashlib.sha256() if kind == 'sha256' else hashlib.sha1()
    if kind == 'git_blob':
        digest.update(f'blob {path.stat().st_size}\0'.encode())
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def main():
    root = Path(__file__).resolve().parents[1] / 'models/multilingual-e5-small'
    records = {}
    for name, (kind, expected) in FILES.items():
        destination = root / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.is_file() or checksum(destination, kind) != expected:
            partial = destination.with_suffix(destination.suffix + '.part')
            url = f'https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/{name}'
            print(f'Downloading {name} ...', flush=True)
            request = urllib.request.Request(url, headers={'User-Agent': 'course-assistant-local-project'})
            with urllib.request.urlopen(request, timeout=90) as response, partial.open('wb') as stream:
                while block := response.read(1024 * 1024):
                    stream.write(block)
            if checksum(partial, kind) != expected:
                raise ValueError(f'Checksum mismatch: {name}; original file has not been replaced.')
            partial.replace(destination)
        records[name] = {'sha256': checksum(destination, 'sha256'), 'size_bytes': destination.stat().st_size}
        print(f'Verified {name}', flush=True)
    manifest = {'model_id': MODEL_ID, 'revision': REVISION, 'license': 'MIT', 'files': records}
    (root / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'Model ready locally: {root}', flush=True)


if __name__ == '__main__':
    main()
