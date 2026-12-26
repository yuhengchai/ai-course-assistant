"""Pinned artifacts shared by the downloader and the local E5 encoder."""
MODEL_ID = 'intfloat/multilingual-e5-small'
REVISION = '614241f622f53c4eeff9890bdc4f31cfecc418b3'
MODEL_SHA256 = 'ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665'
TOKENIZER_SHA256 = '0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39'

FILES = {
    'onnx/model.onnx': ('sha256', MODEL_SHA256),
    'tokenizer.json': ('sha256', TOKENIZER_SHA256),
    'config.json': ('git_blob', '60a2a84020f1d74cc53ea9e8c4e91cf4af6c2b68'),
    'README.md': ('git_blob', 'e56327af55e9742caf76bff9ba83b6904cd2003d'),
}
