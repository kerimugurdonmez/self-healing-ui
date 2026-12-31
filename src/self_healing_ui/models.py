"""Data models for DOM elements, element signatures, healing events, and benchmarks."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class HealingStatus(str, Enum):
    HEALED = "HEALED"
    REJECTED_LOW_CONFIDENCE = "REJECTED_LOW_CONFIDENCE"
    REJECTED_AMBIGUOUS = "REJECTED_AMBIGUOUS"
    NOT_FOUND = "NOT_FOUND"


@dataclass
class DomElement:
    index: int
    tag: str
    el_id: str = ""
    classes: list[str] = field(default_factory=list)
    name: str = ""
    role: str = ""
    aria_label: str = ""
    data_testid: str = ""
    text: str = ""
    placeholder: str = ""
    input_type: str = ""
    href: str = ""
    parent_tag: str = ""
    ancestor_tags: tuple[str, ...] = ()
    attrs: dict[str, str] = field(default_factory=dict)

    def summary(self) -> str:
        parts = [f"<{self.tag}"]
        if self.el_id:
            parts.append(f'id="{self.el_id}"')
        if self.data_testid:
            parts.append(f'data-testid="{self.data_testid}"')
        if self.name:
            parts.append(f'name="{self.name}"')
        if self.classes:
            parts.append(f'class="{" ".join(self.classes)}"')
        label = " ".join(parts) + ">"
        if self.text:
            label += f" {self.text[:40]}"
        return label


@dataclass(frozen=True)
class ElementSignature:
    original_selector: str
    tag: str = ""
    text: str = ""
    aria_label: str = ""
    role: str = ""
    data_testid: str = ""
    placeholder: str = ""
    name: str = ""
    classes: list[str] = field(default_factory=list)
    parent_tag: str = ""
    source_file: str = ""
    source_line: int = 0


@dataclass(frozen=True)
class HealingCandidate:
    selector: str
    confidence: float
    reason: str
    match_count: int
    element_summary: str


@dataclass(frozen=True)
class HealingEvent:
    scenario_name: str
    status: HealingStatus
    original_selector: str
    healed_selector: str | None
    confidence: float
    match_count: int
    reason: str
    provider: str
    latency_ms: float
    source_file: str = ""
    source_line: int = 0


@dataclass
class BenchmarkReport:
    generated_at: str
    provider: str
    model: str
    language: str
    total_scenarios: int
    healed_count: int
    rejected_count: int
    expected_healable: int
    expected_unhealable: int
    false_heals: int
    avg_latency_ms: float
    html_reduction_pct: float
    events: list[HealingEvent]

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        for ev in raw["events"]:
            if isinstance(ev["status"], Enum):
                ev["status"] = ev["status"].value
        return raw
