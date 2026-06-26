"""
crossref_checker.py — Tra cứu và xác thực tài liệu tham khảo qua Crossref API.

Sử dụng API REST công cộng của Crossref (miễn phí, không cần API key).
Tài liệu: https://api.crossref.org/swagger-ui/index.html
"""

import json
import re
import time
import logging
from typing import Optional, Dict, List, Tuple
from urllib.parse import quote, urlencode

import requests

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Hằng số
# ---------------------------------------------------------------------------
CROSSREF_BASE = 'https://api.crossref.org/works'
USER_AGENT = 'DOI-Validator-Word/1.0 (mailto:user@example.com)'
REQUEST_DELAY = 0.5  # giây giữa các request, tránh rate-limit

# ---------------------------------------------------------------------------
# Kiểu dữ liệu
# ---------------------------------------------------------------------------
class ReferenceMetadata:
    """Kết quả tra cứu từ Crossref."""
    def __init__(self, **kwargs):
        self.doi: Optional[str] = kwargs.get('doi')
        self.title: Optional[str] = kwargs.get('title')
        self.authors: List[Dict] = kwargs.get('authors', [])
        self.journal: Optional[str] = kwargs.get('journal')
        self.year: Optional[int] = kwargs.get('year')
        self.volume: Optional[str] = kwargs.get('volume')
        self.issue: Optional[str] = kwargs.get('issue')
        self.pages: Optional[str] = kwargs.get('pages')
        self.publisher: Optional[str] = kwargs.get('publisher')
        self.url: Optional[str] = kwargs.get('url')
        self.type: Optional[str] = kwargs.get('type')
        self.isbn: Optional[str] = kwargs.get('isbn')
        self.confidence: float = kwargs.get('confidence', 0.0)  # 0.0 - 1.0
        self.raw_query: Optional[str] = kwargs.get('raw_query')
        self.error: Optional[str] = kwargs.get('error')

    def format_icmje(self) -> str:
        """Định dạng theo chuẩn ICMJE (Vancouver)."""
        if self.error:
            return self.raw_query or '[Không tìm thấy]'
        parts = []
        # Tác giả: họ + viết tắt tên
        author_str = ', '.join(
            f"{a.get('family', '?')} {''.join([f'{x[0]}.' for x in a.get('given', '').split() if x])}"
            if a.get('family') else '?'
            for a in self.authors[:6]
        )
        if len(self.authors) > 6:
            author_str += ', et al.'
        if author_str:
            parts.append(author_str)

        # Title
        if self.title:
            title_clean = re.sub(r'[.!]+$', '', self.title)
            parts.append(title_clean)

        # Journal / Publisher
        if self.journal:
            parts.append(self.journal)
        elif self.publisher:
            parts.append(self.publisher)

        # Năm
        if self.year:
            parts.append(str(self.year))

        # Volume + Issue + Pages
        vol_issue = ''
        if self.volume:
            vol_issue = self.volume
        if self.issue:
            vol_issue += f'({self.issue})'
        if self.pages:
            vol_issue += f':{self.pages}'
        if vol_issue:
            parts[-1] = parts[-1] + ';' + vol_issue if parts else vol_issue

        # DOI
        if self.doi:
            parts.append(f'doi:{self.doi}')

        return '. '.join(parts) + '.'

    def to_dict(self) -> Dict:
        return {
            'doi': self.doi,
            'title': self.title,
            'authors': self.authors,
            'journal': self.journal,
            'year': self.year,
            'volume': self.volume,
            'issue': self.issue,
            'pages': self.pages,
            'publisher': self.publisher,
            'type': self.type,
            'confidence': self.confidence,
        }

    def __repr__(self):
        return f'<ReferenceMetadata doi={self.doi!r} title={self.title!r}>'


# ---------------------------------------------------------------------------
# Crossref checker
# ---------------------------------------------------------------------------
class CrossrefChecker:
    """Tra cứu thông tin tài liệu tham khảo qua Crossref."""

    def __init__(self, user_agent: str = USER_AGENT, delay: float = REQUEST_DELAY):
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': user_agent})
        self.delay = delay
        self._last_request = 0.0

    def _rate_limit(self):
        """Đảm bảo khoảng cách giữa các request."""
        elapsed = time.time() - self._last_request
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self._last_request = time.time()

    # ----- Tra cứu theo DOI -----
    def lookup_doi(self, doi: str) -> Optional[ReferenceMetadata]:
        """Tra cứu một DOI và trả về metadata."""
        doi_clean = doi.strip().lower()
        if doi_clean.startswith('doi:'):
            doi_clean = doi_clean[4:]
        if not doi_clean:
            return ReferenceMetadata(error='DOI rỗng', raw_query=doi)

        self._rate_limit()
        url = f'{CROSSREF_BASE}/{quote(doi_clean, safe="")}'
        try:
            resp = self.session.get(url, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                return self._parse_message(data.get('message', {}),
                                           confidence=1.0, raw_query=doi)
            elif resp.status_code == 404:
                logger.warning(f'DOI không tìm thấy: {doi_clean}')
                return ReferenceMetadata(
                    error='DOI không tồn tại trong Crossref',
                    doi=doi_clean, raw_query=doi, confidence=0.0
                )
            else:
                logger.error(f'Crossref HTTP {resp.status_code}: {resp.text[:200]}')
                return ReferenceMetadata(
                    error=f'Lỗi HTTP {resp.status_code}',
                    raw_query=doi
                )
        except requests.RequestException as e:
            logger.exception(f'Lỗi kết nối Crossref: {e}')
            return ReferenceMetadata(error=str(e), raw_query=doi)

    # ----- Tra cứu theo query text -----
    def search(self, query: str, limit: int = 5) -> List[ReferenceMetadata]:
        """Tìm kiếm tài liệu theo query text."""
        self._rate_limit()
        params = {
            'query.title': query,
            'rows': limit,
            'sort': 'relevance',
            'order': 'desc',
        }
        url = f'{CROSSREF_BASE}?{urlencode(params)}'
        try:
            resp = self.session.get(url, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                items = data.get('message', {}).get('items', [])
                return [
                    self._parse_message(item, confidence=0.5, raw_query=query)
                    for item in items
                ]
            return []
        except requests.RequestException:
            logger.exception('Lỗi khi search Crossref')
            return []

    # ----- Batch lookup -----
    def batch_lookup(self, items: List[Tuple[str, str]]) -> List[ReferenceMetadata]:
        """
        Tra cứu hàng loạt.
        items: list of (type, value) với type là 'doi' hoặc 'text'
        """
        results = []
        for ref_type, value in items:
            if ref_type == 'doi':
                results.append(self.lookup_doi(value))
            elif ref_type == 'text':
                hits = self.search(value, limit=1)
                if hits:
                    meta = hits[0]
                    meta.raw_query = value
                    results.append(meta)
                else:
                    results.append(ReferenceMetadata(
                        error='Không tìm thấy', raw_query=value
                    ))
            else:
                results.append(ReferenceMetadata(
                    error=f'Unknown type: {ref_type}', raw_query=value
                ))
        return results

    # ----- Parsing -----
    def _parse_message(self, msg: Dict, confidence: float = 0.5,
                       raw_query: Optional[str] = None) -> ReferenceMetadata:
        """Parse Crossref message JSON thành ReferenceMetadata."""
        doi = msg.get('DOI')
        title = ''
        if msg.get('title'):
            title = msg['title'][0]

        authors = []
        for author in msg.get('author', []):
            authors.append({
                'family': author.get('family', ''),
                'given': author.get('given', ''),
                'orcid': author.get('ORCID', ''),
            })

        journal = ''
        if msg.get('container-title'):
            journal = msg['container-title'][0]
        elif msg.get('publisher'):
            journal = msg['publisher']

        year = None
        if msg.get('published-print', {}).get('date-parts'):
            year = msg['published-print']['date-parts'][0][0]
        elif msg.get('published-online', {}).get('date-parts'):
            year = msg['published-online']['date-parts'][0][0]
        elif msg.get('issued', {}).get('date-parts'):
            year = msg['issued']['date-parts'][0][0]
        elif msg.get('created', {}).get('date-parts'):
            year = msg['created']['date-parts'][0][0]

        volume = ''
        if msg.get('volume'):
            volume = str(msg['volume'])
        issue = ''
        if msg.get('issue'):
            issue = str(msg['issue'])

        pages = ''
        if msg.get('page'):
            pages = msg['page']
        elif msg.get('article-number'):
            pages = msg['article-number']

        publisher = msg.get('publisher', '')
        url = msg.get('URL', '')
        pub_type = msg.get('type', '')
        isbn = ''
        if msg.get('ISBN'):
            isbn = msg['ISBN'][0] if isinstance(msg['ISBN'], list) else msg['ISBN']

        return ReferenceMetadata(
            doi=doi, title=title, authors=authors,
            journal=journal, year=year, volume=volume,
            issue=issue, pages=pages, publisher=publisher,
            url=url, type=pub_type, isbn=isbn,
            confidence=confidence, raw_query=raw_query,
        )

    def close(self):
        self.session.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


# ---------------------------------------------------------------------------
# Helper: trích xuất DOI từ text
# ---------------------------------------------------------------------------
DOI_PATTERN = re.compile(
    r'(?:doi:\s*)?(?:https?://(?:dx\.)?doi\.org/)?(10\.\d{4,}/[^\s,;}]+)',
    re.IGNORECASE
)

def extract_doi(text: str) -> Optional[str]:
    """Trích xuất DOI từ text."""
    match = DOI_PATTERN.search(text)
    if match:
        doi = match.group(1)
        # Loại bỏ dấu câu cuối
        doi = re.sub(r'[.,;:)\]}>]+$', '', doi)
        return doi
    return None

def extract_all_dois(text: str) -> List[str]:
    """Trích xuất tất cả DOI từ text."""
    matches = DOI_PATTERN.findall(text)
    return [re.sub(r'[.,;:)\]}>]+$', '', d) for d in matches]


# ---------------------------------------------------------------------------
# Demo / test
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    checker = CrossrefChecker()

    # Test 1: lookup DOI
    result = checker.lookup_doi('10.1007/s12105-012-0359-2')
    print('=== Lookup DOI ===')
    print(f'  Title: {result.title}')
    print(f'  Authors: {len(result.authors)}')
    print(f'  Journal: {result.journal}')
    print(f'  Year: {result.year}')
    print(f'  ICMJE: {result.format_icmje()[:120]}...')

    # Test 2: trích xuất DOI
    text = 'doi:10.1007/s12105-012-0359-2 and https://doi.org/10.7759/cureus.41986'
    print(f'\n=== Trích xuất DOI ===')
    print(f'  Extracted: {extract_all_dois(text)}')

    # Test 3: search
    print(f'\n=== Search ===')
    hits = checker.search('paranasal sinus mucocele', limit=3)
    for h in hits:
        print(f'  - [{h.confidence:.0%}] {h.title} ({h.year})')

    checker.close()
