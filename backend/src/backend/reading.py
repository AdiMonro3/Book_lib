"""Reading a stored chapter: its paragraphs, and short names for lists."""

from backend.epub import clean_text
from backend.epub_text import Element, parse_html, text_of
from backend.models import Chapter

# How long a bookmark's excerpt is, at most.
EXCERPT_LENGTH = 160


def paragraph_texts(html: str) -> list[str]:
    """The text of each paragraph of a chapter, in order, as the reading room counts them.

    A paragraph is each block at the top of the chapter (<p>, <h2>, <ul>...), except that
    a quote's own paragraphs count one by one, so a long letter isn't one "paragraph".
    The reading room's useReadingPlace.js counts the same way.
    """
    blocks = []
    for node in parse_html(html.encode()).children:
        if not isinstance(node, Element):
            continue
        if node.tag == "blockquote":
            blocks.extend(
                child for child in node.children if isinstance(child, Element)
            )
        else:
            blocks.append(node)
    return [clean_text(text_of(block)) for block in blocks]


def excerpt(text: str) -> str:
    """The start of a paragraph, cut at a word, for a list of bookmarks."""
    if len(text) <= EXCERPT_LENGTH:
        return text
    return text[: EXCERPT_LENGTH - 1].rsplit(" ", 1)[0].rstrip(",;:—") + "…"


def chapter_name(chapter: Chapter) -> str:
    """ "Down the Rabbit-Hole", or "Chapter I" when it has no title."""
    return chapter.title or chapter.label or f"Chapter {chapter.position}"
