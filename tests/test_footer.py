"""Footer contract: real local routes, target IDs and a single footer."""

import re
import unittest
from pathlib import Path
from html.parser import HTMLParser
from app import app


class FooterParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
        self.tabs = []
        self.footer_count = 0
        self.in_footer = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "footer":
            self.footer_count += 1
            self.in_footer = True
        if self.in_footer and tag == "a":
            self.links.append(attrs.get("href", ""))
        if self.in_footer and "data-footer-tab" in attrs:
            self.tabs.append(attrs["data-footer-tab"])

    def handle_endtag(self, tag):
        if tag == "footer":
            self.in_footer = False


class FooterTests(unittest.TestCase):
    def test_footer_links_and_structure(self):
        parser = FooterParser()
        parser.feed((Path(__file__).parents[1] / "index.html").read_text())
        self.assertEqual(parser.footer_count, 1)
        routes = {rule.rule for rule in app.url_map.iter_rules()}
        for link in parser.links:
            if link.startswith("#"):
                self.assertIn(link[1:], parser.ids)
            elif link.startswith("/"):
                self.assertIn(link, routes)
        self.assertEqual(set(parser.tabs), {"t-assist", "t-web", "t-maint", "t-social"})
        self.assertTrue(set(parser.tabs) <= parser.ids)
        self.assertIn("tel:+22377617957", parser.links)
        self.assertIn("https://wa.me/22377617957", parser.links)
