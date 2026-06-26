#!/usr/bin/env python3
"""
check_document.py — Script kiểm tra toàn bộ tài liệu Word.

Usage:
    python check_document.py <file.docx> [--crossref]
"""

import sys
import os

# Thêm thư mục cha vào path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.word_integration import analyze_docx, validate_references, generate_report
from src.cli import cmd_check

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Kiểm tra tài liệu Word')
    parser.add_argument('file', help='File .docx')
    parser.add_argument('--crossref', action='store_true',
                       help='Xác thực qua Crossref')
    args = parser.parse_args()

    cmd_check(args)
