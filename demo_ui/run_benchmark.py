"""Executes the 15-mutation DOM healing benchmark and exports reports + unified patch + JUnit XML."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sys

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_ROOT / "src"))
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from demo_ui.scenarios import MUTATED_HTML_V2, SCENARIOS  # noqa: E402
from self_healing_ui.dom_parser import parse_dom, simplify_dom_for_llm  # noqa: E402
from self_healing_ui.healer import BaseLocatorHealer, HeuristicLocatorHealer  # noqa: E402
from self_healing_ui.models import BenchmarkReport, HealingEvent, HealingStatus  # noqa: E402
from self_healing_ui.patcher import generate_unified_patch  # noqa: E402
from self_healing_ui.reporter import (  # noqa: E402
    render_healing_markdown,
    write_healing_junit_xml,
)
from self_healing_ui.wrapper import SelfHealingPage, SimulatedDomDriver  # noqa: E402


def run_benchmark_suite(
    healer: BaseLocatorHealer | None = None,
    language: str = "en",
) -> tuple[BenchmarkReport, str]:
    active_healer = healer or HeuristicLocatorHealer()
    raw_size = len(MUTATED_HTML_V2.encode("utf-8"))
    simplified_size = len(
        json.dumps(simplify_dom_for_llm(parse_dom(MUTATED_HTML_V2)), separators=(",", ":")).encode("utf-8")
    )
    reduction_pct = round(max(0.0, (1.0 - simplified_size / raw_size) * 100.0), 1)

    events: list[HealingEvent] = []
    healed_count = 0
    rejected_count = 0
    false_heals = 0
    expected_healable = 0
    expected_unhealable = 0

    for scenario in SCENARIOS:
        driver = SimulatedDomDriver(MUTATED_HTML_V2)
        page = SelfHealingPage(driver, healer=active_healer)
        if scenario.expected_status == HealingStatus.HEALED:
            expected_healable += 1
        else:
            expected_unhealable += 1

        try:
            if scenario.action == "click":
                ev = page.click(scenario.signature.original_selector, signature=scenario.signature, scenario_name=scenario.name)
            else:
                ev = page.fill(scenario.signature.original_selector, scenario.fill_value, signature=scenario.signature, scenario_name=scenario.name)
        except LookupError:
            ev = page.events[-1]

        assert ev is not None
        events.append(ev)

        if scenario.expected_status == HealingStatus.HEALED:
            if ev.status == HealingStatus.HEALED and ev.healed_selector == scenario.expected_selector:
                healed_count += 1
            elif ev.status == HealingStatus.HEALED:
                false_heals += 1
        else:
            if ev.status == HealingStatus.HEALED:
                false_heals += 1
            else:
                rejected_count += 1

    avg_latency = round(sum(e.latency_ms for e in events) / len(events), 2) if events else 0.0
    locators_path = _ROOT / "demo_ui" / "sample_locators.py"
    patch_text = generate_unified_patch(
        events,
        {"demo_ui/sample_locators.py": locators_path.read_text(encoding="utf-8")},
    )

    report = BenchmarkReport(
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        provider=active_healer.name,
        model=active_healer.model,
        language=language,
        total_scenarios=len(SCENARIOS),
        healed_count=healed_count,
        rejected_count=rejected_count,
        expected_healable=expected_healable,
        expected_unhealable=expected_unhealable,
        false_heals=false_heals,
        avg_latency_ms=avg_latency,
        html_reduction_pct=reduction_pct,
        events=events,
    )
    return report, patch_text


def main() -> int:
    examples = _ROOT / "examples"
    examples.mkdir(parents=True, exist_ok=True)

    report_en, patch_text = run_benchmark_suite(language="en")
    report_tr, _ = run_benchmark_suite(language="tr")

    (examples / "healing_report.md").write_text(render_healing_markdown(report_en), encoding="utf-8")
    (examples / "healing_report_tr.md").write_text(render_healing_markdown(report_tr), encoding="utf-8")
    (examples / "locators_autofix.patch").write_text(patch_text, encoding="utf-8")
    write_healing_junit_xml(report_en, examples / "ui_healing_junit.xml")

    print(
        f"Benchmark finished: {report_en.healed_count}/{report_en.expected_healable} healed, "
        f"{report_en.rejected_count}/{report_en.expected_unhealable} safely rejected, "
        f"{report_en.false_heals} false heals, avg={report_en.avg_latency_ms:.2f}ms, "
        f"DOM reduction={report_en.html_reduction_pct:.1f}%"
    )
    return 0 if report_en.false_heals == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
