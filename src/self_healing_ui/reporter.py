"""Markdown, JSON, and JUnit XML reporting for self-healing UI runs."""

from __future__ import annotations

import json
from pathlib import Path
import xml.etree.ElementTree as ET

from .models import BenchmarkReport, HealingStatus


def render_healing_markdown(report: BenchmarkReport) -> str:
    is_tr = report.language == "tr"
    title = "Self-Healing UI Locator Raporu" if is_tr else "Self-Healing UI Locator Report"
    lines = [
        f"## {title}",
        "",
        f"_{'Oluşturulma' if is_tr else 'Generated at'}: `{report.generated_at}`_",
        "",
        f"### {'Özet Metrikler' if is_tr else 'Executive Summary'}",
        "",
        f"| {'Metrik' if is_tr else 'Metric'} | {'Değer' if is_tr else 'Value'} |",
        "| --- | ---: |",
        f"| {'Toplam Senaryo' if is_tr else 'Total Scenarios'} | {report.total_scenarios} |",
        f"| {'Başarıyla İyileştirilen' if is_tr else 'Healed Safely'} | {report.healed_count} / {report.expected_healable} |",
        f"| {'Güvenle Reddedilen' if is_tr else 'Safely Rejected'} | {report.rejected_count} / {report.expected_unhealable} |",
        f"| {'Yanlış İyileştirme (False Heal)' if is_tr else 'False Heals'} | **{report.false_heals}** |",
        f"| {'Ort. İyileştirme Süresi' if is_tr else 'Avg Healing Latency'} | {report.avg_latency_ms:.2f} ms |",
        f"| {'DOM Payload Küçültme' if is_tr else 'DOM Payload Reduction'} | {report.html_reduction_pct:.1f}% |",
        f"| {'Sağlayıcı / Model' if is_tr else 'Provider / Model'} | `{report.provider} / {report.model}` |",
        "",
        f"### {'Senaryo Detayları' if is_tr else 'Scenario Details'}",
        "",
        f"| {'Senaryo' if is_tr else 'Scenario'} | {'Durum' if is_tr else 'Status'} | {'Eski Locator' if is_tr else 'Old Selector'} | {'Yeni Locator' if is_tr else 'Healed Selector'} | {'Güven' if is_tr else 'Conf.'} | {'Eşleşme' if is_tr else 'Matches'} |",
        "| --- | --- | --- | --- | ---: | ---: |",
    ]

    for ev in report.events:
        healed = f"`{ev.healed_selector}`" if ev.healed_selector else "-"
        lines.append(
            f"| {ev.scenario_name} | `{ev.status.value}` | `{ev.original_selector}` | {healed} | {int(round(ev.confidence * 100))}% | {ev.match_count} |"
        )

    healed_events = [e for e in report.events if e.status == HealingStatus.HEALED and e.healed_selector]
    if healed_events:
        lines.extend(
            [
                "",
                f"<details><summary>{'Kopyalamaya Hazır PR Özet Taslağı' if is_tr else 'Ready-to-copy PR Summary'}</summary>",
                "",
                "```markdown",
                f"### Auto-healed {len(healed_events)} broken UI locators",
            ]
        )
        for ev in healed_events:
            lines.append(f"- `{ev.original_selector}` -> `{ev.healed_selector}` ({ev.reason}, conf={ev.confidence:.2f})")
        lines.extend(["```", "</details>"])

    return "\n".join(lines) + "\n"


def render_healing_json(report: BenchmarkReport) -> str:
    return json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n"


def write_healing_junit_xml(report: BenchmarkReport, output_path: Path) -> None:
    """Export healing benchmark outcomes as JUnit XML (compatible with qa-triage-cli)."""
    failures = sum(1 for e in report.events if e.status != HealingStatus.HEALED)
    total_sec = round(sum(e.latency_ms for e in report.events) / 1000.0, 4)

    testsuites = ET.Element("testsuites", name="self-healing-ui-benchmark")
    suite = ET.SubElement(
        testsuites,
        "testsuite",
        name="SelfHealingBenchmark",
        tests=str(len(report.events)),
        failures=str(failures),
        errors="0",
        skipped="0",
        time=str(total_sec),
    )

    for ev in report.events:
        case_el = ET.SubElement(
            suite,
            "testcase",
            classname="self_healing_ui.benchmark",
            name=f"test_{ev.scenario_name}",
            time=str(round(ev.latency_ms / 1000.0, 4)),
        )
        if ev.status != HealingStatus.HEALED:
            fail_el = ET.SubElement(
                case_el,
                "failure",
                type="LocatorNotFoundError",
                message=f"NoSuchElementException: waiting for locator('{ev.original_selector}') failed ({ev.status.value})",
            )
            fail_el.text = f"Locator healing rejected: {ev.reason}\nStatus: {ev.status.value}\nMatches: {ev.match_count}"

    ET.indent(testsuites, space="  ")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(testsuites).write(output_path, encoding="utf-8", xml_declaration=True)
