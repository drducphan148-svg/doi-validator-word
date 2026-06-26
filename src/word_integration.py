"""
word_integration.py — Tích hợp với Microsoft Word qua file .docx.

Sử dụng python-docx để đọc/ghi file Word.
"""

import re
import os
import logging
from typing import List, Dict, Optional, Tuple

from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

from src.crossref_checker import CrossrefChecker, ReferenceMetadata, extract_doi
from src.reference_parser import (
    parse_references, parse_reference, ParsedReference,
    generate_reference_list
)
from src.numbering import (
    RE_CITATION, RE_BIBLIOGRAPHY_HEADING,
    parse_citation_numbers, format_citation,
    renumber_document_text, extract_reference_list
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Document analysis
# ---------------------------------------------------------------------------
class DocAnalysis:
    """Kết quả phân tích một file Word."""

    def __init__(self, filepath: str):
        self.filepath = filepath
        self.paragraph_count = 0
        self.heading_count = 0
        self.citations: List[Tuple[int, str, int]] = []  # (para_idx, text, ref_num)
        self.cited_numbers: List[int] = []  # tất cả số tham khảo được cite
        self.reference_section_start: Optional[int] = None
        self.raw_references: List[str] = []
        self.parsed_references: List[ParsedReference] = []
        self.crossref_results: Dict[str, ReferenceMetadata] = {}
        self.issues: List[str] = []

    def add_issue(self, msg: str):
        self.issues.append(msg)


def analyze_docx(filepath: str) -> DocAnalysis:
    """Phân tích một file .docx để tìm citation và tài liệu tham khảo."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f'Không tìm thấy file: {filepath}')

    doc = Document(filepath)
    analysis = DocAnalysis(filepath)

    full_text = []
    for para in doc.paragraphs:
        full_text.append(para.text)

    analysis.paragraph_count = len(doc.paragraphs)
    analysis.heading_count = sum(
        1 for p in doc.paragraphs if p.style.name.startswith('Heading')
    )

    text = '\n'.join(full_text)

    # Tìm mục tài liệu tham khảo
    lines = text.split('\n')
    for i, line in enumerate(lines):
        if RE_BIBLIOGRAPHY_HEADING.search(line.strip().lower()):
            analysis.reference_section_start = i
            break

    # Trích xuất tài liệu tham khảo
    ref_lines = []
    if analysis.reference_section_start is not None:
        for i in range(analysis.reference_section_start + 1, len(lines)):
            stripped = lines[i].strip()
            if stripped:
                ref_lines.append(stripped)
            elif ref_lines:
                # Dòng trống sau khi đã có ref -> kết thúc
                pass
    analysis.raw_references = ref_lines

    # Parse tài liệu tham khảo
    if ref_lines:
        ref_text = '\n'.join(ref_lines)
        analysis.parsed_references = parse_references(ref_text)

    # Tìm citation trong body
    body_text = '\n'.join(lines[:analysis.reference_section_start]
                          if analysis.reference_section_start else lines)
    for para_idx, para in enumerate(doc.paragraphs):
        if (analysis.reference_section_start is not None
                and para_idx >= analysis.reference_section_start):
            break
        for match in RE_CITATION.finditer(para.text):
            nums = parse_citation_numbers(match.group(1))
            for n in nums:
                analysis.citations.append((para_idx, match.group(0), n))
            analysis.cited_numbers.extend(nums)

    analysis.cited_numbers = sorted(set(analysis.cited_numbers))

    return analysis


# ---------------------------------------------------------------------------
# Crossref validation
# ---------------------------------------------------------------------------
def validate_references(analysis: DocAnalysis,
                        checker: Optional[CrossrefChecker] = None) -> DocAnalysis:
    """Xác thực tài liệu tham khảo qua Crossref."""
    if checker is None:
        checker = CrossrefChecker()

    for ref in analysis.parsed_references:
        doi = ref.doi
        if not doi:
            doi = extract_doi(ref.raw_text)
            if doi:
                ref.doi = doi

        if ref.doi:
            result = checker.lookup_doi(ref.doi)
            analysis.crossref_results[ref.doi] = result
            if result and result.error:
                analysis.add_issue(
                    f'Tài liệu #{ref.index}: DOI {ref.doi} - {result.error}'
                )
            elif result and result.confidence < 0.5:
                analysis.add_issue(
                    f'Tài liệu #{ref.index}: DOI {ref.doi} - độ tin cậy thấp '
                    f'({result.confidence:.0%})'
                )
        else:
            # Thử search
            query = ref.title or ref.raw_text[:100]
            if query:
                hits = checker.search(query, limit=1)
                if hits and hits[0].doi:
                    analysis.add_issue(
                        f'Tài liệu #{ref.index}: không có DOI - gợi ý '
                        f'doi:{hits[0].doi} ({hits[0].title[:50]}...)'
                    )
                else:
                    analysis.add_issue(
                        f'Tài liệu #{ref.index}: không có DOI và không tìm '
                        f'thấy trên Crossref'
                    )

    return analysis


# ---------------------------------------------------------------------------
# Auto-number references in document
# ---------------------------------------------------------------------------
def auto_number_in_docx(filepath: str, output_path: Optional[str] = None,
                        inplace: bool = False) -> str:
    """Đánh số lại tài liệu tham khảo trong file .docx.

    Args:
        filepath: Đường dẫn file .docx
        output_path: Đường dẫn output (nếu None, dùng filepath + '_numbered.docx')
        inplace: Ghi đè file gốc

    Returns:
        Đường dẫn file đã xử lý
    """
    if not output_path and not inplace:
        base, ext = os.path.splitext(filepath)
        output_path = f'{base}_numbered{ext}'
    elif inplace:
        output_path = filepath

    doc = Document(filepath)
    analysis = analyze_docx(filepath)

    # Parse citation trong body
    full_text = []
    for para in doc.paragraphs:
        full_text.append(para.text)
    text = '\n'.join(full_text)

    # Nếu citation dạng text [Author Year], đánh số tự động
    from src.numbering import RE_CITATION_TEXT, auto_number_by_appearance
    has_text_refs = bool(RE_CITATION_TEXT.search(text))

    if has_text_refs:
        # Đánh số theo thứ tự xuất hiện
        new_text, key_to_num = auto_number_by_appearance(text)

        # Cập nhật danh mục tài liệu theo số mới
        lines = new_text.split('\n')
        # TODO: cập nhật danh sách reference dựa trên key_to_num
        # Cần mapping từ key -> ParsedReference

        # Ghi lại document
        _write_text_to_docx(doc, lines)
    else:
        # Đánh số lại tuần tự từ 1
        if analysis.parsed_references:
            old_to_new = {}
            for i, ref in enumerate(analysis.parsed_references, 1):
                old_num = ref.index
                if old_num is not None and old_num != i:
                    old_to_new[old_num] = i

            if old_to_new:
                # Cập nhật citation trong body
                new_body = []
                end_idx = (analysis.reference_section_start
                          if analysis.reference_section_start else len(lines))
                for i in range(end_idx):
                    new_body.append(
                        renumber_document_text(lines[i], old_to_new)
                    )
                new_body.extend(lines[end_idx:])
                lines = new_body

                # Cập nhật số trong danh mục
                ref_lines = []
                for i, ref in enumerate(analysis.parsed_references, 1):
                    ref_lines.append(f'{i}. {ref.raw_text}')
                if analysis.reference_section_start is not None:
                    lines = (lines[:analysis.reference_section_start + 1]
                             + ref_lines)
                else:
                    lines = lines + ['', 'TÀI LIỆU THAM KHẢO', ''] + ref_lines

        _write_text_to_docx(doc, lines)

    doc.save(output_path)
    logger.info(f'Đã lưu file đã đánh số: {output_path}')
    return output_path


def _write_text_to_docx(doc: Document, lines: List[str]):
    """Ghi text vào document paragraphs."""
    for i, para in enumerate(doc.paragraphs):
        if i < len(lines):
            # Giữ nguyên style, chỉ sửa text
            for run in para.runs:
                run.text = ''
            if para.runs:
                para.runs[0].text = lines[i]
            else:
                para.text = lines[i]


# ---------------------------------------------------------------------------
# Generate reference list từ CrossRef
# ---------------------------------------------------------------------------
def generate_validated_ref_list(refs: List[ParsedReference],
                                checker: Optional[CrossrefChecker] = None,
                                format: str = 'icmje') -> List[str]:
    """Tạo danh sách tài liệu đã được xác thực qua Crossref."""
    if checker is None:
        checker = CrossrefChecker()

    output = []
    for i, ref in enumerate(refs, 1):
        if ref.doi:
            meta = checker.lookup_doi(ref.doi)
            if meta and not meta.error:
                formatted = meta.format_icmje()
                output.append(f'{i}. {formatted} [Verified]')
                continue

        # Fallback: dùng parsed version
        if format == 'icmje':
            formatted = ref.icmje_str()
        else:
            formatted = ref.raw_text
        output.append(f'{i}. {formatted}')

    checker.close()
    return output


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def generate_report(analysis: DocAnalysis) -> str:
    """Tạo báo cáo text về tình trạng tài liệu tham khảo."""
    lines = []
    lines.append('=' * 60)
    lines.append('BÁO CÁO KIỂM TRA TÀI LIỆU THAM KHẢO')
    lines.append('=' * 60)
    lines.append(f'File: {os.path.basename(analysis.filepath)}')
    lines.append(f'Tổng số đoạn: {analysis.paragraph_count}')
    lines.append(f'Tổng số heading: {analysis.heading_count}')
    lines.append('')

    # Tài liệu tham khảo
    lines.append(f'Tài liệu tham khảo: {len(analysis.parsed_references)}')
    lines.append(f'Citation trong văn bản: {len(set(analysis.cited_numbers))}')
    lines.append('')

    # Kiểm tra
    lines.append('--- KIỂM TRA DOI / CROSSREF ---')
    validated_count = sum(
        1 for d in analysis.crossref_results.values()
        if d and not d.error
    )
    no_doi_count = sum(
        1 for ref in analysis.parsed_references if not ref.doi
    )
    lines.append(f'DOI hợp lệ: {validated_count}')
    lines.append(f'Không có DOI: {no_doi_count}')

    # Vấn đề
    if analysis.issues:
        lines.append('')
        lines.append('--- VẤN ĐỀ CẦN XỬ LÝ ---')
        for issue in analysis.issues[:20]:
            lines.append(f'  - {issue}')
        if len(analysis.issues) > 20:
            lines.append(f'  ... và {len(analysis.issues) - 20} vấn đề khác')

    lines.append('')
    lines.append('=' * 60)
    return '\n'.join(lines)


# ---------------------------------------------------------------------------
# CLI helpers
# ---------------------------------------------------------------------------
def process_document(filepath: str, check_crossref: bool = True,
                     auto_number: bool = False) -> DocAnalysis:
    """Xử lý toàn bộ một document."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f'File không tồn tại: {filepath}')

    analysis = analyze_docx(filepath)

    if check_crossref:
        print('Đang kiểm tra Crossref...')
        analysis = validate_references(analysis)

    if auto_number:
        print('Đang đánh số tự động...')
        auto_number_in_docx(filepath, inplace=True)

    return analysis


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)

    # Test với file Word trên desktop
    test_file = '/Users/phanduc/Desktop/ĐỀ TÀI/Tong_Quan_Y_Van_U_Nhay_Xoang_Canh_Mui.docx'
    if os.path.exists(test_file):
        print(f'Đang phân tích: {test_file}')
        analysis = analyze_docx(test_file)
        print(f'Số đoạn: {analysis.paragraph_count}')
        print(f'Số heading: {analysis.heading_count}')
        print(f'Citation: {len(analysis.cited_numbers)} số khác nhau')
        print(f'Tài liệu: {len(analysis.parsed_references)}')
        print(f'Có DOI: {sum(1 for r in analysis.parsed_references if r.doi)}')

        # Test validate
        print('\nĐang xác thực Crossref...')
        analysis = validate_references(analysis)
        print(generate_report(analysis))
    else:
        print(f'File không tồn tại: {test_file}')
