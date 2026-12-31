"""Unified-diff auto-patch generator for healed locators (git apply / PR ready)."""

from __future__ import annotations

import difflib

from .models import HealingEvent, HealingStatus


def generate_unified_patch(
    events: list[HealingEvent],
    source_contents: dict[str, str],
) -> str:
    """Create a standard unified diff replacing healed broken selectors in source files."""
    by_file: dict[str, list[HealingEvent]] = {}
    for ev in events:
        if ev.status == HealingStatus.HEALED and ev.healed_selector and ev.source_file in source_contents:
            by_file.setdefault(ev.source_file, []).append(ev)

    patch_chunks: list[str] = []
    for file_path, file_events in sorted(by_file.items()):
        original = source_contents[file_path]
        updated = original
        for ev in file_events:
            assert ev.healed_selector is not None
            updated = updated.replace(f'"{ev.original_selector}"', f'"{ev.healed_selector}"')
            updated = updated.replace(f"'{ev.original_selector}'", f"'{ev.healed_selector}'")

        if updated != original:
            diff_lines = difflib.unified_diff(
                original.splitlines(keepends=True),
                updated.splitlines(keepends=True),
                fromfile=f"a/{file_path}",
                tofile=f"b/{file_path}",
            )
            patch_chunks.append("".join(diff_lines))

    return "\n".join(patch_chunks)
