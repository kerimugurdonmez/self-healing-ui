"""Self-healing page wrapper with stdlib simulated driver plus Playwright and Selenium adapters."""

from __future__ import annotations

from typing import Any, Protocol

from .dom_parser import match_css_selector, parse_dom
from .healer import BaseLocatorHealer, HeuristicLocatorHealer
from .models import ElementSignature, HealingEvent, HealingStatus


class PageDriver(Protocol):
    def find_elements_count(self, selector: str) -> int: ...
    def get_html(self) -> str: ...
    def click(self, selector: str) -> None: ...
    def fill(self, selector: str, value: str) -> None: ...


class SimulatedDomDriver:
    """In-memory DOM driver for fast, deterministic CI testing without browser binaries."""

    def __init__(self, html: str) -> None:
        self.html = html
        self.elements = parse_dom(html)
        self.action_log: list[tuple[str, str, str]] = []

    def find_elements_count(self, selector: str) -> int:
        return len(match_css_selector(self.elements, selector))

    def get_html(self) -> str:
        return self.html

    def click(self, selector: str) -> None:
        count = self.find_elements_count(selector)
        if count != 1:
            raise LookupError(f"Expected 1 element for '{selector}', found {count}")
        self.action_log.append(("click", selector, ""))

    def fill(self, selector: str, value: str) -> None:
        count = self.find_elements_count(selector)
        if count != 1:
            raise LookupError(f"Expected 1 element for '{selector}', found {count}")
        self.action_log.append(("fill", selector, value))


class PlaywrightAdapter:
    """Drop-in adapter wrapping a live `playwright.sync_api.Page` instance."""

    def __init__(self, page: Any) -> None:
        self._page = page

    def find_elements_count(self, selector: str) -> int:
        return int(self._page.locator(selector).count())

    def get_html(self) -> str:
        return str(self._page.content())

    def click(self, selector: str) -> None:
        self._page.locator(selector).click()

    def fill(self, selector: str, value: str) -> None:
        self._page.locator(selector).fill(value)


class SeleniumAdapter:
    """Drop-in adapter wrapping a live Selenium WebDriver instance."""

    def __init__(self, driver: Any) -> None:
        self._driver = driver

    def find_elements_count(self, selector: str) -> int:
        return len(self._driver.find_elements("css selector", selector))

    def get_html(self) -> str:
        return str(self._driver.page_source)

    def click(self, selector: str) -> None:
        elements = self._driver.find_elements("css selector", selector)
        if len(elements) != 1:
            raise LookupError(f"Expected 1 element for '{selector}', found {len(elements)}")
        elements[0].click()

    def fill(self, selector: str, value: str) -> None:
        elements = self._driver.find_elements("css selector", selector)
        if len(elements) != 1:
            raise LookupError(f"Expected 1 element for '{selector}', found {len(elements)}")
        elements[0].clear()
        elements[0].send_keys(value)


class SelfHealingPage:
    """Wraps UI actions and heals broken locators only after deterministic verification."""

    def __init__(
        self,
        driver: PageDriver,
        healer: BaseLocatorHealer | None = None,
        fallback_to_heuristic: bool = True,
    ) -> None:
        self.driver = driver
        self.healer = healer or HeuristicLocatorHealer()
        self.fallback_to_heuristic = fallback_to_heuristic
        self.events: list[HealingEvent] = []

    def _run_action(
        self,
        action: str,
        selector: str,
        value: str = "",
        signature: ElementSignature | None = None,
        scenario_name: str = "",
    ) -> HealingEvent | None:
        try:
            if action == "click":
                self.driver.click(selector)
            else:
                self.driver.fill(selector, value)
            return None
        except Exception as orig_exc:
            sig = signature or ElementSignature(original_selector=selector)
            html = self.driver.get_html()
            try:
                event = self.healer.heal(html, sig, scenario_name=scenario_name)
            except Exception:
                if not self.fallback_to_heuristic or isinstance(self.healer, HeuristicLocatorHealer):
                    raise orig_exc
                event = HeuristicLocatorHealer(self.healer.min_confidence).heal(html, sig, scenario_name=scenario_name)

            self.events.append(event)
            if event.status != HealingStatus.HEALED or not event.healed_selector:
                raise LookupError(f"Self-healing rejected for '{selector}' ({event.status.value}): {event.reason}") from orig_exc

            if action == "click":
                self.driver.click(event.healed_selector)
            else:
                self.driver.fill(event.healed_selector, value)
            return event

    def click(
        self,
        selector: str,
        signature: ElementSignature | None = None,
        scenario_name: str = "",
    ) -> HealingEvent | None:
        return self._run_action("click", selector, signature=signature, scenario_name=scenario_name)

    def fill(
        self,
        selector: str,
        value: str,
        signature: ElementSignature | None = None,
        scenario_name: str = "",
    ) -> HealingEvent | None:
        return self._run_action("fill", selector, value=value, signature=signature, scenario_name=scenario_name)
