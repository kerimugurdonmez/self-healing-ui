"""Locator healing engines: deterministic semantic scorer + optional verified LLM backends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from difflib import SequenceMatcher
import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any

from .dom_parser import build_unique_selector, match_css_selector, parse_dom, simplify_dom_for_llm
from .models import DomElement, ElementSignature, HealingEvent, HealingStatus

_TOKEN_SPLIT_RE = re.compile(r"[^a-zA-Z0-9]+")
_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL | re.IGNORECASE)
_STOP_TOKENS = frozenset({"btn", "old", "new", "el", "id", "v1", "v2", "the", "a", "an", "ui"})


def _tokenize(text: str) -> set[str]:
    return {t for t in _TOKEN_SPLIT_RE.split(text.lower()) if t and len(t) > 1 and t not in _STOP_TOKENS}


def _sim(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    a_l, b_l = a.strip().lower(), b.strip().lower()
    if a_l == b_l:
        return 1.0
    if a_l in b_l or b_l in a_l:
        return 0.85
    return SequenceMatcher(None, a_l, b_l).ratio()


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def score_element(signature: ElementSignature, el: DomElement) -> tuple[float, list[str]]:
    """Score how closely a DOM element matches a broken element's signature."""
    # Never match structural wrapper containers that have no semantic markers.
    if el.tag in {"html", "head", "body", "meta", "link", "title", "main", "section", "header", "footer", "nav", "form", "ul", "li"}:
        return 0.0, []
    if el.tag in {"div", "span"} and not (el.el_id or el.role or el.data_testid or el.aria_label):
        return 0.0, []

    weighted_sum = 0.0
    total_weight = 0.0
    reasons: list[str] = []

    if signature.tag:
        total_weight += 0.22
        if el.tag == signature.tag.lower():
            weighted_sum += 0.22
            reasons.append(f"tag={el.tag}")
        elif signature.tag.lower() == "button" and el.role == "button":
            weighted_sum += 0.18
            reasons.append("role=button")
        elif signature.tag.lower() in {"input", "a"} and el.tag != signature.tag.lower():
            # Incompatible interactive element kind (e.g. input vs link/button).
            return 0.0, []

    if signature.text:
        total_weight += 0.30
        s = _sim(signature.text, el.text)
        if s >= 0.6:
            weighted_sum += 0.30 * s
            reasons.append(f"text~'{el.text[:25]}'")

    if signature.aria_label:
        total_weight += 0.24
        s = max(_sim(signature.aria_label, el.aria_label), _sim(signature.aria_label, el.text) * 0.75)
        if s >= 0.55:
            weighted_sum += 0.24 * s
            reasons.append(f"aria~'{el.aria_label}'")

    if signature.placeholder:
        total_weight += 0.20
        s = _sim(signature.placeholder, el.placeholder)
        if s >= 0.6:
            weighted_sum += 0.20 * s
            reasons.append("placeholder")

    if signature.name:
        total_weight += 0.18
        s = max(_sim(signature.name, el.name), _jaccard(_tokenize(signature.name), _tokenize(el.name)))
        if s >= 0.5:
            weighted_sum += 0.18 * s
            reasons.append(f"name={el.name}")

    if signature.data_testid:
        total_weight += 0.22
        s = max(
            _sim(signature.data_testid, el.data_testid),
            _jaccard(_tokenize(signature.data_testid), _tokenize(el.data_testid or el.el_id)),
        )
        if s >= 0.45:
            weighted_sum += 0.22 * s
            reasons.append("data-testid")

    if signature.role:
        total_weight += 0.10
        if el.role.lower() == signature.role.lower():
            weighted_sum += 0.10
            reasons.append(f"role={el.role}")

    if signature.classes:
        total_weight += 0.08
        ov = _jaccard({c.lower() for c in signature.classes}, {c.lower() for c in el.classes})
        if ov > 0:
            weighted_sum += 0.08 * ov
            reasons.append("class-overlap")

    if signature.parent_tag:
        total_weight += 0.05
        if el.parent_tag == signature.parent_tag.lower():
            weighted_sum += 0.05
            reasons.append(f"parent={el.parent_tag}")

    # Bonus for semantic token match against the broken selector itself (e.g. #login-btn -> #auth-signin-submit).
    old_tokens = _tokenize(signature.original_selector)
    el_tokens = _tokenize(f"{el.el_id} {el.data_testid} {el.name} {el.aria_label} {el.text}")
    tok_ov = _jaccard(old_tokens, el_tokens)
    if tok_ov > 0:
        weighted_sum += 0.10 * tok_ov
        total_weight += 0.10
        reasons.append("selector-token")

    if total_weight == 0:
        return 0.0, []
    return round(min(1.0, weighted_sum / total_weight), 3), reasons


class BaseLocatorHealer(ABC):
    name: str = "base"
    model: str = "unknown"

    def __init__(self, min_confidence: float = 0.55) -> None:
        self.min_confidence = min_confidence

    @abstractmethod
    def heal(self, html: str, signature: ElementSignature, scenario_name: str = "") -> HealingEvent:
        """Propose and deterministically verify a replacement CSS selector."""


class HeuristicLocatorHealer(BaseLocatorHealer):
    """Offline deterministic semantic scorer with uniqueness and confidence guardrails."""

    name = "heuristic"
    model = "semantic-scorer-v1"

    def heal(self, html: str, signature: ElementSignature, scenario_name: str = "") -> HealingEvent:
        started = time.perf_counter()
        elements = parse_dom(html)
        scored: list[tuple[float, DomElement, list[str]]] = []
        for el in elements:
            score, reasons = score_element(signature, el)
            if score > 0:
                scored.append((score, el, reasons))

        scored.sort(key=lambda item: (-item[0], item[1].index))
        elapsed_ms = round((time.perf_counter() - started) * 1000, 3)

        if not scored:
            return HealingEvent(
                scenario_name=scenario_name or signature.original_selector,
                status=HealingStatus.NOT_FOUND,
                original_selector=signature.original_selector,
                healed_selector=None,
                confidence=0.0,
                match_count=0,
                reason="No compatible DOM elements found.",
                provider=self.name,
                latency_ms=elapsed_ms,
                source_file=signature.source_file,
                source_line=signature.source_line,
            )

        best_score, best_el, best_reasons = scored[0]
        if best_score < self.min_confidence:
            return HealingEvent(
                scenario_name=scenario_name or signature.original_selector,
                status=HealingStatus.REJECTED_LOW_CONFIDENCE,
                original_selector=signature.original_selector,
                healed_selector=None,
                confidence=best_score,
                match_count=0,
                reason=f"Best match confidence {best_score:.2f} below threshold {self.min_confidence:.2f}.",
                provider=self.name,
                latency_ms=elapsed_ms,
                source_file=signature.source_file,
                source_line=signature.source_line,
            )

        # Reject genuinely ambiguous top ties (two identical-scoring elements).
        if len(scored) >= 2:
            runner_up_score, runner_up_el, _ = scored[1]
            if (best_score - runner_up_score) <= 0.03 and (
                best_el.tag == runner_up_el.tag
                and best_el.text.lower() == runner_up_el.text.lower()
                and best_el.role == runner_up_el.role
            ):
                return HealingEvent(
                    scenario_name=scenario_name or signature.original_selector,
                    status=HealingStatus.REJECTED_AMBIGUOUS,
                    original_selector=signature.original_selector,
                    healed_selector=None,
                    confidence=best_score,
                    match_count=2,
                    reason="Multiple DOM elements matched with indistinguishable score and text.",
                    provider=self.name,
                    latency_ms=elapsed_ms,
                    source_file=signature.source_file,
                    source_line=signature.source_line,
                )

        selector, match_count = build_unique_selector(best_el, elements)
        if match_count != 1:
            return HealingEvent(
                scenario_name=scenario_name or signature.original_selector,
                status=HealingStatus.REJECTED_AMBIGUOUS,
                original_selector=signature.original_selector,
                healed_selector=None,
                confidence=best_score,
                match_count=match_count,
                reason=f"Generated selector '{selector}' matched {match_count} elements (must equal 1).",
                provider=self.name,
                latency_ms=elapsed_ms,
                source_file=signature.source_file,
                source_line=signature.source_line,
            )

        return HealingEvent(
            scenario_name=scenario_name or signature.original_selector,
            status=HealingStatus.HEALED,
            original_selector=signature.original_selector,
            healed_selector=selector,
            confidence=best_score,
            match_count=1,
            reason=", ".join(best_reasons) or "semantic match",
            provider=self.name,
            latency_ms=elapsed_ms,
            source_file=signature.source_file,
            source_line=signature.source_line,
        )


def _strip_fences(raw_text: str) -> str:
    match = _FENCE_RE.match(raw_text)
    return match.group(1) if match else raw_text.strip()


def _post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout_sec: float = 45.0) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"LLM healer request failed: {exc}") from exc


class _BaseLLMLocatorHealer(BaseLocatorHealer):
    @abstractmethod
    def _ask_llm(self, system_prompt: str, user_prompt: str) -> str:
        """Send simplified DOM + broken selector signature to LLM and return JSON."""

    def heal(self, html: str, signature: ElementSignature, scenario_name: str = "") -> HealingEvent:
        started = time.perf_counter()
        elements = parse_dom(html)
        simplified = simplify_dom_for_llm(elements)
        system_prompt = (
            "You are a UI test automation engineer. Given a broken CSS selector, its semantic signature, "
            "and a simplified DOM list, return ONLY valid JSON: "
            '{"selector": "<CSS selector>", "confidence": 0.0-1.0, "reason": "<short reason>"}. '
            'Prefer [data-testid], #id, or aria-label. If the element was removed or ambiguous, set selector to "".'
        )
        user_prompt = json.dumps(
            {
                "broken_selector": signature.original_selector,
                "signature": {
                    "tag": signature.tag,
                    "text": signature.text,
                    "aria_label": signature.aria_label,
                    "role": signature.role,
                    "placeholder": signature.placeholder,
                    "name": signature.name,
                },
                "simplified_dom": simplified,
            },
            ensure_ascii=False,
        )
        raw = self._ask_llm(system_prompt, user_prompt)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 3)

        try:
            data = json.loads(_strip_fences(raw))
        except json.JSONDecodeError as exc:
            return HealingEvent(
                scenario_name=scenario_name or signature.original_selector,
                status=HealingStatus.REJECTED_LOW_CONFIDENCE,
                original_selector=signature.original_selector,
                healed_selector=None,
                confidence=0.0,
                match_count=0,
                reason=f"LLM returned invalid JSON: {exc.msg}",
                provider=self.name,
                latency_ms=elapsed_ms,
                source_file=signature.source_file,
                source_line=signature.source_line,
            )

        selector = str(data.get("selector", "")).strip()
        confidence = float(data.get("confidence", 0.0) or 0.0)
        reason = str(data.get("reason", "")).strip() or "LLM suggestion"

        if not selector or confidence < self.min_confidence:
            return HealingEvent(
                scenario_name=scenario_name or signature.original_selector,
                status=HealingStatus.REJECTED_LOW_CONFIDENCE,
                original_selector=signature.original_selector,
                healed_selector=None,
                confidence=confidence,
                match_count=0,
                reason=reason,
                provider=self.name,
                latency_ms=elapsed_ms,
                source_file=signature.source_file,
                source_line=signature.source_line,
            )

        # Deterministic safety gate: verify LLM selector matches EXACTLY 1 element in the live DOM.
        matches = match_css_selector(elements, selector)
        if len(matches) != 1:
            return HealingEvent(
                scenario_name=scenario_name or signature.original_selector,
                status=HealingStatus.REJECTED_AMBIGUOUS if len(matches) > 1 else HealingStatus.NOT_FOUND,
                original_selector=signature.original_selector,
                healed_selector=None,
                confidence=confidence,
                match_count=len(matches),
                reason=f"Deterministic check rejected '{selector}' (matched {len(matches)} elements).",
                provider=self.name,
                latency_ms=elapsed_ms,
                source_file=signature.source_file,
                source_line=signature.source_line,
            )

        return HealingEvent(
            scenario_name=scenario_name or signature.original_selector,
            status=HealingStatus.HEALED,
            original_selector=signature.original_selector,
            healed_selector=selector,
            confidence=round(min(1.0, max(0.0, confidence)), 3),
            match_count=1,
            reason=reason,
            provider=self.name,
            latency_ms=elapsed_ms,
            source_file=signature.source_file,
            source_line=signature.source_line,
        )


class OllamaLocatorHealer(_BaseLLMLocatorHealer):
    name = "ollama"

    def __init__(self, model: str = "qwen2.5-coder:7b", base_url: str = "http://localhost:11434", min_confidence: float = 0.55) -> None:
        super().__init__(min_confidence=min_confidence)
        self.model = model
        self.base_url = base_url.rstrip("/")

    def _ask_llm(self, system_prompt: str, user_prompt: str) -> str:
        data = _post_json(
            f"{self.base_url}/api/chat",
            {
                "model": self.model,
                "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
                "format": "json",
                "stream": False,
                "options": {"temperature": 0.1},
            },
            headers={},
        )
        return str(data.get("message", {}).get("content", "{}"))


class OpenAICompatibleLocatorHealer(_BaseLLMLocatorHealer):
    name = "openai"

    def __init__(self, model: str = "gpt-4o-mini", base_url: str = "https://api.openai.com/v1", api_key: str | None = None, min_confidence: float = 0.55) -> None:
        super().__init__(min_confidence=min_confidence)
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")

    def _ask_llm(self, system_prompt: str, user_prompt: str) -> str:
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        data = _post_json(
            f"{self.base_url}/chat/completions",
            {
                "model": self.model,
                "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
                "response_format": {"type": "json_object"},
                "temperature": 0.1,
            },
            headers=headers,
        )
        return str(data.get("choices", [{}])[0].get("message", {}).get("content", "{}"))


class GeminiLocatorHealer(_BaseLLMLocatorHealer):
    name = "gemini"

    def __init__(self, model: str = "gemini-2.5-flash", api_key: str | None = None, min_confidence: float = 0.55) -> None:
        super().__init__(min_confidence=min_confidence)
        self.model = model
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")

    def _ask_llm(self, system_prompt: str, user_prompt: str) -> str:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY environment variable is not set")
        data = _post_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}",
            {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
            },
            headers={},
        )
        return str(data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "{}"))


def create_healer(
    provider_name: str,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    min_confidence: float = 0.55,
) -> BaseLocatorHealer:
    key = provider_name.strip().lower()
    if key == "heuristic":
        return HeuristicLocatorHealer(min_confidence=min_confidence)
    if key == "ollama":
        return OllamaLocatorHealer(model=model or "qwen2.5-coder:7b", base_url=base_url or "http://localhost:11434", min_confidence=min_confidence)
    if key == "openai":
        return OpenAICompatibleLocatorHealer(model=model or "gpt-4o-mini", base_url=base_url or "https://api.openai.com/v1", api_key=api_key, min_confidence=min_confidence)
    if key == "gemini":
        return GeminiLocatorHealer(model=model or "gemini-2.5-flash", api_key=api_key, min_confidence=min_confidence)
    raise ValueError(f"Unsupported healer provider '{provider_name}'. Choose: heuristic, ollama, openai, gemini.")
