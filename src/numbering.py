"""
numbering.py — Đánh số tự động tài liệu tham khảo trong document.

Tính năng:
1. Đánh số citation trong văn bản (dạng [1], [2-3], [1,3,5])
2. Đánh số danh mục tài liệu tham khảo ở cuối
3. Sắp xếp và đánh số lại toàn bộ
4. Phát hiện và xử lý citation trùng lặp
"""

import re
from typing import List, Dict, Set, Tuple, Optional

# ---------------------------------------------------------------------------
# Regex patterns
# ---------------------------------------------------------------------------
# Citation dạng: [1], [1,2], [1-3], [1,3-5], [1, 2, 3]
RE_CITATION = re.compile(r'\[(\d+(?:\s*[\-,]\s*\d+)*)\]')

# Citation có chữ: [Lund 2014], [Scangas et al. 2019]
RE_CITATION_TEXT = re.compile(r'\[([A-ZÀ-Ỹ][a-zà-Ỹ]+(?:\s+et\s+al\.?)?(?:\s+&\s+[A-ZÀ-Ỹ][a-zà-Ỹ]+)?,\s*\d{4})\]')

# Phát hiện dòng bắt đầu danh mục
RE_BIBLIOGRAPHY_HEADING = re.compile(
    r'(?:t[àa]i\s+li[eệ]u\s+tham\s+kh[ảa]o|references|bibliography|works\s+cited)',
    re.IGNORECASE
)

# ---------------------------------------------------------------------------
# Citation utilities
# ---------------------------------------------------------------------------
def parse_citation_numbers(citation: str) -> List[int]:
    """Giải mã citation string thành list số.

    Ví dụ:
    "1" -> [1]
    "1,2,3" -> [1,2,3]
    "1-3" -> [1,2,3]
    "1,3-5" -> [1,3,4,5]
    """
    numbers = set()
    parts = re.split(r'[,;]\s*', citation)
    for part in parts:
        part = part.strip()
        if '-' in part:
            try:
                start, end = part.split('-', 1)
                for n in range(int(start.strip()), int(end.strip()) + 1):
                    numbers.add(n)
            except ValueError:
                pass
        elif part:
            try:
                numbers.add(int(part))
            except ValueError:
                pass
    return sorted(numbers)


def format_citation(numbers: List[int]) -> str:
    """Format list số thành citation string.

    [1,2,3] -> "1-3"
    [1,2,4] -> "1,2,4"
    [1,2,3,5,6,7] -> "1-3,5-7"
    """
    if not numbers:
        return ''
    nums = sorted(set(numbers))
    ranges = []
    start = nums[0]
    end = nums[0]
    for n in nums[1:]:
        if n == end + 1:
            end = n
        else:
            if start == end:
                ranges.append(str(start))
            else:
                ranges.append(f'{start}-{end}')
            start = n
            end = n
    if start == end:
        ranges.append(str(start))
    else:
        ranges.append(f'{start}-{end}')
    return ','.join(ranges)


def renumber_document_text(text: str, old_to_new: Dict[int, int]) -> str:
    """Đánh số lại citation trong text dựa trên mapping old->new."""
    def replace_match(m: re.Match) -> str:
        content = m.group(1)
        old_nums = parse_citation_numbers(content)
        new_nums = []
        for n in old_nums:
            if n in old_to_new:
                new_nums.append(old_to_new[n])
        if not new_nums:
            return m.group(0)  # giữ nguyên nếu không map được
        return '[' + format_citation(new_nums) + ']'

    return RE_CITATION.sub(replace_match, text)


# ---------------------------------------------------------------------------
# Extract reference list từ document text
# ---------------------------------------------------------------------------
def extract_reference_list(text: str) -> Tuple[List[str], int]:
    """Trích xuất danh sách tài liệu tham khảo từ text.

    Returns:
        (list_of_refs, line_start_index)
    """
    lines = text.split('\n')
    ref_start = -1
    refs = []

    for i, line in enumerate(lines):
        stripped = line.strip().lower()
        if RE_BIBLIOGRAPHY_HEADING.search(stripped):
            ref_start = i + 1
            break

    if ref_start < 0:
        return [], -1

    for i in range(ref_start, len(lines)):
        stripped = lines[i].strip()
        if stripped:
            refs.append(stripped)

    return refs, ref_start


# ---------------------------------------------------------------------------
# Auto-number: tạo số thứ tự cho tài liệu theo thứ tự xuất hiện
# ---------------------------------------------------------------------------
def auto_number_by_appearance(text: str) -> Tuple[str, Dict[str, int]]:
    """Đánh số tài liệu tham khảo theo thứ tự xuất hiện trong văn bản.

    Dùng citation dạng text [Author Year] -> đánh số.

    Returns:
        (text_đã_đánh_số, mapping_từ_key_sang_số)
    """
    # Tìm tất cả citation dạng text
    citations = RE_CITATION_TEXT.findall(text)
    # Loại bỏ trùng và giữ thứ tự
    seen: Set[str] = set()
    ordered_citations: List[str] = []
    for c in citations:
        if c not in seen:
            seen.add(c)
            ordered_citations.append(c)

    # Tạo mapping
    key_to_num: Dict[str, int] = {}
    num = 1
    for c in ordered_citations:
        if c not in key_to_num:
            key_to_num[c] = num
            num += 1

    # Thay thế trong text
    def replace_text_ref(m: re.Match) -> str:
        key = m.group(1)
        if key in key_to_num:
            return f'[{key_to_num[key]}]'
        return m.group(0)

    result = RE_CITATION_TEXT.sub(replace_text_ref, text)
    return result, key_to_num


# ---------------------------------------------------------------------------
# Validate numbering
# ---------------------------------------------------------------------------
class NumberingValidator:
    """Kiểm tra tính hợp lệ của việc đánh số tài liệu tham khảo."""

    def __init__(self):
        self.issues: List[str] = []

    def validate(self, body_text: str, ref_text: str) -> List[str]:
        """Kiểm tra toàn bộ việc đánh số.

        Returns:
            Danh sách vấn đề phát hiện được.
        """
        self.issues = []

        # 1. Kiểm tra citation trong body có reference tương ứng không
        body_refs = set()
        for match in RE_CITATION.finditer(body_text):
            nums = parse_citation_numbers(match.group(1))
            body_refs.update(nums)

        # 2. Đếm số reference trong danh mục
        refs, _ = extract_reference_list(ref_text)
        num_refs = len(refs)

        # 3. Kiểm tra số thứ tự reference vượt quá danh sách
        max_body = max(body_refs) if body_refs else 0
        if max_body > num_refs:
            self.issues.append(
                f'Citation [{max_body}] vượt quá số tài liệu ({num_refs})'
            )

        # 4. Kiểm tra gap: citation có số nhưng không liên tục?
        if body_refs:
            all_nums = sorted(body_refs)
            for i in range(1, len(all_nums)):
                if all_nums[i] - all_nums[i - 1] > 1:
                    # Có gap, không nhất thiết là lỗi
                    pass

        return self.issues


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    # Test parse_citation_numbers
    tests = ['1', '1,2,3', '1-3', '1,3-5', '1,3,5-7']
    for t in tests:
        print(f'  {t:10s} -> {parse_citation_numbers(t)}')

    # Test format_citation
    tests2 = [[1], [1,2,3], [1,2,4], [1,2,3,5,6,7]]
    for t in tests2:
        print(f'  {str(t):20s} -> [{format_citation(t)}]')

    # Test renumber
    old_to_new = {1: 3, 2: 1, 3: 2}
    sample = 'The study [1] found significant results [1,2-3].'
    print(f'\n  Before: {sample}')
    print(f'  After:  {renumber_document_text(sample, old_to_new)}')
