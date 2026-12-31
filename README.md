# self-healing-ui

**Self-healing UI locator wrapper for Playwright and Selenium** — featuring DOM noise simplification, deterministic semantic scoring, strict uniqueness/confidence safety guardrails, optional verified LLM healing (local Ollama / OpenAI / Gemini), and `git apply`-ready unified-diff auto-patching.

> Zero external dependencies for the core engine, 15-mutation benchmark suite, patch generator, and tests.

## Why This Exists

Minor frontend refactors (renamed IDs, changed CSS classes, wrapper changes) break dozens of UI automation tests and turn maintenance into a full-time chore. Blindly trusting an LLM to guess a replacement locator risks clicking the wrong button (a **false heal**).

`self-healing-ui` prevents false heals with a deterministic verification pipeline:

1. **DOM simplification (`dom_parser.py`)**: strips scripts, styles, and layout noise (**42.1% payload reduction** on the checkout v2 demo page).
2. **Weighted semantic matching & optional LLM backends (`healer.py`)**: matches tag, text, `aria-label`, `placeholder`, `name`, `data-testid`, role, classes, parent tag, and selector tokens.
3. **Hard deterministic guardrails**:
   - Rejects matches below `min_confidence` (`0.55`) as `REJECTED_LOW_CONFIDENCE`.
   - Verifies the replacement CSS selector matches **exactly 1** element in the live DOM — otherwise rejects as `REJECTED_AMBIGUOUS` / `NOT_FOUND`.
4. **Unified-diff auto-patcher (`patcher.py`)**: emits a standard unified diff (`.patch`) + PR summary snippet so healed locators get permanently fixed in git instead of healing forever at runtime.
5. **Production adapters (`wrapper.py`)**: ships with `PlaywrightAdapter`, `SeleniumAdapter`, and stdlib `SimulatedDomDriver`.

## Architecture

```mermaid
flowchart LR
    A["UI Action Fails (NoSuchElement / Timeout)"] --> B["dom_parser.py (Parse & Simplify DOM)"]
    B --> C{"Locator Healer"}
    C -->|"Offline Default"| D["Heuristic Semantic Scorer"]
    C -->|"Optional Local / Cloud"| E["Ollama / OpenAI / Gemini"]
    D & E --> F["Deterministic Gate (conf >= 0.55 & match_count == 1)"]
    F -->|"Verified"| G["Retry Action + Unified Diff (.patch) + PR Draft"]
    F -->|"Unsafe / Ambiguous"| H["Reject & Emit JUnit XML -> qa-triage-cli"]
```

## Verified Benchmark Results (`demo_ui/run_benchmark.py`)

Evaluated across **15 intentional DOM mutations** on a multi-section e-commerce checkout page:

| Metric | Verified Result |
| --- | ---: |
| Total Scenarios | 15 |
| Healable Mutations Correctly Healed | **13 / 13 (100%)** |
| Unsafe / Unhealable Cases Safely Rejected | **2 / 2 (100%)** |
| **False Heals** | **0** |
| Average Healing Latency | **0.55 ms** |
| DOM Payload Reduction for LLM | **42.1%** |
| Unit & CLI Tests | **9 / 9 passed** |

The 2 safety guardrails verified automatically:
- `deleted_fax_feature_rejected` (`#legacy-fax-order-btn`): feature removed from v2 DOM → `REJECTED_LOW_CONFIDENCE`.
- `ambiguous_duplicate_promo_rejected` (`#promo-apply-legacy`): two identical `<button class="promo-action">Apply</button>` elements → `REJECTED_AMBIGUOUS`.

## Quickstart

```bash
# Install editable (optional)
pip install -e .

# Run the 15-mutation benchmark and export reports, unified diff, and JUnit XML
PYTHONPATH=src python3 -m self_healing_ui benchmark \
  --report-out examples/healing_report_tr.md \
  --patch-out examples/locators_autofix.patch \
  --junit-out examples/ui_healing_junit.xml \
  --lang tr

# Feed unhealable locator failures directly into qa-triage-cli
PYTHONPATH=../qa-triage-cli/src python3 -m qa_triage analyze examples/ui_healing_junit.xml --lang tr
```

### Drop-In Playwright Usage

```python
from self_healing_ui import ElementSignature, PlaywrightAdapter, SelfHealingPage

healed_page = SelfHealingPage(PlaywrightAdapter(page))
healed_page.click(
    "#checkout-submit-old",
    signature=ElementSignature(
        original_selector="#checkout-submit-old",
        tag="button",
        text="Complete Order",
        aria_label="Complete Order",
        source_file="pages/checkout_locators.py",
    ),
)
```

### Checked-In Examples

- English report: [`examples/healing_report.md`](examples/healing_report.md)
- Turkish report: [`examples/healing_report_tr.md`](examples/healing_report_tr.md)
- Auto-generated unified diff: [`examples/locators_autofix.patch`](examples/locators_autofix.patch)
- JUnit XML output: [`examples/ui_healing_junit.xml`](examples/ui_healing_junit.xml)

## Running Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Related AI + QA Portfolio Projects

- [`qa-triage-cli`](https://github.com/kerimugurdonmez/qa-triage-cli) — JUnit XML failure triage, deterministic deduplication, and Jira drafts.
- [`openapi-testgen-cli`](https://github.com/kerimugurdonmez/openapi-testgen-cli) — Privacy-first local OpenAPI 3.0 → executable API test generator with pre-LLM PII redaction.
- [`llm-eval-gate`](https://github.com/kerimugurdonmez/llm-eval-gate) — Automated CI/CD quality gate for LLM & RAG systems (faithfulness, injection, latency).
