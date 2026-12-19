"""An EPUB's web pages → chapters, with text that's safe to show on Shelf.

Four steps:

1. Read each page in the reading order into a tree of elements (parse_html).
2. Flatten each page into blocks: paragraphs, headings, quotes, lists (page_blocks).
3. Cut the blocks into chapters where the table of contents points, and where each page
   starts. Title pages, licences and notes are dropped (read_chapters).
4. Rebuild each chapter's text from a short list of plain tags, with no attributes, so
   nothing in an uploaded EPUB can run code or load anything on our site (clean_blocks).
"""

import html
import re
import zipfile
from dataclasses import dataclass, field
from html.parser import HTMLParser

from backend.epub import (
    Chapter,
    EpubError,
    Package,
    clean_text,
    link_target,
    read_file,
    read_xml,
)

# All the text pages together, unpacked. Moby-Dick is about 3 MB; more than this isn't a book.
MAX_TEXT_BYTES = 30 * 1024 * 1024

# Elements nested deeper than this are treated as if they were at this depth, so a page made
# of a million nested <div>s can't make our code recurse until it crashes.
MAX_DEPTH = 100

# A heading longer than this isn't a chapter's heading.
MAX_HEADING = 200

# A chapter shorter than this, whose table-of-contents entry has entries under it, is a
# part's title page ("Part I"), not a chapter.
PART_WORDS = 30

NCX = "{http://www.daisy.org/z3986/2005/ncx/}"

# ---- 1. Pages → trees ----

# Elements that never have content or an end tag.
VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "param", "source", "track", "wbr",
}  # fmt: skip


@dataclass
class Element:
    tag: str
    attrs: dict[str, str]
    # Text (str) and elements, in order.
    children: list = field(default_factory=list)


class TreeBuilder(HTMLParser):
    """Python's forgiving HTML parser, building a tree. It never expands entities defined
    in the page (only the standard ones, like &amp;), so XML bombs don't work on it, and it
    copes with pages that aren't quite valid XML."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Element("#root", {})
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        element = Element(tag, {name: value or "" for name, value in attrs})
        self.stack[-1].children.append(element)
        if tag not in VOID and len(self.stack) < MAX_DEPTH:
            self.stack.append(element)

    def handle_startendtag(self, tag, attrs):
        # <br/>, or <a id="x"/> in XHTML: an element with nothing inside.
        self.stack[-1].children.append(
            Element(tag, {name: value or "" for name, value in attrs})
        )

    def handle_endtag(self, tag):
        # Close the most recent element with this tag, and any left open inside it.
        # An end tag that matches nothing open is ignored.
        for depth in range(len(self.stack) - 1, 0, -1):
            if self.stack[depth].tag == tag:
                del self.stack[depth:]
                return

    def handle_data(self, data):
        children = self.stack[-1].children
        if children and isinstance(children[-1], str):
            children[-1] += data
        else:
            children.append(data)


def parse_html(data: bytes) -> Element:
    builder = TreeBuilder()
    builder.feed(data.decode("utf-8", errors="replace"))
    builder.close()
    return builder.root


def find_first(element: Element, tag: str) -> Element | None:
    """The first element with this tag, searching the whole tree (without recursion)."""
    waiting = [element]
    while waiting:
        current = waiting.pop(0)
        if current.tag == tag:
            return current
        waiting[0:0] = [
            child for child in current.children if isinstance(child, Element)
        ]
    return None


def text_of(node) -> str:
    """All the text inside an element, as it is (spaces and all).

    A line break (<br>) counts as a space, so the lines of a poem don't run together.
    """
    if isinstance(node, str):
        return node
    if node.tag == "br":
        return " "
    return "".join(text_of(child) for child in node.children)


def types_of(element: Element) -> set[str]:
    """What an element is, in the EPUB's own words: epub:type="chapter", role="doc-chapter".
    Prefixes are dropped, so "z3998:poem" → "poem", "doc-preface" → "preface"."""
    words = (
        element.attrs.get("epub:type", "").split()
        + element.attrs.get("role", "").split()
    )
    return {word.split(":")[-1].removeprefix("doc-") for word in words}


def ids_in(element: Element) -> set[str]:
    """Every id on this element and the elements inside it."""
    ids = set()
    waiting = [element]
    while waiting:
        current = waiting.pop()
        if current.attrs.get("id"):
            ids.add(current.attrs["id"])
        waiting.extend(
            child for child in current.children if isinstance(child, Element)
        )
    return ids


# ---- 2. Trees → blocks ----

# Blocks: what a page is made of. Each becomes one thing a reader reads in turn.
BLOCKS = {
    "p", "h1", "h2", "h3", "h4", "h5", "h6", "hgroup", "blockquote", "ul", "ol",
    "dl", "pre", "table", "hr",
}  # fmt: skip

# Containers only group blocks: we look inside them.
CONTAINERS = {
    "body", "section", "article", "div", "main", "header", "footer", "aside",
    "figure", "figcaption", "center", "details", "summary", "address",
}  # fmt: skip

# Dropped with everything inside: code, styling, forms, media, the page's own head...
DROPPED = {
    "head", "script", "style", "template", "noscript", "iframe", "object", "embed",
    "form", "button", "input", "select", "textarea", "nav", "audio", "video",
    "canvas", "map", "math", "svg",
}  # fmt: skip

# Pictures, which v1 of the reading room doesn't show. Counted, so the uploader is told.
PICTURES = {"img", "svg", "image", "picture", "video"}

HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


@dataclass
class Block:
    element: Element
    # The ids that point here: on the block, inside it, or on a container that starts with it.
    ids: set[str]
    # What the containers around it are (see types_of), like {"bodymatter", "chapter"}.
    context: set[str]


def has_picture(element: Element) -> bool:
    return element.tag in PICTURES or any(
        has_picture(child) for child in element.children if isinstance(child, Element)
    )


def page_blocks(page: Element) -> list[Block]:
    """A page's body as a flat list of blocks, in order."""
    body = find_first(page, "body") or page
    blocks: list[Block] = []
    # Ids of containers that have opened since the last block: they point at the next one.
    pending_ids: set[str] = set()
    # Text and inline elements found directly in a container, gathered into one paragraph.
    loose: list = []

    def flush_loose(context: set[str]) -> None:
        paragraph = Element("p", {}, list(loose))
        if text_of(paragraph).strip():
            add(paragraph, context)
        else:
            # No text, but maybe an empty <a id="chapter-2"/> that a link points at.
            pending_ids.update(ids_in(paragraph))
        loose.clear()

    def add(element: Element, context: set[str]) -> None:
        blocks.append(Block(element, pending_ids | ids_in(element), context))
        pending_ids.clear()

    def walk(container: Element, context: set[str]) -> None:
        for child in container.children:
            if isinstance(child, str):
                loose.append(child)
                continue
            if child.tag in DROPPED:
                continue
            # A figure that holds a picture is the picture: left out, and counted later.
            is_block = child.tag in BLOCKS or (
                child.tag == "figure" and has_picture(child)
            )
            if is_block:
                flush_loose(context)
                add(child, context)
            elif child.tag in CONTAINERS:
                flush_loose(context)
                if child.attrs.get("id"):
                    pending_ids.add(child.attrs["id"])
                walk(child, context | types_of(child))
            else:
                # Inline: <span>, <em>, <a>, <br>... and tags we don't know.
                loose.append(child)
        flush_loose(context)

    walk(body, types_of(body))
    return blocks


# ---- The table of contents ----


@dataclass
class Entry:
    title: str
    path: str
    fragment: str | None
    depth: int
    has_children: bool


def nav_entries(epub: zipfile.ZipFile, package: Package) -> list[Entry]:
    """The EPUB 3 table of contents: <nav epub:type="toc"> with nested <ol> lists."""
    page = parse_html(read_file(epub, package.nav.path))
    navs = []
    waiting = [page]
    while waiting:
        current = waiting.pop(0)
        if current.tag == "nav":
            navs.append(current)
        waiting.extend(
            child for child in current.children if isinstance(child, Element)
        )
    toc = next(
        (nav for nav in navs if "toc" in types_of(nav)), navs[0] if navs else None
    )
    if toc is None:
        return []

    entries: list[Entry] = []

    def walk_list(ol: Element, depth: int) -> None:
        for li in ol.children:
            if not isinstance(li, Element) or li.tag != "li":
                continue
            link = next(
                (
                    c
                    for c in li.children
                    if isinstance(c, Element) and c.tag in {"a", "span"}
                ),
                None,
            )
            sublist = next(
                (c for c in li.children if isinstance(c, Element) and c.tag == "ol"),
                None,
            )
            if link is not None and link.attrs.get("href"):
                path, fragment = link_target(package.nav.path, link.attrs["href"])
                if path:
                    entries.append(
                        Entry(
                            clean_text(text_of(link)),
                            path,
                            fragment,
                            depth,
                            sublist is not None,
                        )
                    )
            if sublist is not None and depth < MAX_DEPTH:
                walk_list(sublist, depth + 1)

    top = find_first(toc, "ol")
    if top is not None:
        walk_list(top, 0)
    return entries


def ncx_entries(epub: zipfile.ZipFile, package: Package) -> list[Entry]:
    """The EPUB 2 table of contents: toc.ncx, with nested <navPoint>s."""
    root = read_xml(epub, package.ncx.path)
    entries: list[Entry] = []

    def walk(parent, depth: int) -> None:
        for point in parent.findall(f"{NCX}navPoint"):
            label = point.find(f"{NCX}navLabel/{NCX}text")
            content = point.find(f"{NCX}content")
            children = point.findall(f"{NCX}navPoint")
            if content is not None and content.get("src"):
                path, fragment = link_target(package.ncx.path, content.get("src"))
                if path:
                    title = clean_text(label.text if label is not None else "")
                    entries.append(Entry(title, path, fragment, depth, bool(children)))
            if depth < MAX_DEPTH:
                walk(point, depth + 1)

    nav_map = root.find(f"{NCX}navMap")
    if nav_map is not None:
        walk(nav_map, 0)
    return entries


# ---- 3. Blocks → chapters ----

# What to do with each kind of section, by its epub:type.
# Left out completely: the ebook's own pages, not the book's.
SKIPPED_TYPES = {
    "titlepage", "halftitlepage", "fulltitle", "imprint", "colophon", "copyright-page",
    "toc", "landmarks", "loi", "lot", "cover", "frontispiece", "endnotes",
    "footnotes", "rearnotes", "footnote", "endnote", "index", "errata",
}  # fmt: skip
# The author's own words around the story: kept.
KEPT_EXTRA_TYPES = {
    "preface", "foreword", "introduction", "prologue", "preamble", "epilogue",
    "afterword", "conclusion",
}  # fmt: skip
# Listed, but left out until someone ticks them.
OPTIONAL_TYPES = {
    "dedication", "epigraph", "acknowledgments", "acknowledgements", "bibliography",
    "glossary", "appendix", "notice", "frontmatter", "backmatter", "other-credits",
    "contributors",
}  # fmt: skip

# Titles of an ebook's own pages, for EPUBs that don't say what their sections are.
SKIPPED_TITLES = re.compile(
    r"^(title ?page|half ?title|cover|copyright|contents|table of contents|colophon|"
    r"imprint|uncopyright|licen[cs]e|about (this|the) (e-?book|edition|publisher)|"
    r"(list of )?illustrations|footnotes|endnotes|notes)\b",
    re.IGNORECASE,
)

# The licence Project Gutenberg adds to its books.
GUTENBERG_LICENCE = re.compile(
    r"project gutenberg.{0,80}licen[cs]e", re.IGNORECASE | re.DOTALL
)

ROMAN = r"[IVXLCDM]+|[ivxlcdm]+|\d+"
# "Chapter IV. The Pool of Tears", "LETTER 2", "Book I: Something".
LABELLED = re.compile(
    rf"^(?P<label>(?:chapter|letter|part|book|volume|stave|canto|act|scene|section)\s+(?:{ROMAN}))"
    r"\b\.?(?:\s*[:.—–-]\s*|\s+)?(?P<title>.*)$",
    re.IGNORECASE,
)
# "IV", "IV.", "4": a heading that's only a number.
NUMBER_ONLY = re.compile(rf"^(?:{ROMAN})\.?$")
# A table-of-contents entry like "IV: The Pool of Tears".
NUMBERED_TITLE = re.compile(rf"^(?:{ROMAN})[.:]\s+(?P<title>.+)$")


@dataclass
class Heading:
    label: str | None
    title: str | None


def read_heading(element: Element, context: set[str]) -> Heading | None:
    """A chapter's heading → its label ("Chapter I") and title ("Down the Rabbit-Hole").

    Standard Ebooks marks the parts: <h2 epub:type="ordinal">I</h2>, <p epub:type="title">.
    Other EPUBs only have text, so that's read with patterns as a fallback.
    """
    if element.tag not in HEADINGS and element.tag != "hgroup":
        return None
    parts = (
        [c for c in element.children if isinstance(c, Element)]
        if element.tag == "hgroup"
        else [element]
    )

    title = label_word = ordinal = None
    plain = []
    for part in parts:
        marked = False
        for node in [part, *descendants(part)]:
            node_types = types_of(node)
            text = clean_text(text_of(node))
            if not text:
                continue
            if "title" in node_types or "fulltitle" in node_types:
                title = title or text
                marked = True
            elif "label" in node_types:
                label_word = label_word or text
                marked = True
            elif "ordinal" in node_types:
                ordinal = ordinal or text
                marked = True
        if not marked:
            plain.append(clean_text(text_of(part)))

    if label_word or ordinal:
        if not label_word:
            label_word = "Part" if "part" in context else "Chapter"
        label = " ".join(filter(None, [label_word, ordinal]))
        # An hgroup's untyped second line is a title too.
        return Heading(label, title or (" ".join(plain) or None))
    if title:
        return Heading(None, title)

    text = " ".join(plain)
    if not text or len(text) > MAX_HEADING:
        return None
    if NUMBER_ONLY.match(text):
        word = "Part" if "part" in context else "Chapter"
        return Heading(f"{word} {text.rstrip('.')}", None)
    match = LABELLED.match(text)
    if match:
        word, number = match["label"].split(None, 1)
        return Heading(f"{word.capitalize()} {number.upper()}", match["title"] or None)
    return Heading(None, text)


def descendants(element: Element) -> list[Element]:
    found = []
    waiting = [c for c in element.children if isinstance(c, Element)]
    while waiting:
        current = waiting.pop(0)
        found.append(current)
        waiting[0:0] = [c for c in current.children if isinstance(c, Element)]
    return found


@dataclass
class Segment:
    blocks: list[Block]
    # The table-of-contents entry that starts here, if any (a page start may have none).
    entry: Entry | None
    # Entries that point at the same place, before the last one: parts, usually.
    outer: list[Entry]


def classify(context: set[str], title: str, text: str) -> str:
    """ "skip", "optional" or "text", for a section with this context, title and text."""
    if context & SKIPPED_TYPES:
        return "skip"
    if GUTENBERG_LICENCE.search(text):
        return "skip"
    if context & KEPT_EXTRA_TYPES:
        return "text"
    if context & OPTIONAL_TYPES:
        return "optional"
    if title and SKIPPED_TITLES.match(title):
        return "skip"
    return "text"


def read_chapters(
    epub: zipfile.ZipFile, package: Package
) -> tuple[list[Chapter], list[str]]:
    """Every chapter of the book, in order, and warnings for the person checking it."""
    warnings: list[str] = []

    # Every block of every page, in reading order, and where each page and id starts.
    stream: list[Block] = []
    page_start: dict[str, int] = {}
    id_at: dict[tuple[str, str], int] = {}
    text_bytes = 0
    missing_pages = 0
    for item in package.spine:
        if item.path in page_start:
            continue
        try:
            data = read_file(epub, item.path)
        except EpubError:
            missing_pages += 1
            continue
        text_bytes += len(data)
        if text_bytes > MAX_TEXT_BYTES:
            raise EpubError(
                "That EPUB has more than 30 MB of text: longer than any book."
            )
        page_start[item.path] = len(stream)
        for block in page_blocks(parse_html(data)):
            for block_id in block.ids:
                id_at.setdefault((item.path, block_id), len(stream))
            stream.append(block)
    if missing_pages:
        warnings.append(
            f"{plural(missing_pages, 'page')} of the EPUB couldn’t be read, so they were left out."
        )

    # The table of contents.
    entries: list[Entry] = []
    try:
        if package.nav is not None:
            entries = nav_entries(epub, package)
        if not entries and package.ncx is not None:
            entries = ncx_entries(epub, package)
    except EpubError:
        entries = []
    if not entries:
        warnings.append(
            "The EPUB has no table of contents, so each of its pages became a chapter."
        )

    # Where chapters start: at each entry, and at the start of each page.
    starts: dict[int, list[Entry]] = {start: [] for start in page_start.values()}
    broken = 0
    for entry in entries:
        if entry.fragment:
            start = id_at.get((entry.path, entry.fragment))
        else:
            start = page_start.get(entry.path)
        if start is None:
            # The page isn't in the reading order (like the table of contents itself), or the id doesn't exist.
            if entry.path in page_start:
                broken += 1
            continue
        starts.setdefault(start, []).append(entry)
    if broken:
        warnings.append(
            f"{plural(broken, 'entry', 'entries')} in the EPUB’s table of contents "
            + (
                "points to nothing, so it was"
                if broken == 1
                else "point to nothing, so they were"
            )
            + " skipped."
        )

    positions = sorted(starts)
    segments = []
    for number, start in enumerate(positions):
        end = positions[number + 1] if number + 1 < len(positions) else len(stream)
        found = starts[start]
        segments.append(
            Segment(stream[start:end], found[-1] if found else None, found[:-1])
        )

    chapters: list[Chapter] = []
    pictures = notes = 0
    part: str | None = None
    part_depth = -1
    book_title = package.details.title.casefold()

    for segment in segments:
        if not segment.blocks:
            continue
        entry = segment.entry
        context = segment.blocks[0].context

        # Leaving a part: the next entry is at the part's level or above.
        if entry is not None and entry.depth <= part_depth:
            part, part_depth = None, -1

        # The heading is the first block with text (some EPUBs put an empty one first).
        first = next(
            (n for n, b in enumerate(segment.blocks) if clean_text(text_of(b.element))),
            0,
        )
        heading = read_heading(segment.blocks[first].element, context)
        blocks = segment.blocks[first + 1 :] if heading else segment.blocks
        cleaned = clean_blocks(blocks)
        entry_title = entry.title if entry else ""

        # A part's title page ("Part I", or the book's own half-title): it names the
        # chapters after it, and isn't a chapter itself.
        is_part = (
            (entry is not None and entry.has_children) or "part" in context
        ) and cleaned.words <= PART_WORDS
        if is_part:
            name = (heading and (heading.title or heading.label)) or entry_title
            if (
                name
                and name.casefold() != book_title
                and "halftitlepage" not in context
            ):
                part = name
                part_depth = entry.depth if entry else 0
            continue

        title = heading.title if heading else None
        label = heading.label if heading else None
        if not title:
            title = title_from_entry(entry_title, label)
        all_text = " ".join(text_of(block.element) for block in segment.blocks)
        kind = classify(context, title or label or "", all_text)
        if kind == "skip" or cleaned.words == 0:
            continue

        pictures += cleaned.pictures
        notes += cleaned.notes
        chapters.append(
            Chapter(
                label=label,
                title=title,
                part=part,
                html=cleaned.html,
                words=cleaned.words,
                include=kind == "text",
            )
        )

    if not chapters:
        raise EpubError("That EPUB has no text we could read.")
    if pictures:
        warnings.append(
            f"{plural(pictures, 'picture')} {'was' if pictures == 1 else 'were'} left out: the reading room shows the text only."
        )
    if notes:
        warnings.append(
            f"{plural(notes, 'link')} to {'a note was' if notes == 1 else 'notes were'} left out, and so were the notes."
        )
    return chapters, warnings


def title_from_entry(entry_title: str, label: str | None) -> str | None:
    """The title a table-of-contents entry adds, if the heading didn't have one.
    "IV: The Pool of Tears" → "The Pool of Tears"; "IV" or "Chapter IV" → None."""
    if not entry_title:
        return None
    match = NUMBERED_TITLE.match(entry_title)
    if match:
        return match["title"]
    if NUMBER_ONLY.match(entry_title):
        return None
    if label and entry_title.casefold() == label.casefold():
        return None
    match = LABELLED.match(entry_title)
    if match:
        return match["title"] or None
    return entry_title


def plural(count: int, word: str, words: str | None = None) -> str:
    return f"{count:,} {word if count == 1 else (words or word + 's')}"


# ---- 4. Blocks → safe HTML ----

# The only tags a chapter's HTML may contain, none of them with attributes.
# Every other tag is either dropped with its content (DROPPED, pictures, links to notes)
# or unwrapped: its text kept, the tag itself left out.
SAME_BLOCK = {
    "p", "blockquote", "ul", "ol", "li", "pre", "dl", "dt", "dd", "table", "thead",
    "tbody", "tfoot", "tr", "th", "td", "caption",
}  # fmt: skip
RENAMED = {
    "h1": "h2", "h2": "h2", "h3": "h2", "h4": "h3", "h5": "h3", "h6": "h3",
    "i": "em", "em": "em", "cite": "em", "dfn": "em", "b": "strong", "strong": "strong",
    "sup": "sup", "sub": "sub",
}  # fmt: skip
ALLOWED_TAGS = SAME_BLOCK | set(RENAMED.values()) | {"br", "hr"}

WORD = re.compile(r"\w+(?:['’\-]\w+)*")


@dataclass
class Cleaned:
    html: str
    words: int
    pictures: int
    notes: int


def clean_blocks(blocks: list[Block]) -> Cleaned:
    """Rebuild the blocks' text with only the tags in ALLOWED_TAGS, and no attributes."""
    counts = {"pictures": 0, "notes": 0}
    out: list[str] = []
    words = 0

    def is_note_link(element: Element) -> bool:
        return element.tag == "a" and bool(
            {"noteref", "footnote-ref"} & types_of(element)
        )

    def inline(node, in_pre: bool) -> str:
        """The HTML for some text and the elements inside it."""
        if isinstance(node, str):
            text = node if in_pre else re.sub(r"\s+", " ", node)
            return html.escape(text, quote=False)
        if node.tag in DROPPED:
            if node.tag == "svg":
                counts["pictures"] += 1
            return ""
        if node.tag in PICTURES:
            counts["pictures"] += 1
            return ""
        if is_note_link(node):
            counts["notes"] += 1
            return ""
        if node.tag == "br":
            return "<br>"
        inner = "".join(inline(child, in_pre) for child in node.children)
        tag = RENAMED.get(node.tag)
        if tag in {"em", "strong", "sup", "sub"} and inner.strip():
            return f"<{tag}>{inner}</{tag}>"
        # A heading or block inside a paragraph (invalid, but it happens): keep its text.
        return inner

    def tidy(inner: str) -> str:
        # Two spaces meet where something between them was left out.
        inner = re.sub(r" {2,}", " ", inner)
        inner = re.sub(r"\s*<br>\s*", "<br>", inner).strip()
        return re.sub(r"^(<br>)+|(<br>)+$", "", inner)

    def block(element: Element) -> str:
        """The HTML for one block element."""
        tag = element.tag
        if tag in DROPPED:
            return ""
        if tag == "figure" and has_picture(element):
            counts["pictures"] += 1
            return ""
        if tag == "hr":
            return "<hr>"
        if tag == "hgroup":
            # Each line of a heading group: headings stay headings, the rest become paragraphs.
            return "".join(
                block(
                    child if child.tag in HEADINGS else Element("p", {}, child.children)
                )
                for child in element.children
                if isinstance(child, Element)
            )
        if tag in {
            "blockquote",
            "ul",
            "ol",
            "dl",
            "table",
            "thead",
            "tbody",
            "tfoot",
            "tr",
        }:
            inner = "".join(block_or_loose(element))
            return f"<{tag}>{inner}</{tag}>" if inner else ""
        if tag == "pre":
            inner = "".join(inline(child, True) for child in element.children)
            return f"<pre>{inner.strip(chr(10))}</pre>" if inner.strip() else ""

        out_tag = RENAMED.get(tag) if tag in HEADINGS else tag
        if out_tag not in SAME_BLOCK | {"h2", "h3"}:
            out_tag = "p"
        inner = tidy("".join(inline(child, False) for child in element.children))
        return f"<{out_tag}>{inner}</{out_tag}>" if inner else ""

    def block_or_loose(container: Element) -> list[str]:
        """What's inside a quote, list or table: its blocks, with loose text made into paragraphs.
        Containers inside (a letter's <header>, a <section>) are looked into."""
        parts: list[str] = []
        loose: list = []

        def flush():
            if loose:
                inner = tidy("".join(inline(node, False) for node in loose))
                if inner:
                    wrapper = "li" if container.tag in {"ul", "ol"} else "p"
                    parts.append(f"<{wrapper}>{inner}</{wrapper}>")
                loose.clear()

        def walk(parent: Element):
            for child in parent.children:
                if isinstance(child, str):
                    loose.append(child)
                elif child.tag in CONTAINERS and not (
                    child.tag == "figure" and has_picture(child)
                ):
                    flush()
                    walk(child)
                elif (
                    child.tag in BLOCKS
                    or child.tag in SAME_BLOCK
                    or child.tag in DROPPED
                    or child.tag == "figure"
                ):
                    flush()
                    parts.append(block(child))
                else:
                    loose.append(child)
            flush()

        walk(container)
        return [part for part in parts if part]

    for item in blocks:
        made = block(item.element)
        if made:
            out.append(made)
            words += len(WORD.findall(html.unescape(re.sub(r"<[^>]+>", " ", made))))

    return Cleaned("".join(out), words, counts["pictures"], counts["notes"])
