"""Keyword search: the passages that use a question's words, up to the reader's place."""

import pytest
from epub_maker import chapter, make_book, tiny_book
from fakes import (
    FILLER,
    FakeClaude,
    WordEmbeddings,
    marker_book,
    markers,
    prepare_with_fakes,
)
from langchain_core.documents import Document
from test_reading import ALICE, give_text

from backend.ai.passages import save_passages
from backend.ai.search import (
    KeywordRetriever,
    MeaningRetriever,
    PassageRetriever,
    fuse,
    page_before,
)

# Each test publishes a text, so the library is put back afterwards.
pytestmark = pytest.mark.usefixtures("books_back_as_they_were")

PRIDE = "pride-and-prejudice"


def publish(db_session, tmp_path, book_id: str, data: bytes) -> None:
    """Publish this EPUB as the book's text, and cut it into passages."""
    give_text(db_session, tmp_path, book_id, data)
    save_passages(db_session, book_id)


def book_with(*texts: str) -> bytes:
    """An EPUB whose chapters each have one paragraph: chapter 1 is texts[0], and so on."""
    pages = {}
    toc = []
    for number, text in enumerate(texts, start=1):
        pages[f"chapter-{number}.xhtml"] = chapter(str(number), None, text)
        toc.append((f"text/chapter-{number}.xhtml", f"Chapter {number}"))
    return make_book(pages, toc)


def search(db_session, question: str, place: tuple[int, int], book_id=ALICE):
    """The passages found for a reader at place (chapter, paragraph), best first,
    as (chapter, first paragraph, last paragraph)."""
    retriever = KeywordRetriever(
        session=db_session, book_id=book_id, chapter=place[0], paragraph=place[1]
    )
    return [
        (
            d.metadata["chapter"],
            d.metadata["first_paragraph"],
            d.metadata["last_paragraph"],
        )
        for d in retriever.invoke(question)
    ]


def test_nothing_past_the_readers_place(db_session, tmp_path):
    # Every chapter is one passage, ¶0–2, and each one says "This is chapter N."
    publish(db_session, tmp_path, ALICE, tiny_book(chapters=3))
    for chapter_read in (1, 2, 3):
        for paragraph_read in (0, 1, 2):
            found = search(db_session, "chapter", (chapter_read, paragraph_read))
            # A chapter's passage counts once its last paragraph, ¶2, has been read.
            if paragraph_read == 2:
                finished = range(1, chapter_read + 1)
            else:
                finished = range(1, chapter_read)
            assert sorted(found) == [(number, 0, 2) for number in finished]


def test_other_forms_of_a_word_are_found(db_session, tmp_path):
    # tiny_book says "something to bookmark" and "an emphasised word".
    publish(db_session, tmp_path, ALICE, tiny_book(chapters=3))
    assert len(search(db_session, "Bookmarking", (3, 2))) == 3
    assert len(search(db_session, "EMPHASISE", (3, 2))) == 3


def test_passages_with_every_word_come_first(db_session, tmp_path):
    rabbits = book_with(
        "The rabbit ran past the queen.",
        "A rabbit, another rabbit, and a third rabbit, all running.",
        "The White Rabbit looked at his watch.",
        "Nothing to see here.",
    )
    publish(db_session, tmp_path, ALICE, rabbits)
    # Chapter 3 has both words. Then chapter 2, which says "rabbit" more than chapter 1.
    # Chapter 4 has neither, so it isn't found at all.
    assert search(db_session, "Where is the white rabbit?", (4, 0)) == [
        (3, 0, 0),
        (2, 0, 0),
        (1, 0, 0),
    ]


def test_questions_with_no_useful_words(db_session, tmp_path):
    publish(db_session, tmp_path, ALICE, tiny_book(chapters=3))
    # Only small words like "who" and "is", which are left out: nothing to search for.
    assert search(db_session, "Who is it?", (3, 2)) == []
    assert search(db_session, "xylophone", (3, 2)) == []
    assert search(db_session, "", (3, 2)) == []


def test_only_the_books_own_passages(db_session, tmp_path):
    publish(db_session, tmp_path, ALICE, tiny_book(chapters=3))
    publish(db_session, tmp_path, PRIDE, tiny_book(chapters=2))
    assert len(search(db_session, "chapter", (3, 2), book_id=ALICE)) == 3
    assert len(search(db_session, "chapter", (3, 2), book_id=PRIDE)) == 2


def test_passages_come_back_as_documents(db_session, tmp_path):
    publish(db_session, tmp_path, ALICE, tiny_book(chapters=1))
    retriever = KeywordRetriever(
        session=db_session, book_id=ALICE, chapter=1, paragraph=2
    )
    [document] = retriever.invoke("bookmark")
    assert document.page_content.startswith("This is chapter 1.")
    assert document.metadata["chapter"] == 1
    assert document.metadata["first_paragraph"] == 0
    assert document.metadata["last_paragraph"] == 2
    assert document.metadata["all_words"] is True
    assert document.metadata["rank"] > 0
    assert document.id == str(document.metadata["id"])


# ---- Meaning search, both together, and the page you're on ----


def test_meaning_search_respects_the_place_too(db_session, tmp_path):
    publish(db_session, tmp_path, ALICE, marker_book())
    prepare_with_fakes(db_session, ALICE, FakeClaude(), steps=["embeddings"])
    for place in [(1, -1), (1, 3), (2, 5), (3, 0), (3, 5)]:
        found = MeaningRetriever(
            session=db_session,
            embeddings=WordEmbeddings(),
            book_id=ALICE,
            chapter=place[0],
            paragraph=place[1],
        ).invoke("gardener orchard")
        if place != (1, -1):
            assert found
        assert all(
            (d.metadata["chapter"], d.metadata["last_paragraph"]) <= place
            for d in found
        )


def test_fusing_puts_what_both_found_first():
    def docs(*ids):
        return [Document(id=id, page_content=id, metadata={}) for id in ids]

    fused = fuse(docs("a", "b", "c"), docs("b", "c", "d"))
    assert [d.id for d in fused] == ["b", "c", "a", "d"]
    assert fused[0].metadata["score"] == 1 / 62 + 1 / 61


def test_the_companions_search_gives_the_best_few_in_book_order(db_session, tmp_path):
    publish(db_session, tmp_path, ALICE, marker_book(chapters=4))
    prepare_with_fakes(db_session, ALICE, FakeClaude(), steps=["embeddings"])
    found = PassageRetriever(
        session=db_session,
        embeddings=WordEmbeddings(),
        book_id=ALICE,
        chapter=4,
        paragraph=2,
        k=3,
    ).invoke("Where did the gardener walk?")
    places = [(d.metadata["chapter"], d.metadata["first_paragraph"]) for d in found]
    assert len(places) == 3
    assert places == sorted(places)
    assert all(place <= (4, 2) for place in places)


def test_the_page_youre_on(db_session, tmp_path):
    publish(db_session, tmp_path, ALICE, marker_book())
    page = page_before(db_session, ALICE, 2, 1, words=100)
    # The words just before the place, ending with the place itself.
    assert max(markers(page)) == (2, 1)
    assert page.endswith(FILLER)
    # Only just started a chapter: the end of the one before.
    assert markers(page_before(db_session, ALICE, 2, -1, words=100)) == {(1, 4), (1, 5)}
    assert page_before(db_session, ALICE, 1, -1) == ""
