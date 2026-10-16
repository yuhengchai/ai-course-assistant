"""Export existing course answers for local review. No network or model calls."""
from collections import Counter
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid


def normalized(text):
    return ' '.join(text.split())


def export_review(project):
    pages = {}
    for line in (project / 'data/processed/pages.jsonl').read_text(encoding='utf-8').splitlines():
        page = json.loads(line)
        pages[(page['source_file'], page['pdf_page'])] = normalized(page['text'])
    records = []
    for path in sorted((project / 'evaluation/results/ui').glob('*.json')):
        record = json.loads(path.read_text(encoding='utf-8'))
        if record.get('mode') == 'generated' and record.get('source') == 'course':
            records.append((path.name, record))
    if not records:
        raise ValueError('No existing course answers. Generate one in the UI first.')
    folder = project / 'evaluation/results/course_review' / (
        datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '_' + uuid.uuid4().hex[:8])
    folder.mkdir(parents=True)
    lines = ['# 真实课程回答核对', '',
        '仅整理已有记录，没有调用模型。检查针对当前本地提取文本，不覆盖 PDF 图片中的遗漏。', '',
        '所有人工评分留空。引用存在不等于结论正确；这批问题相近，不是独立测试集，也不计算回答准确率。', '',
        '逐条检查：结论是否正确、引文是否支持整条结论、有无遗漏。CSV 使用 1=通过、0=未通过、留空=未核对；不适用填 NA，并填写 reviewer 与备注。', '']
    rows, statuses = [], Counter()
    for filename, record in records:
        answer = record['answer']
        statuses[answer['status']] += 1
        evidence = {e['source_id']: e for e in record['evidence']}
        lines.extend([f'## {filename}', '', f"问题：{record['question']}", '',
                      f"模型状态：{answer['status']}（不是人工评分）", ''])
        for number, statement in enumerate(answer['statements'], 1):
            checks = []
            lines.extend([f"### 结论 {number}", '', statement['text'], ''])
            for ref in statement['citations']:
                source = evidence.get(ref['source_id'])
                quote = normalized(ref['quote'])
                original = pages.get((ref['source_file'], ref['location']['number']), '')
                valid = bool(source and len(quote) >= 12
                    and ref['source_file'] == source['source_file']
                    and ref['location'] == source['location']
                    and quote in normalized(source['text'])
                    and normalized(source['text']) in original)
                checks.append(valid)
                lines.extend([f"出处：[{ref['source_id']}] {ref['source_file']} / PDF 页序号 {ref['location']['number']}", '',
                              '> ' + ref['quote'].replace('\n', '\n> '), '',
                              '本地引用检查：' + ('通过' if valid else '未通过，需要检查记录或资料版本'), ''])
            rows.append({'record': filename, 'question': record['question'], 'statement_number': number,
                'statement': statement['text'], 'quote_provenance_passed': bool(checks) and all(checks),
                'answer_correctness': '', 'citation_entailment': '', 'coverage': '',
                'abstention_appropriate': '', 'reviewer': '', 'review_notes': ''})
        lines.extend(['依据限制：' + (answer['limitations'] or '模型未报告限制'), ''])
        if not answer['statements']:
            rows.append({'record': filename, 'question': record['question'], 'statement_number': 0,
                'statement': '', 'quote_provenance_passed': 'NA', 'answer_correctness': '',
                'citation_entailment': '', 'coverage': '', 'abstention_appropriate': '',
                'reviewer': '', 'review_notes': ''})
    with (folder / 'review.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = {'records': len(records), 'model_status_counts': dict(statuses),
        'statements': sum(row['statement_number'] != 0 for row in rows),
        'statements_passing_quote_provenance': sum(row['quote_provenance_passed'] is True for row in rows),
        'human_reviewed': 0, 'generation_calls': 0, 'answer_accuracy': None}
    (folder / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    (folder / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return folder, summary


if __name__ == '__main__':
    folder, summary = export_review(Path(__file__).resolve().parents[1])
    print(json.dumps(summary, ensure_ascii=False))
    print(folder / 'report.md')
