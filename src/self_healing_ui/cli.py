"""Command-line interface for self-healing-ui."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

from . import __version__
from .healer import create_healer
from .models import ElementSignature
from .reporter import render_healing_json, render_healing_markdown, write_healing_junit_xml


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="self-healing-ui", description="Self-healing UI locator engine & benchmark CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

    heal = sub.add_parser("heal", help="Heal a broken CSS selector against an HTML snapshot.")
    heal.add_argument("--html", required=True, help="Path to HTML snapshot file.")
    heal.add_argument("--selector", required=True, help="Broken CSS selector.")
    heal.add_argument("--tag", default="")
    heal.add_argument("--text", default="")
    heal.add_argument("--aria-label", default="")
    heal.add_argument("--name", default="")
    heal.add_argument("--placeholder", default="")
    heal.add_argument("--testid", default="")
    heal.add_argument("--provider", choices=["heuristic", "ollama", "openai", "gemini"], default="heuristic")
    heal.add_argument("--model", default=None)
    heal.add_argument("--base-url", default=None)

    bench = sub.add_parser("benchmark", help="Run the embedded 15-mutation DOM healing benchmark.")
    bench.add_argument("--provider", choices=["heuristic", "ollama", "openai", "gemini"], default="heuristic")
    bench.add_argument("--model", default=None)
    bench.add_argument("--base-url", default=None)
    bench.add_argument("--report-out", default=None)
    bench.add_argument("--json-out", default=None)
    bench.add_argument("--patch-out", default=None)
    bench.add_argument("--junit-out", default=None)
    bench.add_argument("--github-summary", action="store_true")
    bench.add_argument("--lang", choices=["en", "tr"], default="en")

    sub.add_parser("version", help="Show version and exit.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "version":
        print(f"self-healing-ui {__version__}")
        return 0

    if args.command == "heal":
        html_path = Path(args.html)
        if not html_path.is_file():
            print(f"Error: HTML file not found: {html_path}", file=sys.stderr)
            return 1
        healer = create_healer(args.provider, model=args.model, base_url=args.base_url)
        sig = ElementSignature(
            original_selector=args.selector,
            tag=args.tag,
            text=args.text,
            aria_label=args.aria_label,
            name=args.name,
            placeholder=args.placeholder,
            data_testid=args.testid,
        )
        event = healer.heal(html_path.read_text(encoding="utf-8"), sig)
        print(f"Status: {event.status.value} | Old: {event.original_selector} -> New: {event.healed_selector} | Conf: {event.confidence:.2f} | Matches: {event.match_count}")
        print(f"Reason: {event.reason}")
        return 0 if event.healed_selector else 2

    if args.command == "benchmark":
        repo_root = Path(__file__).resolve().parent.parent.parent
        if str(repo_root) not in sys.path:
            sys.path.insert(0, str(repo_root))
        from demo_ui.run_benchmark import run_benchmark_suite  # type: ignore[import-not-found]

        healer = create_healer(args.provider, model=args.model, base_url=args.base_url)
        report, patch_text = run_benchmark_suite(healer=healer, language=args.lang)
        markdown = render_healing_markdown(report)

        if args.report_out:
            p = Path(args.report_out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(markdown, encoding="utf-8")
        if args.json_out:
            p = Path(args.json_out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(render_healing_json(report), encoding="utf-8")
        if args.patch_out:
            p = Path(args.patch_out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(patch_text, encoding="utf-8")
        if args.junit_out:
            write_healing_junit_xml(report, Path(args.junit_out))
        if args.github_summary and os.environ.get("GITHUB_STEP_SUMMARY"):
            with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as handle:
                handle.write(markdown + "\n")

        print(
            f"Benchmark complete: {report.healed_count}/{report.expected_healable} healed, "
            f"{report.rejected_count}/{report.expected_unhealable} safely rejected, "
            f"{report.false_heals} false heals, avg={report.avg_latency_ms:.2f}ms, "
            f"DOM reduction={report.html_reduction_pct:.1f}%"
        )
        return 0 if report.false_heals == 0 else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
