"""Local tests for public site figure redaction."""

import unittest
from redact_excluded_assets import redact_content


class RedactionTests(unittest.TestCase):
    def test_excluded_image_is_replaced_with_escaped_alt(self):
        result = redact_content('<p><img alt="A &amp; B" src="../../assets/a.png" /></p>',
                                'verification/example/', lambda p: p == 'assets/a.png')
        self.assertIn('A &amp; B', result)
        self.assertIn('figure unavailable', result)
        self.assertNotIn('src=', result)

    def test_excluded_link_keeps_its_label(self):
        result = redact_content('<a href="../assets/a%20b.png#fig">plot</a>',
                                'example/', lambda p: p == 'assets/a b.png')
        self.assertIn('plot', result)
        self.assertNotIn('href=', result)

    def test_static_report_relative_asset(self):
        result = redact_content('<img src="../../assets/a.png" alt="plot">',
                                'reference/reports/report.html', lambda p: p == 'assets/a.png')
        self.assertIn('figure unavailable', result)
        self.assertNotIn('src=', result)
    def test_external_and_allowed_links_unchanged(self):
        html = '<img src="https://example.org/assets/a.png"><img src="../assets/b.png">'
        self.assertEqual(redact_content(html, 'example/', lambda p: p == 'assets/a.png'), html)

    def test_unrelated_exclusions_are_not_masked(self):
        html = '<a href="../private/page.html">page</a>'
        self.assertEqual(redact_content(html, 'example/', lambda p: True), html)


if __name__ == '__main__':
    unittest.main()
