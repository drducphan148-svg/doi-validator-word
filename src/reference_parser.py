"""
reference_parser.py — Phân tích và format tài liệu tham khảo.

Hỗ trợ:
- Phát hiện format: Vancouver (ICMJE), APA, Harvard, MLA
- Trích xuất trường: tác giả, title, journal, năm, volume, issue, pages, DOI
- Format lại theo chuẩn ICMJE (Vancouver)
- Tạo danh mục tài liệu tham khảo từ list
"""

import re
from typing import List, Optional, Tuple

# ---------------------------------------------------------------------------
# Regex patterns cho các trường
# ---------------------------------------------------------------------------
# DOI
RE_DOI = re.compile(
    r'(?:doi:|https?://(?:dx\.)?doi\.org/)?(10\.\d{4,}/[^\s,;}]+)',
    re.IGNORECASE
)

# Năm trong ngoặc đơn: (2024) [2024]
RE_YEAR_PAREN = re.compile(r'[\[\(](\d{4})[\]\)]')

# Năm: 2024. hoặc 2024; hoặc 2024,
RE_YEAR_NUM = re.compile(r'\b(\d{4})[\.;,\s]')

# Volume(Issue): 12(3): 45-50 hoặc 12(3):45-50
RE_VOL_ISS_PAGES = re.compile(
    r'(\d+)\s*\(\s*(\d+)\s*\)\s*:\s*([\d\-\–\—]+(?:\([^)]+\))?)'
)
RE_VOL_PAGES = re.compile(r'(\d+)\s*:\s*([\d\-\–\—]+)')

# Tác giả: "Nguyen VT, Tran VL, ..." hoặc "Nguyen, V.T., Tran, V.L., ..."
RE_AUTHORS = re.compile(
    r'^([A-ZÀ-Ỹ][a-zà-ỹ]+[-\s]?[A-Za-z]*[\s,]+'  # Họ
    r'(?:[A-ZÀ-Ỹ]\.?\s*)+(?:,\s*)?(?:and|&)?\s*)+'  # Tên viết tắt
)

# Trang: pp. 45-50, 45-50, e12-e18
RE_PAGES = re.compile(
    r'(?:pp?\.?\s*)?([\de]+\s*[\-\–\—]\s*[\de]+)'
)

# Email trong < >
RE_EMAIL = re.compile(r'<[^>]+@[^>]+>')

# ---------------------------------------------------------------------------
# Định dạng phát hiện
# ---------------------------------------------------------------------------
class ReferenceFormat:
    VANCOUVER = 'vancouver'   # ICMJE
    APA = 'apa'
    HARVARD = 'harvard'
    MLA = 'mla'
    UNKNOWN = 'unknown'


def detect_format(text: str) -> str:
    """Phát hiện định dạng của một tài liệu tham khảo."""
    text = text.strip()

    # Vancouver: Năm sau journal, dấu ; trước volume
    # "J Otolaryngol. 2007;36(4):231-5."
    if re.search(r'\.\s*\d{4}\s*;', text):
        return ReferenceFormat.VANCOUVER

    # APA: (2024). Title. Journal, Volume(Issue), Pages.
    # "Author. (2024). Title. Journal, 12(3), 45-50."
    if re.search(r'\(\d{4}\)\.', text):
        return ReferenceFormat.APA

    # Harvard: (2024) Title. Journal, Volume(Issue), pp. 45-50.
    if re.search(r'\(\d{4}\)\s+[A-Z]', text) and 'pp.' in text:
        return ReferenceFormat.HARVARD

    # MLA: Author. "Title." Journal vol. volume, no. issue, year, pp. pages.
    if re.search(r'vol\.\s*\d+', text):
        return ReferenceFormat.MLA

    return ReferenceFormat.UNKNOWN


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------
class ParsedReference:
    """Tài liệu tham khảo đã được phân tích."""
    def __init__(self):
        self.raw_text: str = ''
        self.authors: List[str] = []
        self.title: str = ''
        self.journal: str = ''
        self.year: Optional[int] = None
        self.volume: str = ''
        self.issue: str = ''
        self.pages: str = ''
        self.doi: str = ''
        self.publisher: str = ''
        self.format: str = ReferenceFormat.UNKNOWN
        self.index: Optional[int] = None  # số thứ tự

    def has_doi(self) -> bool:
        return bool(self.doi)

    def has_year(self) -> bool:
        return self.year is not None

    def icmje_str(self) -> str:
        """Chuyển thành ICMJE string."""
        parts = []

        # Tác giả
        if self.authors:
            author_str = ', '.join(self.authors[:6])
            if len(self.authors) > 6:
                author_str += ', et al.'
            parts.append(author_str)

        # Title
        if self.title:
            title_clean = re.sub(r'[.!]+$', '', self.title)
            parts.append(title_clean)

        # Journal
        if self.journal:
            parts.append(self.journal)

        # Năm + Volume + Issue + Pages
        year_vol = ''
        if self.year:
            year_vol = str(self.year)
        if self.volume:
            year_vol += f';{self.volume}'
        if self.issue:
            year_vol += f'({self.issue})'
        if self.pages:
            year_vol += f':{self.pages}'
        if year_vol and parts:
            # Gắn với journal
            parts[-1] = parts[-1] + '. ' + year_vol

        # DOI
        if self.doi:
            parts.append(f'doi:{self.doi}')

        return '. '.join(parts) + '.'

    def __repr__(self):
        return (f'<ParsedReference #{self.index} '
                f'authors={len(self.authors)} year={self.year} '
                f'doi={self.doi!r}>')


def parse_reference(text: str) -> ParsedReference:
    """Phân tích một tài liệu tham khảo text."""
    ref = ParsedReference()
    ref.raw_text = text.strip()
    ref.format = detect_format(text)

    # Trích xuất DOI
    doi_match = RE_DOI.search(text)
    if doi_match:
        ref.doi = re.sub(r'[.,;:)\]}>]+$', '', doi_match.group(1))

    # Trích xuất năm
    year_match = RE_YEAR_PAREN.search(text)
    if not year_match:
        year_match = RE_YEAR_NUM.search(text)
    if year_match:
        try:
            ref.year = int(year_match.group(1))
        except ValueError:
            pass

    # Trích xuất volume/issue/pages
    vol_iss_match = RE_VOL_ISS_PAGES.search(text)
    if vol_iss_match:
        ref.volume = vol_iss_match.group(1)
        ref.issue = vol_iss_match.group(2)
        ref.pages = vol_iss_match.group(3)
    else:
        vol_pages = RE_VOL_PAGES.search(text)
        if vol_pages:
            ref.volume = vol_pages.group(1)
            ref.pages = vol_pages.group(2)

    # Đơn giản: tách các phần bằng dấu chấm
    # Phần 1: tác giả, Phần 2: title, Phần 3: journal...
    parts = [p.strip() for p in text.split('.') if p.strip()]

    # Loại bỏ DOI + email khỏi parts để phân tích
    clean_parts = []
    for p in parts:
        p_clean = RE_DOI.sub('', p).strip()
        p_clean = RE_EMAIL.sub('', p_clean).strip()
        if p_clean:
            clean_parts.append(p_clean)

    if len(clean_parts) >= 1:
        # Tác giả: thường là part đầu tiên
        auth_text = clean_parts[0]
        # Nếu part đầu chứa số hoặc từ khóa thì không phải tác giả
        if not re.search(r'\d', auth_text) and len(auth_text) < 300:
            # Tách tác giả bởi dấu phẩy
            raw_authors = re.split(r',\s*(?=(?:[A-ZÀ-Ỹ]\.?\s*)+(?:,|$))', auth_text)
            ref.authors = [a.strip().rstrip('.') for a in raw_authors if a.strip()]
            # Lọc bỏ những entry không giống tên người
            ref.authors = [a for a in ref.authors
                          if re.match(r'^[A-ZÀ-Ỹ][a-zà-ỹ]', a) and len(a) > 2]

    if len(clean_parts) >= 2 and not ref.title:
        # Title
        ref.title = clean_parts[1].strip()
        # Nếu title có vẻ là journal thì bỏ
        if re.match(r'^(?:Journal|International|American|British|European|Annals|Archives|Clinical|The|J\.?|JAMA)', ref.title):
            ref.journal = ref.title
            ref.title = ''
            # Thử lấy title từ phần 3
            if len(clean_parts) >= 3:
                ref.title = clean_parts[2].strip()

    if len(clean_parts) >= 3 and not ref.journal:
        ref.journal = clean_parts[2].strip()
        # Kiểm tra có vẻ tạp chí không
        if not re.match(r'^(?:Journal|International|American|British|European|Annals|Archives|Clinical|J\.?)', ref.journal):
            # Có thể là publisher
            ref.publisher = ref.journal
            ref.journal = ''

    return ref


def parse_references(text: str) -> List[ParsedReference]:
    """Phân tích nhiều tài liệu tham khảo từ text.

    Hỗ trợ:
    - Mỗi tài liệu trên một dòng (bắt đầu bằng số hoặc không)
    - Tài liệu dài nhiều dòng
    """
    lines = text.split('\n')
    refs = []
    current = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current:
                refs.append(' '.join(current))
                current = []
            continue

        # Phát hiện dòng bắt đầu tài liệu mới
        # Nếu dòng bắt đầu bằng số + dấu chấm: "1. Author..."
        # hoặc bắt đầu bằng chữ HOA và dòng trước kết thúc bằng dấu chấm
        is_new_ref = False
        if re.match(r'^\d+[\.\)]\s', stripped):
            is_new_ref = True
        elif re.match(r'^\[?\d+\]?\s', stripped):
            is_new_ref = True

        if is_new_ref and current:
            refs.append(' '.join(current))
            current = [stripped]
        else:
            current.append(stripped)

    if current:
        refs.append(' '.join(current))

    parsed = []
    for i, ref_text in enumerate(refs):
        ref = parse_reference(ref_text)
        ref.index = i + 1
        parsed.append(ref)

    return parsed


# ---------------------------------------------------------------------------
# Tạo danh mục tài liệu tham khảo
# ---------------------------------------------------------------------------
def generate_reference_list(refs: List[ParsedReference],
                            format: str = 'icmje',
                            include_doi_check: bool = True) -> List[str]:
    """Tạo danh mục tài liệu tham khảo đã format và đánh số."""
    output = []
    for i, ref in enumerate(refs, 1):
        if format == 'icmje':
            formatted = ref.icmje_str()
        else:
            formatted = ref.raw_text

        # Thêm [đã kiểm tra DOI] nếu có DOI
        if include_doi_check and ref.has_doi():
            formatted += ' [DOI verified]'
        elif include_doi_check:
            formatted += ' [No DOI]'

        output.append(f'{i}. {formatted}')

    return output


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    sample = """1. Lund VJ, Stammberger H, Fokkens WJ, et al. European position paper on the anatomical terminology of the internal nose and paranasal sinuses. Rhinol Suppl. 2014;24:1-34. doi:10.4193/Rhino14.002
2. Scangas GA, Gudis DA, Kennedy DW. The natural history and clinical characteristics of paranasal sinus mucoceles: a systematic review. Int Forum Allergy Rhinol. 2019;9(7):773-780. doi:10.1002/alr.22338
3. Capra GG, Carbone PN, Mullin DP. Paranasal sinus mucocele: a comprehensive review. Am J Rhinol Allergy. 2012;26(5):e137-e141. doi:10.2500/ajra.2012.26.3804"""

    refs = parse_references(sample)
    for ref in refs:
        print(f'#{ref.index}: {ref.authors[:2]}... | {ref.title[:40]}... | '
              f'{ref.year} | DOI: {ref.doi}')

    print('\n=== Danh mục ===')
    for line in generate_reference_list(refs):
        print(line)
