#!/usr/bin/env python3
"""
auto_number_refs.py — Đánh số tự động tài liệu tham khảo trong file Word.

Usage:
    python auto_number_refs.py <file.docx> [-o output.docx]
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.word_integration import auto_number_in_docx

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Đánh số tự động tài liệu tham khảo')
    parser.add_argument('file', help='File .docx')
    parser.add_argument('-o', '--output', help='File đầu ra')
    parser.add_argument('--inplace', action='store_true',
                       help='Ghi đè file gốc')
    args = parser.parse_args()

    output = auto_number_in_docx(
        args.file,
        output_path=args.output,
        inplace=args.inplace
    )
    print(f'✅ Đã lưu: {output}')
