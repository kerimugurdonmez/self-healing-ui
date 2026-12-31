"""Tests for heuristic and LLM-verified locator healers."""

from __future__ import annotations

import json
import unittest

from self_healing_ui.healer import HeuristicLocatorHealer, _BaseLLMLocatorHealer
from self_healing_ui.models import ElementSignature, HealingStatus


class _MockLLMHealer(_BaseLLMLocatorHealer):
    name = "mock-llm"
    model = "mock-v1"

    def __init__(self, reply: str) -> None:
        super().__init__(min_confidence=0.55)
        self._reply = reply

    def _ask_llm(self, system_prompt: str, user_prompt: str) -> str:
        return self._reply


class TestHealer(unittest.TestCase):
    def test_heals_renamed_button_and_rejects_ambiguous_or_missing(self) -> None:
        html = """
        <form>
          <button id="auth-signin-v2" type="submit">Sign In</button>
          <button class="dup">Apply</button>
          <button class="dup">Apply</button>
        </form>
        """
        healer = HeuristicLocatorHealer()

        ok = healer.heal(html, ElementSignature("#login-btn", tag="button", text="Sign In", parent_tag="form"))
        self.assertEqual(ok.status, HealingStatus.HEALED)
        self.assertEqual(ok.healed_selector, "#auth-signin-v2")
        self.assertEqual(ok.match_count, 1)

        ambig = healer.heal(html, ElementSignature("#old-apply", tag="button", text="Apply", classes=["dup"]))
        self.assertEqual(ambig.status, HealingStatus.REJECTED_AMBIGUOUS)
        self.assertIsNone(ambig.healed_selector)

        missing = healer.heal(html, ElementSignature("#fax-btn", tag="button", text="Send Fax Order"))
        self.assertEqual(missing.status, HealingStatus.REJECTED_LOW_CONFIDENCE)
        self.assertIsNone(missing.healed_selector)

    def test_llm_healer_rejects_hallucinated_or_non_unique_selector(self) -> None:
        html = '<button class="x">One</button><button class="x">Two</button>'
        bad_non_unique = _MockLLMHealer(json.dumps({"selector": "button.x", "confidence": 0.95, "reason": "guess"}))
        res1 = bad_non_unique.heal(html, ElementSignature("#old", tag="button", text="One"))
        self.assertEqual(res1.status, HealingStatus.REJECTED_AMBIGUOUS)
        self.assertEqual(res1.match_count, 2)

        bad_missing = _MockLLMHealer(json.dumps({"selector": "#hallucinated", "confidence": 0.99, "reason": "guess"}))
        res2 = bad_missing.heal(html, ElementSignature("#old", tag="button", text="One"))
        self.assertEqual(res2.status, HealingStatus.NOT_FOUND)
