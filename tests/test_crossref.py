#!/usr/bin/env python3
"""
test_crossref.py — Unit test cho CrossRef checker.
"""

import sys
import os
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.crossref_checker import (
    CrossrefChecker, ReferenceMetadata,
    extract_doi, extract_all_dois
)
from src.reference_parser import (
    parse_reference, parse_references, detect_format,
    ReferenceFormat, ParsedReference
)
from src.numbering import (
    parse_citation_numbers, format_citation,
    renumber_document_text, auto_number_by_appearance
)


class TestCrossrefChecker(unittest.TestCase):

    def test_extract_doi(self):
        self.assertEqual(extract_doi('doi:10.1007/s12105-012-0359-2'),
                        '10.1007/s12105-012-0359-2')
        self.assertEqual(extract_doi('https://doi.org/10.1007/s12105-012-0359-2'),
                        '10.1007/s12105-012-0359-2')
        self.assertEqual(extract_doi('10.1007/s12105-012-0359-2'),
                        '10.1007/s12105-012-0359-2')
        self.assertIsNone(extract_doi('không có doi'))

    def test_extract_all_dois(self):
        text = ('doi:10.1007/s12105-012-0359-2 and '
                'https://doi.org/10.7759/cureus.41986')
        dois = extract_all_dois(text)
        self.assertEqual(len(dois), 2)
        self.assertIn('10.1007/s12105-012-0359-2', dois)

    @patch('src.crossref_checker.requests.Session.get')
    def test_lookup_doi_success(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            'message': {
                'DOI': '10.1007/s12105-012-0359-2',
                'title': ['Test Title'],
                'author': [{'family': 'Nguyen', 'given': 'VT'}],
                'container-title': ['Test Journal'],
                'published-print': {'date-parts': [[2020]]},
                'volume': '10',
                'issue': '2',
                'page': '100-5',
                'type': 'journal-article',
            }
        }
        mock_get.return_value = mock_resp

        checker = CrossrefChecker()
        result = checker.lookup_doi('10.1007/s12105-012-0359-2')
        self.assertIsNotNone(result)
        self.assertEqual(result.doi, '10.1007/s12105-012-0359-2')
        self.assertEqual(result.title, 'Test Title')
        self.assertEqual(result.year, 2020)
        self.assertFalse(result.error)

    @patch('src.crossref_checker.requests.Session.get')
    def test_lookup_doi_not_found(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 404
        mock_get.return_value = mock_resp

        checker = CrossrefChecker()
        result = checker.lookup_doi('10.xxxx/notfound')
        self.assertIsNotNone(result)
        self.assertTrue(result.error)


class TestReferenceParser(unittest.TestCase):

    def test_parse_vancouver(self):
        text = ('Lund VJ, Stammberger H, Fokkens WJ, et al. '
                'European position paper on the anatomical terminology. '
                'Rhinol Suppl. 2014;24:1-34.')
        fmt = detect_format(text)
        self.assertEqual(fmt, ReferenceFormat.VANCOUVER)

    def test_parse_apa(self):
        text = 'Lund, V. J. (2014). European position paper. Rhinology, 24, 1-34.'
        fmt = detect_format(text)
        self.assertEqual(fmt, ReferenceFormat.APA)

    def test_parse_reference_basic(self):
        text = ('Lund VJ, Stammberger H. European position paper. '
                'Rhinol Suppl. 2014;24:1-34. doi:10.4193/Rhino14.002')
        ref = parse_reference(text)
        self.assertEqual(ref.year, 2014)
        self.assertEqual(ref.doi, '10.4193/Rhino14.002')
        self.assertTrue(len(ref.authors) > 0)

    def test_parse_multiple_refs(self):
        sample = """1. Lund VJ, et al. European position paper. Rhinol Suppl. 2014;24:1-34.
2. Scangas GA, et al. Natural history of mucoceles. Int Forum Allergy Rhinol. 2019;9(7):773-780."""
        refs = parse_references(sample)
        self.assertEqual(len(refs), 2)
        self.assertEqual(refs[0].index, 1)
        self.assertEqual(refs[1].index, 2)


class TestNumbering(unittest.TestCase):

    def test_parse_citation(self):
        self.assertEqual(parse_citation_numbers('1'), [1])
        self.assertEqual(parse_citation_numbers('1,2,3'), [1, 2, 3])
        self.assertEqual(parse_citation_numbers('1-3'), [1, 2, 3])
        self.assertEqual(parse_citation_numbers('1,3-5'), [1, 3, 4, 5])

    def test_format_citation(self):
        self.assertEqual(format_citation([1]), '1')
        self.assertEqual(format_citation([1, 2, 3]), '1-3')
        self.assertEqual(format_citation([1, 2, 4]), '1-2,4')
        self.assertEqual(format_citation([1, 2, 3, 5, 6]), '1-3,5-6')

    def test_renumber(self):
        old_to_new = {1: 3, 2: 1, 3: 2}
        text = 'Study [1] found [1,2-3].'
        result = renumber_document_text(text, old_to_new)
        # Sau khi map: [1,2,3] -> [3,1,2] -> sorted [1,2,3] -> compact "1-3"
        self.assertEqual(result, 'Study [3] found [1-3].')


if __name__ == '__main__':
    unittest.main()
