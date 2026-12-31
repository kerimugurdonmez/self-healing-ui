"""Stdlib HTML parser, DOM simplifier for LLMs, CSS matcher, and unique selector builder."""

from __future__ import annotations

from html.parser import HTMLParser
import re
from typing import Any

from .models import DomElement

_VOID_TAGS = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"})
_SKIP_TEXT_TAGS = frozenset({"script", "style", "noscript", "svg"})
_SEMANTIC_TAGS = frozenset({"button", "a", "input", "select", "textarea", "label", "form", "h1", "h2", "h3"})
_ATTR_RE = re.compile(r'\[([a-zA-Z0-9_\-]+)(?:=(?:"([^"]*)"|\'([^\']*)\'|([^\]]+)))?\]')
_ID_RE = re.compile(r"#([a-zA-Z0-9_\-]+)")
_CLASS_RE = re.compile(r"\.([a-zA-Z0-9_\-]+)")
_TAG_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9\-]*)")


class _IndexedDomParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[DomElement] = []
        self._stack: list[DomElement] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if tag_l in _SKIP_TEXT_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return

        attr_map = {k.lower(): (v or "") for k, v in attrs}
        classes = [c for c in attr_map.get("class", "").split() if c]
        parent_tag = self._stack[-1].tag if self._stack else ""
        ancestors = tuple(el.tag for el in self._stack)

        el = DomElement(
            index=len(self.elements),
            tag=tag_l,
            el_id=attr_map.get("id", ""),
            classes=classes,
            name=attr_map.get("name", ""),
            role=attr_map.get("role", ""),
            aria_label=attr_map.get("aria-label", ""),
            data_testid=attr_map.get("data-testid", ""),
            placeholder=attr_map.get("placeholder", ""),
            input_type=attr_map.get("type", ""),
            href=attr_map.get("href", ""),
            parent_tag=parent_tag,
            ancestor_tags=ancestors,
            attrs=attr_map,
        )
        self.elements.append(el)
        if tag_l not in _VOID_TAGS:
            self._stack.append(el)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l in _SKIP_TEXT_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        for idx in range(len(self._stack) - 1, -1, -1):
            if self._stack[idx].tag == tag_l:
                del self._stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0 or not self._stack:
            return
        cleaned = " ".join(data.split())
        if not cleaned:
            return
        current = self._stack[-1]
        current.text = f"{current.text} {cleaned}".strip() if current.text else cleaned


def parse_dom(html: str) -> list[DomElement]:
    """Parse raw HTML into a flat list of indexed DomElement nodes."""
    parser = _IndexedDomParser()
    parser.feed(html)
    parser.close()
    return parser.elements


def simplify_dom_for_llm(elements: list[DomElement]) -> list[dict[str, Any]]:
    """Strip layout noise, scripts, and verbose wrappers to minimize LLM tokens."""
    simplified: list[dict[str, Any]] = []
    for el in elements:
        keep = (
            el.tag in _SEMANTIC_TAGS
            or (el.tag in {"div", "span"} and bool(el.el_id or el.role or el.data_testid or el.aria_label))
        )
        if not keep:
            continue
        node: dict[str, Any] = {"tag": el.tag}
        if el.el_id:
            node["id"] = el.el_id
        if el.data_testid:
            node["data-testid"] = el.data_testid
        if el.name:
            node["name"] = el.name
        if el.role:
            node["role"] = el.role
        if el.aria_label:
            node["aria-label"] = el.aria_label
        if el.placeholder:
            node["placeholder"] = el.placeholder
        if el.input_type:
            node["type"] = el.input_type
        if el.classes:
            node["class"] = " ".join(el.classes[:4])
        if el.text:
            node["text"] = el.text[:60]
        if el.parent_tag:
            node["parent"] = el.parent_tag
        simplified.append(node)
    return simplified


def _matches_simple_token(el: DomElement, token: str) -> bool:
    stripped = token.strip()
    if not stripped:
        return False

    # Check attribute selectors first and remove them from the token remainder.
    attrs = list(_ATTR_RE.finditer(stripped))
    remainder = _ATTR_RE.sub("", stripped)
    for match in attrs:
        attr_name = match.group(1).lower()
        expected_val = match.group(2) if match.group(2) is not None else (
            match.group(3) if match.group(3) is not None else match.group(4)
        )
        if attr_name not in el.attrs:
            return False
        if expected_val is not None and el.attrs[attr_name] != expected_val:
            return False

    ids = _ID_RE.findall(remainder)
    remainder = _ID_RE.sub("", remainder)
    for expected_id in ids:
        if el.el_id != expected_id:
            return False

    classes = _CLASS_RE.findall(remainder)
    remainder = _CLASS_RE.sub("", remainder)
    for expected_cls in classes:
        if expected_cls not in el.classes:
            return False

    tag_match = _TAG_RE.match(remainder.strip())
    if tag_match:
        expected_tag = tag_match.group(1).lower()
        if expected_tag != "*" and el.tag != expected_tag:
            return False
    elif remainder.strip() and remainder.strip() != "*":
        return False

    return True


def _split_selector_parts(selector: str) -> list[str]:
    """Split CSS selector on whitespace outside brackets/quotes."""
    parts: list[str] = []
    buf: list[str] = []
    bracket_depth = 0
    quote_char: str | None = None
    for ch in selector.strip():
        if quote_char:
            buf.append(ch)
            if ch == quote_char:
                quote_char = None
        elif ch in {'"', "'"}:
            quote_char = ch
            buf.append(ch)
        elif ch == "[":
            bracket_depth += 1
            buf.append(ch)
        elif ch == "]":
            bracket_depth = max(0, bracket_depth - 1)
            buf.append(ch)
        elif ch.isspace() and bracket_depth == 0:
            if buf:
                parts.append("".join(buf))
                buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append("".join(buf))
    return parts


def match_css_selector(elements: list[DomElement], selector: str) -> list[DomElement]:
    """Match a CSS selector deterministically against parsed DomElement nodes."""
    parts = _split_selector_parts(selector)
    if not parts:
        return []

    target_part = parts[-1]
    ancestor_parts = parts[:-1]

    matched: list[DomElement] = []
    for el in elements:
        if not _matches_simple_token(el, target_part):
            continue
        if ancestor_parts:
            # Verify ancestor tag names appear in order within el.ancestor_tags.
            pos = 0
            ok = True
            for anc_tok in ancestor_parts:
                anc_tag = anc_tok.strip().lower()
                found = False
                while pos < len(el.ancestor_tags):
                    if el.ancestor_tags[pos] == anc_tag:
                        pos += 1
                        found = True
                        break
                    pos += 1
                if not found:
                    ok = False
                    break
            if not ok:
                continue
        matched.append(el)
    return matched


def build_unique_selector(target: DomElement, all_elements: list[DomElement]) -> tuple[str, int]:
    """Construct the most resilient unique CSS selector for target, preferring data-testid and ID."""
    candidates: list[str] = []
    if target.data_testid:
        candidates.append(f'[data-testid="{target.data_testid}"]')
    if target.el_id:
        candidates.append(f"#{target.el_id}")
    if target.aria_label:
        candidates.append(f'{target.tag}[aria-label="{target.aria_label}"]')
    if target.name:
        candidates.append(f'{target.tag}[name="{target.name}"]')
    if target.placeholder:
        candidates.append(f'{target.tag}[placeholder="{target.placeholder}"]')
    if target.href and target.tag == "a":
        candidates.append(f'a[href="{target.href}"]')
    if target.classes:
        candidates.append(f"{target.tag}.{'.'.join(target.classes)}")
    if target.parent_tag and target.input_type:
        candidates.append(f'{target.parent_tag} {target.tag}[type="{target.input_type}"]')
    if target.parent_tag and target.classes:
        candidates.append(f"{target.parent_tag} {target.tag}.{target.classes[0]}")
    candidates.append(target.tag)

    best_sel = candidates[0]
    best_count = len(match_css_selector(all_elements, best_sel))
    for sel in candidates:
        count = len(match_css_selector(all_elements, sel))
        if count == 1:
            return sel, 1
        if 0 < count < best_count or best_count == 0:
            best_sel = sel
            best_count = count
    return best_sel, best_count
