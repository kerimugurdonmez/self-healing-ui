"""Tests for HTML parsing, DOM simplification, CSS selector matching, and unique builder."""

from __future__ import annotations

import unittest

from self_healing_ui.dom_parser import (
    build_unique_selector,
    match_css_selector,
    parse_dom,
    simplify_dom_for_llm,
)


class TestDomParser(unittest.TestCase):
    def setUp(self) -> None:
        self.html = """
        <html>
          <head><style>.btn { color: red; }</style><script>const x = 1;</script></head>
          <body>
            <div class="wrapper"><div class="inner">
              <form class="checkout">
                <input type="email" name="email" placeholder="Email" aria-label="Email">
                <button type="submit" data-testid="submit-order" class="btn primary">Pay Now</button>
                <button type="button" class="btn secondary">Cancel</button>
              </form>
            </div></div>
          </body>
        </html>
        """
        self.elements = parse_dom(self.html)

    def test_void_input_does_not_swallow_following_siblings(self) -> None:
        buttons = match_css_selector(self.elements, "form button")
        self.assertEqual(len(buttons), 2)
        self.assertEqual(buttons[0].parent_tag, "form")

    def test_css_selector_variants(self) -> None:
        self.assertEqual(len(match_css_selector(self.elements, '[data-testid="submit-order"]')), 1)
        self.assertEqual(len(match_css_selector(self.elements, "button.btn.secondary")), 1)
        self.assertEqual(len(match_css_selector(self.elements, 'input[name="email"]')), 1)
        self.assertEqual(len(match_css_selector(self.elements, ".missing")), 0)

    def test_build_unique_selector_prefers_testid(self) -> None:
        target = match_css_selector(self.elements, '[data-testid="submit-order"]')[0]
        sel, count = build_unique_selector(target, self.elements)
        self.assertEqual(sel, '[data-testid="submit-order"]')
        self.assertEqual(count, 1)

    def test_simplify_dom_drops_scripts_styles_and_plain_wrappers(self) -> None:
        simplified = simplify_dom_for_llm(self.elements)
        tags = {node["tag"] for node in simplified}
        self.assertNotIn("script", tags)
        self.assertNotIn("style", tags)
        self.assertNotIn("div", tags)
        self.assertIn("button", tags)
        self.assertIn("input", tags)
