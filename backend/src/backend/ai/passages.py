"""Cutting a book into passages: the pieces of text the companion searches."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.models import Chapter, Passage
from backend.reading import paragraph_texts

# Paragraphs are added to a passage until it has at least this many words.
WORDS_PER_PASSAGE = 200

# A chapter's last few paragraphs, if they have fewer words than this, join the passage
# before them instead of being a tiny passage of their own.
FEWEST_WORDS = 50


def make_passages(chapter: Chapter) -> list[Passage]:
    """Cut one chapter into passages of whole paragraphs, about WORDS_PER_PASSAGE words each."""
    # The paragraphs of each passage, as (paragraph number, text).
    groups = []
    # The passage being filled, and how many words it has so far.
    group = []
    words = 0
    for number, text in enumerate(paragraph_texts(chapter.html)):
        # A paragraph with no words (a line across the page) has nothing to search.
        if not text:
            continue
        group.append((number, text))
        words += len(text.split())
        if words >= WORDS_PER_PASSAGE:
            groups.append(group)
            group = []
            words = 0

    # The end of the chapter: what's left is its last passage, or part of the one before.
    if group:
        if groups and words < FEWEST_WORDS:
            groups[-1].extend(group)
        else:
            groups.append(group)

    return [passage_from(chapter, group) for group in groups]


def passage_from(chapter: Chapter, paragraphs: list[tuple[int, str]]) -> Passage:
    """One passage holding these paragraphs, given as (paragraph number, text) in order."""
    text = "\n\n".join(paragraph for _, paragraph in paragraphs)
    return Passage(
        book_id=chapter.book_id,
        chapter=chapter.position,
        first_paragraph=paragraphs[0][0],
        last_paragraph=paragraphs[-1][0],
        text=text,
        word_count=len(text.split()),
    )


def save_passages(session: Session, book_id: str) -> int:
    """Cut every chapter of a book into passages, and save them in place of any old ones.

    Returns how many passages there are now.
    """
    chapters = session.scalars(
        select(Chapter).where(Chapter.book_id == book_id).order_by(Chapter.position)
    )
    passages = []
    for chapter in chapters:
        passages.extend(make_passages(chapter))

    session.execute(delete(Passage).where(Passage.book_id == book_id))
    session.add_all(passages)
    session.commit()
    return len(passages)
