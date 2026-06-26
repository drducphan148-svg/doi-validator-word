"""
cli.py — Giao diện dòng lệnh cho DOI Validator Word.

Usage:
    python -m src.cli check <file.docx>              # Kiểm tra tài liệu
    python -m src.cli validate <file.docx>            # Xác thực Crossref
    python -m src.cli number <file.docx>              # Đánh số tự động
    python -m src.cli report <file.docx>              # Tạo báo cáo
    python -m src.cli doi <doi>                       # Tra cứu DOI
"""

import argparse
import json
import logging
import os
import sys

from src.crossref_checker import CrossrefChecker
from src.reference_parser import parse_references, parse_reference
from src.word_integration import (
    analyze_docx, validate_references, auto_number_in_docx,
    generate_report
)

logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)


def cmd_check(args):
    """Kiểm tra tài liệu: phân tích và xác thực."""
    if not os.path.exists(args.file):
        print(f'Lỗi: không tìm thấy file {args.file}')
        sys.exit(1)

    print(f'📄 Phân tích file: {args.file}')
    analysis = analyze_docx(args.file)

    print(f'   - Số đoạn: {analysis.paragraph_count}')
    print(f'   - Số heading: {analysis.heading_count}')
    print(f'   - Tài liệu tham khảo: {len(analysis.parsed_references)}')
    print(f'   - Citation trong văn bản: {len(set(analysis.cited_numbers))}')
    print(f'   - Mục tài liệu: '
          f'{analysis.reference_section_start is not None}')

    if args.crossref:
        print(f'\n🔍 Đang xác thực Crossref...')
        analysis = validate_references(analysis)
        print(generate_report(analysis))

    return analysis


def cmd_validate(args):
    """Xác thực tài liệu tham khảo qua Crossref."""
    analysis = cmd_check(args)
    # Output JSON nếu yêu cầu
    if args.json:
        report = {
            'file': args.file,
            'total_refs': len(analysis.parsed_references),
            'valid_dois': sum(1 for d in analysis.crossref_results.values()
                             if d and not d.error),
            'no_doi': sum(1 for r in analysis.parsed_references if not r.doi),
            'issues': analysis.issues,
            'references': [
                {
                    'index': r.index,
                    'text': r.raw_text[:100],
                    'doi': r.doi,
                    'has_doi': r.has_doi(),
                }
                for r in analysis.parsed_references
            ]
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))


def cmd_number(args):
    """Đánh số tự động tài liệu tham khảo."""
    if not os.path.exists(args.file):
        print(f'Lỗi: không tìm thấy file {args.file}')
        sys.exit(1)

    print(f'🔢 Đánh số tự động: {args.file}')
    output = auto_number_in_docx(
        args.file,
        output_path=args.output,
        inplace=args.inplace
    )
    print(f'✅ Đã lưu: {output}')


def cmd_report(args):
    """Tạo báo cáo dạng text."""
    analysis = cmd_check(args)
    print(generate_report(analysis))


def cmd_doi(args):
    """Tra cứu một DOI."""
    checker = CrossrefChecker()
    result = checker.lookup_doi(args.doi)
    if result:
        print(f'DOI: {result.doi}')
        print(f'Title: {result.title}')
        print(f'Authors: {len(result.authors)}')
        print(f'Journal: {result.journal}')
        print(f'Year: {result.year}')
        print(f'Volume: {result.volume}')
        print(f'Issue: {result.issue}')
        print(f'Pages: {result.pages}')
        print(f'Confidence: {result.confidence:.0%}')
        print(f'')
        print(f'ICMJE: {result.format_icmje()}')
    elif result and result.error:
        print(f'Lỗi: {result.error}')
    checker.close()


def cmd_search(args):
    """Tìm kiếm tài liệu trên Crossref."""
    checker = CrossrefChecker()
    hits = checker.search(args.query, limit=args.limit)
    if not hits:
        print('Không tìm thấy kết quả.')
    else:
        print(f'Tìm thấy {len(hits)} kết quả cho: "{args.query}"')
        print('')
        for i, h in enumerate(hits, 1):
            print(f'{i}. {h.title}')
            print(f'   DOI: {h.doi}')
            print(f'   Journal: {h.journal} ({h.year})')
            print(f'   Authors: {len(h.authors)}')
            print(f'   ICMJE: {h.format_icmje()[:80]}...')
            print('')
    checker.close()


def main():
    parser = argparse.ArgumentParser(
        description='DOI Validator for Word — Kiểm tra & quản lý tài liệu tham khảo',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ví dụ:
  python -m src.cli check baiviet.docx --crossref
  python -m src.cli validate baiviet.docx --json
  python -m src.cli number baiviet.docx
  python -m src.cli doi 10.1007/s12105-012-0359-2
  python -m src.cli search "paranasal sinus mucocele"
        """
    )
    sub = parser.add_subparsers(dest='command', help='Lệnh')

    # check
    p_check = sub.add_parser('check', help='Kiểm tra tài liệu')
    p_check.add_argument('file', help='File .docx')
    p_check.add_argument('--crossref', action='store_true',
                        help='Xác thực qua Crossref')

    # validate
    p_val = sub.add_parser('validate', help='Xác thực Crossref')
    p_val.add_argument('file', help='File .docx')
    p_val.add_argument('--json', action='store_true',
                      help='Xuất kết quả dạng JSON')

    # number
    p_num = sub.add_parser('number', help='Đánh số tự động')
    p_num.add_argument('file', help='File .docx')
    p_num.add_argument('-o', '--output', help='File đầu ra')
    p_num.add_argument('--inplace', action='store_true',
                      help='Ghi đè file gốc')

    # report
    p_rep = sub.add_parser('report', help='Tạo báo cáo')
    p_rep.add_argument('file', help='File .docx')

    # doi lookup
    p_doi = sub.add_parser('doi', help='Tra cứu DOI')
    p_doi.add_argument('doi', help='DOI cần tra cứu')

    # search
    p_search = sub.add_parser('search', help='Tìm kiếm trên Crossref')
    p_search.add_argument('query', help='Từ khóa tìm kiếm')
    p_search.add_argument('--limit', type=int, default=5,
                         help='Số kết quả (mặc định: 5)')

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        sys.exit(1)

    cmd_map = {
        'check': cmd_check,
        'validate': cmd_validate,
        'number': cmd_number,
        'report': cmd_report,
        'doi': cmd_doi,
        'search': cmd_search,
    }
    cmd_map[args.command](args)


if __name__ == '__main__':
    main()
