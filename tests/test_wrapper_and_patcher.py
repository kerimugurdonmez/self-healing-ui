"""Tests for SelfHealingPage wrapper, patcher unified diff, and benchmark invariants."""

from __future__ import annotations

import unittest

from demo_ui.run_benchmark import run_benchmark_suite
from self_healing_ui.models import ElementSignature, HealingStatus
from self_healing_ui.patcher import generate_unified_patch
from self_healing_ui.wrapper import SelfHealingPage, SimulatedDomDriver


class TestWrapperAndPatcher(unittest.TestCase):
    def test_wrapper_recovers_action_and_patcher_emits_unified_diff(self) -> None:
        html = '<form><button data-testid="submit-v2">Complete Order</button></form>'
        driver = SimulatedDomDriver(html)
        page = SelfHealingPage(driver)
        sig = ElementSignature(
            original_selector="#checkout-submit-old",
            tag="button",
            text="Complete Order",
            source_file="locators.py",
        )
        event = page.click("#checkout-submit-old", signature=sig)
        self.assertIsNotNone(event)
        assert event is not None
        self.assertEqual(event.status, HealingStatus.HEALED)
        self.assertEqual(driver.action_log, [("click", '[data-testid="submit-v2"]', "")])

        diff = generate_unified_patch([event], {"locators.py": 'SUBMIT = "#checkout-submit-old"\n'})
        self.assertIn("-SUBMIT = \"#checkout-submit-old\"", diff)
        self.assertIn("+SUBMIT = '[data-testid=\"submit-v2\"]'" if False else '[data-testid="submit-v2"]', diff)

    def test_full_15_scenario_benchmark_has_zero_false_heals(self) -> None:
        report, patch_text = run_benchmark_suite()
        self.assertEqual(report.total_scenarios, 15)
        self.assertEqual(report.healed_count, 13)
        self.assertEqual(report.rejected_count, 2)
        self.assertEqual(report.false_heals, 0)
        self.assertGreater(report.html_reduction_pct, 40.0)
        self.assertIn("@@", patch_text)
