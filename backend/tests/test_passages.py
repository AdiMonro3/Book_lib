"""Cutting a book into passages, for the reading companion to search."""

import pytest
from epub_maker import tiny_book
from sqlalchemy import func, select
from test_reading import ALICE, give_text

from backend.ai.passages import make_passages, save_passages
from backend.models import Chapter, Passage


def chapter_of(*paragraphs: str) -> Chapter:
    """Chapter 1 of a book, kept in memory only (never saved): one <p> per paragraph."""
    html = "".join(f"<p>{paragraph}</p>" for paragraph in paragraphs)
    return Chapter(book_id="a-book", position=1, html=html)


def words(count: int) -> str:
    """A paragraph of this many words."""
    return " ".join(["word"] * count)


def places(passages: list[Passage]) -> list[tuple[int, int, int]]:
    """Each passage as (first paragraph, last paragraph, words)."""
    return [(p.first_paragraph, p.last_paragraph, p.word_count) for p in passages]


# ---- Cutting one chapter ----


def test_paragraphs_are_added_until_there_are_enough_words():
    passages = make_passages(chapter_of(*[words(50)] * 10))
    assert places(passages) == [(0, 3, 200), (4, 7, 200), (8, 9, 100)]
    assert all(p.book_id == "a-book" and p.chapter == 1 for p in passages)


def test_a_paragraph_is_never_cut_in_two():
    passages = make_passages(chapter_of(words(30), words(500), words(80)))
    assert places(passages) == [(0, 1, 530), (2, 2, 80)]


def test_a_few_words_at_the_end_join_the_passage_before():
    passages = make_passages(chapter_of(*[words(50)] * 4, words(10)))
    assert places(passages) == [(0, 4, 210)]


def test_a_short_chapter_is_one_passage():
    assert places(make_passages(chapter_of(words(20)))) == [(0, 0, 20)]
    assert make_passages(Chapter(book_id="a-book", position=1, html="")) == []


def test_the_text_keeps_its_paragraphs_apart():
    [passage] = make_passages(chapter_of("One two.", "Three four."))
    assert passage.text == "One two.\n\nThree four."


def test_paragraphs_without_words_still_count():
    # A line across the page (<hr>) has no words, but the reading room counts it,
    # so "Two." is paragraph 2.
    chapter = Chapter(book_id="a-book", position=1, html="<p>One.</p><hr><p>Two.</p>")
    [passage] = make_passages(chapter)
    assert (passage.first_paragraph, passage.last_paragraph) == (0, 2)
    assert passage.text == "One.\n\nTwo."


def test_the_lines_of_a_poem_stay_apart():
    [passage] = make_passages(chapter_of("Where the three roads meet,<br>And the feet"))
    assert passage.text == "Where the three roads meet, And the feet"


# ---- Saving a whole book's passages ----


def count_passages(db_session, book_id: str) -> int:
    return db_session.scalar(
        select(func.count()).select_from(Passage).where(Passage.book_id == book_id)
    )


@pytest.mark.usefixtures("books_back_as_they_were")
def test_saving_a_books_passages(db_session, tmp_path):
    # 3 chapters, each 3 short paragraphs: one passage per chapter.
    give_text(db_session, tmp_path, ALICE, tiny_book(chapters=3))
    assert save_passages(db_session, ALICE) == 3

    passages = db_session.scalars(
        select(Passage).where(Passage.book_id == ALICE).order_by(Passage.chapter)
    ).all()
    assert [(p.chapter, p.first_paragraph, p.last_paragraph) for p in passages] == [
        (1, 0, 2),
        (2, 0, 2),
        (3, 0, 2),
    ]
    assert passages[0].text.startswith("This is chapter 1. It has a few words in it.")

    # Saving again puts new ones in place of the old, so there's never a second copy.
    assert save_passages(db_session, ALICE) == 3
    assert count_passages(db_session, ALICE) == 3


@pytest.mark.usefixtures("books_back_as_they_were")
def test_a_new_text_takes_the_old_passages_away(db_session, tmp_path):
    give_text(db_session, tmp_path, ALICE, tiny_book(chapters=3))
    save_passages(db_session, ALICE)
    # Publishing a new text replaces the chapters, and their passages go with them.
    give_text(db_session, tmp_path, ALICE, tiny_book(chapters=2))
    assert count_passages(db_session, ALICE) == 0


def test_a_book_without_text_has_no_passages(db_session):
    assert save_passages(db_session, "moby-dick") == 0
