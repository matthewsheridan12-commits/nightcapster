"""Markdown helpers for the site build.

Turns the repository's own Markdown files into HTML for the site, rewrites links
between repository files into links between site pages, and turns the task-list
items in CHECKLIST.md into real checkboxes.

Reads local files only. Licensed MIT (see LICENSES/MIT.txt).
"""
from __future__ import annotations

import hashlib
import html
import posixpath
import re
from dataclasses import dataclass, field

from markdown_it import MarkdownIt
from markdown_it.token import Token
from markupsafe import Markup


class MarkdownError(ValueError):
    """Raised when a Markdown file does not have the shape the site needs."""


def _parser() -> MarkdownIt:
    # CommonMark plus tables. Raw HTML in the Markdown is not passed through.
    return MarkdownIt("commonmark", {"html": False}).enable("table")


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "section"


def plain_text(markdown_inline: str) -> str:
    """Inline Markdown to plain text (no tags, entities decoded)."""
    rendered = _parser().renderInline(markdown_inline)
    return html.unescape(re.sub(r"<[^>]+>", "", rendered))


# ---------------------------------------------------------------------------
# Links between repository files become links between site pages.


@dataclass
class LinkMap:
    """Maps a repository path to a site path, or to the file on the repository host."""

    pages: dict[str, str]            # repository path -> site path ("" is the home page)
    repo_url: str
    branch: str
    repo_dirs: set[str] = field(default_factory=set)

    def resolve(self, href: str, source_path: str, page_path: str) -> str:
        """Return the href to use on the page at `page_path` for a link found in `source_path`."""
        if re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I) or href.startswith("//"):
            return href
        if href.startswith("#"):
            return href
        target, _, fragment = href.partition("#")
        base = posixpath.dirname(source_path)
        repo_path = posixpath.normpath(posixpath.join(base, target)) if target else source_path
        if repo_path.startswith(".."):
            raise MarkdownError(f"{source_path}: link {href!r} points outside the repository")
        is_dir = target.endswith("/") or repo_path in self.repo_dirs
        key = repo_path.rstrip("/") + ("/" if is_dir else "")
        if key in self.pages:
            out = relative_url(page_path, self.pages[key])
        else:
            kind = "tree" if is_dir else "blob"
            out = f"{self.repo_url}/{kind}/{self.branch}/{repo_path.rstrip('/')}"
        return out + (f"#{fragment}" if fragment else "")


def relative_url(from_page: str, to_path: str) -> str:
    """Relative URL from one site path to another. Site paths look like '' or 'incidents/x/'."""
    start = from_page.rstrip("/") or "."
    target = to_path.rstrip("/") or "."
    rel = posixpath.relpath(target, start)
    if to_path == "" or to_path.endswith("/"):
        return "./" if rel == "." else rel + "/"
    return rel


# ---------------------------------------------------------------------------
# Rendering


@dataclass
class Rendered:
    html: Markup
    headings: list[tuple[int, str, str]]   # (level, id, text)


def _heading_ids(tokens: list[Token], used: set[str]) -> list[tuple[int, str, str]]:
    found = []
    for i, tok in enumerate(tokens):
        if tok.type != "heading_open":
            continue
        text = plain_text(tokens[i + 1].content)
        base = slugify(text)
        slug, n = base, 2
        while slug in used:
            slug, n = f"{base}-{n}", n + 1
        used.add(slug)
        tok.attrSet("id", slug)
        found.append((int(tok.tag[1]), slug, text))
    return found


def _rewrite_links(tokens: list[Token], links: LinkMap | None, source_path: str, page_path: str) -> None:
    if links is None:
        return
    for tok in tokens:
        for child in tok.children or []:
            if child.type == "link_open":
                child.attrSet("href", links.resolve(child.attrGet("href") or "", source_path, page_path))


def _shift_headings(tokens: list[Token], shift: int) -> None:
    for tok in tokens:
        if tok.type in ("heading_open", "heading_close"):
            level = min(6, max(1, int(tok.tag[1]) + shift))
            tok.tag = f"h{level}"


def _wrap_tables(tokens: list[Token]) -> list[Token]:
    """Wrap each table in a scrollable region that the keyboard can reach, named by its headings."""
    out: list[Token] = []
    used: set[str] = set()
    for i, tok in enumerate(tokens):
        if tok.type == "table_open":
            heads = []
            for later in tokens[i + 1:]:
                if later.type == "thead_close":
                    break
                if later.type == "inline":
                    heads.append(plain_text(later.content))
            base = "Table: " + ", ".join(h for h in heads[:3] if h)
            label, n = base, 2
            while label in used:
                label, n = f"{base} ({n})", n + 1
            used.add(label)
            wrapper = Token("html_block", "", 0)
            wrapper.content = f'<section class="table-scroll" aria-label="{html.escape(label)}" tabindex="0">\n'
            out.append(wrapper)
        out.append(tok)
        if tok.type == "table_close":
            closer = Token("html_block", "", 0)
            closer.content = "</section>\n"
            out.append(closer)
    return out


def render(
    text: str,
    *,
    links: LinkMap | None = None,
    source_path: str = "",
    page_path: str = "",
    heading_shift: int = 0,
    used_ids: set[str] | None = None,
    checklist: "ChecklistState | None" = None,
) -> Rendered:
    md = _parser()
    tokens = md.parse(text)
    used = used_ids if used_ids is not None else set()
    headings = _heading_ids(tokens, used)
    _rewrite_links(tokens, links, source_path, page_path)
    if checklist is not None:
        _checkboxes(tokens, checklist, headings)
    if heading_shift:
        _shift_headings(tokens, heading_shift)
        headings = [(level + heading_shift, slug, text) for level, slug, text in headings]
    tokens = _wrap_tables(tokens)
    return Rendered(Markup(md.renderer.render(tokens, md.options, {})), headings)


def render_inline(text: str) -> Markup:
    """One-line prose from a data file: backticks become code, nothing else is special."""
    return Markup(_parser().renderInline(" ".join(str(text).split())))


# ---------------------------------------------------------------------------
# Sections


@dataclass
class Section:
    title: str      # heading text as written (inline Markdown)
    level: int
    body: str       # Markdown under the heading, up to the next heading of the same or a higher level


def split_sections(text: str, level: int = 2) -> tuple[str, list[Section]]:
    """Split Markdown into the text before the first heading of `level`, and the sections after."""
    marker = "#" * level + " "
    preamble: list[str] = []
    sections: list[Section] = []
    current: list[str] | None = None
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        if not in_fence and line.startswith(marker):
            current = []
            sections.append(Section(line[len(marker):].strip(), level, ""))
            sections[-1].body = current  # type: ignore[assignment]
            continue
        (preamble if current is None else current).append(line)
    for s in sections:
        s.body = "\n".join(s.body).strip() + "\n"  # type: ignore[arg-type]
    return "\n".join(preamble).strip() + "\n", sections


def find_section(sections: list[Section], title: str, source: str) -> Section:
    for s in sections:
        if plain_text(s.title).strip().lower() == title.lower():
            return s
    have = ", ".join(repr(plain_text(s.title)) for s in sections)
    raise MarkdownError(f"{source}: the site needs a section headed {title!r}; found {have}")


def title_and_body(text: str, source: str) -> tuple[str, str]:
    """Split a file into its first-level heading and everything after it."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("# "):
            return line[2:].strip(), "\n".join(lines[i + 1:]).strip() + "\n"
        if line.strip():
            break
    raise MarkdownError(f"{source}: the file must start with a '# ' heading")


# ---------------------------------------------------------------------------
# Checklist: "- [ ] text" becomes a checkbox with a stable id.


@dataclass
class ChecklistItem:
    id: str
    section_id: str
    text: str


@dataclass
class ChecklistState:
    items: list[ChecklistItem] = field(default_factory=list)


def _group_sections(tokens: list[Token]) -> None:
    """Wrap each third-level heading and what follows it in a <section>, so it can be hidden as one."""
    out: list[Token] = []
    open_section = False

    def close() -> None:
        nonlocal open_section
        if open_section:
            end = Token("html_block", "", 0)
            end.content = "</section>\n"
            out.append(end)
            open_section = False

    for tok in tokens:
        if tok.type == "heading_open" and tok.tag in ("h1", "h2", "h3"):
            close()
            if tok.tag == "h3":
                start = Token("html_block", "", 0)
                start.content = f'<section class="service" aria-labelledby="{tok.attrGet("id")}">\n'
                out.append(start)
                open_section = True
        out.append(tok)
    close()
    tokens[:] = out


def _checkboxes(tokens: list[Token], state: ChecklistState, headings: list[tuple[int, str, str]]) -> None:
    heading_ids = iter(slug for _, slug, _ in headings)
    section_id = "top"
    seen: set[str] = set()
    for i, tok in enumerate(tokens):
        if tok.type == "heading_open":
            section_id = next(heading_ids)
            continue
        if tok.type != "inline" or not tok.content.startswith("[ ] "):
            continue
        if i < 2 or tokens[i - 2].type != "list_item_open":
            continue
        children = tok.children or []
        if not children or children[0].type != "text" or not children[0].content.startswith("[ ] "):
            continue
        children[0].content = children[0].content[4:]
        tok.content = tok.content[4:]
        text = plain_text(tok.content)
        # The id comes from the section and the wording, so a saved tick stays with its
        # item when items are added or reordered, and resets when the wording changes.
        digest = hashlib.sha256(f"{section_id}\n{text}".encode()).hexdigest()[:10]
        item_id = f"c-{digest}"
        if item_id in seen:
            raise MarkdownError(f"CHECKLIST.md: two identical items in section {section_id!r}: {text!r}")
        seen.add(item_id)
        state.items.append(ChecklistItem(item_id, section_id, text))
        tokens[i - 2].attrSet("class", "task")
        box = Token("html_inline", "", 0)
        box.content = (
            f'<input type="checkbox" id="{item_id}" data-section="{html.escape(section_id)}">'
            f'<label for="{item_id}">'
        )
        end = Token("html_inline", "", 0)
        end.content = "</label>"
        tok.children = [box, *children, end]
    _group_sections(tokens)
    # Mark the lists that hold tasks so the stylesheet can drop their bullets.
    stack: list[Token] = []
    for tok in tokens:
        if tok.type == "bullet_list_open":
            stack.append(tok)
        elif tok.type == "bullet_list_close":
            stack.pop()
        elif tok.type == "list_item_open" and tok.attrGet("class") == "task" and stack:
            stack[-1].attrSet("class", "tasks")
