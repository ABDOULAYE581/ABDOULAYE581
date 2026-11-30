"""Public presentation invariants: real navigation, stable identity and no hero photo."""
from html.parser import HTMLParser
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.ids = []
        self.anchors = []
        self.feed(source)

    def handle_starttag(self, tag, attributes):
        attributes = dict(attributes)
        if 'id' in attributes:
            self.ids.append(attributes['id'])
        if tag == 'a':
            self.anchors.append(attributes.get('href', ''))

class PresentationTests(unittest.TestCase):
    def setUp(self):
        self.html = (ROOT / 'index.html').read_text()
        self.page = Page(self.html)

    def test_identity_and_image_free_opening(self):
        self.assertIn('<title>CALY IT MALI', self.html)
        self.assertNotIn('Caly Bamba IT', self.html)
        self.assertNotIn('assistance-hero.webp', self.html)
        self.assertNotIn('id="menu-toggle"', self.html)

    def test_local_navigation_has_real_destinations(self):
        self.assertEqual(len(self.page.ids), len(set(self.page.ids)))
        for href in self.page.anchors:
            if href.startswith('#') and href != '#':
                self.assertIn(href[1:], self.page.ids, href)

    def test_core_features_are_retained(self):
        for identifier in ['form', 'services', 'diagnostic', 'aide', 'questions', 'method-title']:
            self.assertIn(identifier, self.page.ids)
        self.assertEqual(sum(identifier.startswith('svc-') for identifier in self.page.ids), 18)
        self.assertIn('/espace', self.page.anchors)
        self.assertIn('/confidentialite', self.page.anchors)
