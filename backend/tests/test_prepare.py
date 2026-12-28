"""Preparing a book for the reading companion: each step, resuming, and starting over."""

import time

import pytest
from fakes import FakeClaude, WordEmbeddings, marker_book, markers, prepare_with_fakes
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, make_url, select
from sqlalchemy.orm import Session
from test_reading import ALICE, give_text

import backend.ai.__main__ as command
from backend.ai.prepare import STEPS, PrepareError, estimate, work_left
from backend.config import settings
from backend.main import app
from backend.models import AiRequest, Book, ChapterSummary, LoreChapter, Passage

pytestmark = pytest.mark.usefixtures("books_back_as_they_were")


def count(db_session, table, **where) -> int:
    query = select(func.count()).select_from(table)
    for column, value in where.items():
        query = query.where(getattr(table, column) == value)
    return db_session.scalar(query)


def test_preparing_a_book(db_session, tmp_path):
    give_text(db_session, tmp_path, ALICE, marker_book())
    book = db_session.get(Book, ALICE)
    assert work_left(db_session, book) == {
        "passages": 1,
        "embeddings": 0,
        "summaries": 3,
        "lore": 3,
    }
    assert estimate(db_session, book, ["summaries", "lore"], "claude-opus-5-5") > 0

    claude = FakeClaude()
    prepare_with_fakes(db_session, ALICE, claude)

    db_session.refresh(book)
    assert book.ai_status == "ready"
    assert book.ai_prepared_at is not None
    assert not any(work_left(db_session, book).values())
    assert count(db_session, Passage, book_id=ALICE) > 0
    assert count(db_session, ChapterSummary, book_id=ALICE) == 3
    assert count(db_session, LoreChapter, book_id=ALICE) == 3
    # Three summaries and three chapters of lore, each written down with its tokens.
    assert count(db_session, AiRequest, kind="summary") == 3
    assert count(db_session, AiRequest, kind="lore") == 3
    assert len(claude.prompts) == 6

    # The website can see it's ready.
    assert TestClient(app).get(f"/api/books/{ALICE}").json()["aiReady"] is True


def test_a_summary_sees_only_its_own_chapter(db_session, tmp_path):
    give_text(db_session, tmp_path, ALICE, marker_book())
    claude = FakeClaude()
    prepare_with_fakes(db_session, ALICE, claude, steps=["summaries"])
    for number, prompt in enumerate(claude.prompts, start=1):
        assert {chapter for chapter, _ in markers(prompt)} == {number}


def test_running_it_again_does_nothing_new(db_session, tmp_path):
    give_text(db_session, tmp_path, ALICE, marker_book())
    prepare_with_fakes(db_session, ALICE, FakeClaude())
    again = FakeClaude()
    prepare_with_fakes(db_session, ALICE, again)
    assert again.prompts == []
    assert db_session.get(Book, ALICE).ai_status == "ready"


def test_a_step_that_fails_can_be_carried_on(db_session, tmp_path):
    give_text(db_session, tmp_path, ALICE, marker_book())
    with pytest.raises(PrepareError, match="summary of chapter 1"):
        prepare_with_fakes(db_session, ALICE, FakeClaude(refuse=True))
    book = db_session.get(Book, ALICE)
    db_session.refresh(book)
    assert book.ai_status == "failed"
    # The free steps it had done are kept; running it again finishes the rest.
    assert work_left(db_session, book)["embeddings"] == 0
    prepare_with_fakes(db_session, ALICE, FakeClaude())
    db_session.refresh(book)
    assert book.ai_status == "ready"


def test_only_some_steps(db_session, tmp_path):
    give_text(db_session, tmp_path, ALICE, marker_book())
    claude = FakeClaude()
    prepare_with_fakes(db_session, ALICE, claude, steps=["passages", "embeddings"])
    book = db_session.get(Book, ALICE)
    db_session.refresh(book)
    # Free steps only: nothing was sent to Claude, and the book isn't ready yet.
    assert claude.prompts == []
    assert book.ai_status == "none"


def test_a_new_text_starts_the_companion_again(db_session, tmp_path):
    give_text(db_session, tmp_path, ALICE, marker_book())
    prepare_with_fakes(db_session, ALICE, FakeClaude())
    give_text(db_session, tmp_path, ALICE, marker_book(chapters=2))
    book = db_session.get(Book, ALICE)
    db_session.refresh(book)
    assert book.ai_status == "none"
    assert book.ai_prepared_at is None
    # Everything made from the old chapters went with them.
    for table in (Passage, ChapterSummary, LoreChapter):
        assert count(db_session, table, book_id=ALICE) == 0


# Neon ends a connection that sits idle inside a transaction for 5 minutes
# (idle_in_transaction_session_timeout), and one call to Claude, or the "Go on?" question,
# can wait longer than that. Here the limit is a quarter of a second, and every wait is
# longer, so a transaction left open across one fails the test.
IDLE_LIMIT_MS = 250
SLOW = 0.6


def neon_like_engine():
    return create_engine(
        make_url(settings.db_url).set(database="shelf_test"),
        connect_args={
            "options": f"-c idle_in_transaction_session_timeout={IDLE_LIMIT_MS}"
        },
    )


def test_a_slow_model_doesnt_hold_the_database_open(db_session, tmp_path):
    give_text(db_session, tmp_path, ALICE, marker_book())
    engine = neon_like_engine()
    with Session(engine) as session:
        prepare_with_fakes(session, ALICE, FakeClaude(wait=SLOW))
    engine.dispose()
    book = db_session.get(Book, ALICE)
    db_session.refresh(book)
    assert book.ai_status == "ready"
    assert count(db_session, AiRequest, kind="lore") == 3


def test_waiting_at_go_on_doesnt_hold_the_database_open(
    db_session, tmp_path, monkeypatch
):
    give_text(db_session, tmp_path, ALICE, marker_book())
    engine = neon_like_engine()
    claude = FakeClaude()

    def slow_yes(question: str) -> str:
        time.sleep(SLOW)
        return "y"

    monkeypatch.setattr(command, "engine", engine)
    monkeypatch.setattr(command, "chat_model", lambda job: claude)
    monkeypatch.setattr(command, "get_embeddings", WordEmbeddings)
    monkeypatch.setattr("builtins.input", slow_yes)
    command.prepare_book(ALICE, list(STEPS), yes=False)
    engine.dispose()
    book = db_session.get(Book, ALICE)
    db_session.refresh(book)
    assert book.ai_status == "ready"
