import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import URLError

from scripts import download_embedding_model as downloader


class DownloadTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.destination = self.root / 'model.onnx'
        self.destination.write_bytes(b'previous')
        self.content = b'x' * 1_100_000
        self.digest = hashlib.sha256(self.content).hexdigest()

    def response(self, data):
        stream = io.BytesIO(data)
        stream.headers = {'Content-Length': str(len(data))}
        return stream

    def test_progress_and_verified_hash_reuse(self):
        files = {'model.onnx': ('sha256', self.digest)}
        self.destination.unlink()
        with patch.dict(downloader.FILES, files, clear=True), \
             patch('urllib.request.urlopen', return_value=self.response(self.content)) as fetch, \
             patch.object(downloader, 'checksum', wraps=downloader.checksum) as check, \
             patch('builtins.print') as output:
            downloader.prepare_model(self.root)
            self.assertTrue(any('MB' in str(call) for call in output.call_args_list))
            self.assertEqual(check.call_count, 1)
            downloader.prepare_model(self.root)
            self.assertEqual(check.call_count, 2)
            fetch.assert_called_once()
        manifest = json.loads((self.root / 'manifest.json').read_text(encoding='utf8'))
        self.assertEqual(manifest['files']['model.onnx']['sha256'], self.digest)

    def test_interruption_and_mismatch_preserve_previous_file(self):
        for failure in (KeyboardInterrupt, URLError, ValueError):
            response = self.response(b'wrong')
            if failure is not ValueError:
                response.read = Mock(side_effect=[b'partial', failure('cancel')])
            with patch('urllib.request.urlopen', return_value=response), patch('builtins.print'):
                with self.assertRaises(failure):
                    downloader.download(self.destination, 'model.onnx', 'sha256', self.digest)
            self.assertEqual(self.destination.read_bytes(), b'previous')
            self.assertEqual(list(self.root.glob('*.part')), [])

    def test_network_error_has_actionable_message(self):
        with patch.object(downloader, 'prepare_model', side_effect=URLError('private')):
            with self.assertRaisesRegex(SystemExit, 'network') as caught:
                downloader.main()
        self.assertNotIn('private', str(caught.exception))
