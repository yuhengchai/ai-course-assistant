"""Extract local PDFs page by page without uploading or executing their contents."""
import argparse
import hashlib
import json
from pathlib import Path

from pypdf import PdfReader


def prepare(input_dir: Path, output_dir: Path) -> dict:
    sources = sorted(input_dir.glob('*.pdf'))
    if not sources:
        raise ValueError(f'No PDF files found in {input_dir}')
    if input_dir.resolve() == output_dir.resolve():
        raise ValueError('Output directory must differ from input directory')
    output_dir.mkdir(parents=True, exist_ok=True)
    records = []
    documents = []
    for source in sources:
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        reader = PdfReader(source)
        if reader.is_encrypted:
            raise ValueError(f'Encrypted PDF is not supported: {source.name}')
        lengths = []
        for page_number, page in enumerate(reader.pages, 1):
            text = page.extract_text() or ''
            length = len(' '.join(text.split()))
            lengths.append(length)
            records.append({
                'source_file': source.name,
                'source_sha256': digest,
                'pdf_page': page_number,
                'text': text,
                'low_text': length < 65,
            })
        documents.append({
            'source_file': source.name,
            'sha256': digest,
            'page_count': len(reader.pages),
            'low_text_pages': [i for i, n in enumerate(lengths, 1) if n < 65],
        })
    report = {
        'document_count': len(documents),
        'total_pages': len(records),
        'low_text_threshold': 65,
        'documents': documents,
        'limitations': [
            'Text extraction does not recover text embedded in images.',
            'Text-rich pages may still contain unread image tables or diagrams.',
            'Low-text flags are a heuristic; covers and end slides also trigger them.',
            'Page numbers refer to one-based PDF page order, not printed labels.',
        ],
    }
    # Write only after all PDFs have been read successfully.
    (output_dir / 'pages.jsonl').write_text(
        ''.join(json.dumps(record, ensure_ascii=False) + '\n' for record in records),
        encoding='utf-8',
    )
    (output_dir / 'extraction_report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8',
    )
    return report


def main() -> None:
    project = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', type=Path, default=project / 'data/raw')
    parser.add_argument('--output-dir', type=Path, default=project / 'data/processed')
    args = parser.parse_args()
    try:
        report = prepare(args.input_dir, args.output_dir)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'Data preparation failed: {exc}\n')
    print(f"Extracted {report['total_pages']} pages from {report['document_count']} PDFs.")
    for document in report['documents']:
        print(f"{document['source_file']}: {document['page_count']} pages; "
              f"low-text pages: {document['low_text_pages']}")
    print(f'Local output: {args.output_dir.resolve()}')


if __name__ == '__main__':
    main()
