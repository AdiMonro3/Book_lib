"""Preparing a book for the reading companion, step by step.

1. passages: cut the chapters into passages (free).
2. embeddings: a meaning vector for each passage, from the local model (free).
3. summaries: the chat model summarises each chapter on its own (costs money).
4. lore: the chat model reads the chapters in order for the lore map (costs money).

Every step skips what's already done, so a run that stopped part way can simply be run again.
The book is "ready" once all four are complete.
"""

from collections.abc import Callable

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend.ai.llm import Job, cost_of, prices_of, why_it_stopped
from backend.ai.lore import cast_list, read_chapter_lore, save_chapter_lore
from backend.ai.passages import save_passages
from backend.ai.summaries import summarise
from backend.ai.usage import record, tokens_of
from backend.models import (
    Book,
    Chapter,
    ChapterSummary,
    LoreChapter,
    Passage,
)
from backend.reading import chapter_name, paragraph_texts

STEPS = ("passages", "embeddings", "summaries", "lore")

# Passages embedded at a time.
BATCH = 32

# For the estimate: tokens per word, and what each call adds (instructions, thinking, the
# answer itself). Rough, from trying it: real costs are printed as the calls are made.
TOKENS_PER_WORD = 1.4
SUMMARY_EXTRA = {"input": 300, "output": 900}
LORE_EXTRA = {"input": 1500, "output": 4000}


class PrepareError(Exception):
    """A step couldn't finish. The message says which chapter, and why."""


def before_a_long_wait(session: Session) -> None:
    """End the transaction before waiting on something slow: a call to Claude, loading the
    meaning model, or a question for the person running the command.

    Neon ends a connection that sits idle inside a transaction for 5 minutes
    (idle_in_transaction_session_timeout), and one of these waits can take longer. Objects
    read so far expire, so read what the wait needs into plain values first.
    """
    session.commit()


def passages_left(session: Session, book: Book) -> int:
    """1 if the book still has to be cut into passages, else 0."""
    has_any = session.scalar(
        select(func.count()).select_from(Passage).where(Passage.book_id == book.id)
    )
    return 0 if has_any else 1


def embeddings_left(session: Session, book: Book) -> int:
    return session.scalar(
        select(func.count())
        .select_from(Passage)
        .where(Passage.book_id == book.id, Passage.embedding.is_(None))
    )


def chapters_without(session: Session, book: Book, table) -> list[Chapter]:
    """The book's chapters that have no row in this table (ChapterSummary or LoreChapter)."""
    done = select(table.chapter).where(table.book_id == book.id)
    return session.scalars(
        select(Chapter)
        .where(Chapter.book_id == book.id, Chapter.position.not_in(done))
        .order_by(Chapter.position)
    ).all()


def work_left(session: Session, book: Book) -> dict[str, int]:
    """How much each step still has to do: {"passages": 0 or 1, "embeddings": …, …}."""
    return {
        "passages": passages_left(session, book),
        "embeddings": embeddings_left(session, book),
        "summaries": len(chapters_without(session, book, ChapterSummary)),
        "lore": len(chapters_without(session, book, LoreChapter)),
    }


def estimate(session: Session, book: Book, steps: list[str], model: str) -> float:
    """Roughly what the paid steps still to do will cost, in dollars."""
    input_price, output_price = prices_of(model)
    total = 0.0
    for step, table, extra in (
        ("summaries", ChapterSummary, SUMMARY_EXTRA),
        ("lore", LoreChapter, LORE_EXTRA),
    ):
        if step not in steps:
            continue
        for chapter in chapters_without(session, book, table):
            input_tokens = chapter.word_count * TOKENS_PER_WORD + extra["input"]
            total += (
                input_tokens * input_price + extra["output"] * output_price
            ) / 1_000_000
    return total


def is_prepared(session: Session, book: Book) -> bool:
    return book.chapter_count > 0 and not any(work_left(session, book).values())


def make_embeddings(
    session: Session, book: Book, embeddings: Embeddings, say: Callable[[str], None]
) -> None:
    """Give every passage without one its meaning vector, BATCH at a time."""
    while True:
        batch = session.execute(
            select(Passage.id, Passage.text)
            .where(Passage.book_id == book.id, Passage.embedding.is_(None))
            .order_by(Passage.id)
            .limit(BATCH)
        ).all()
        if not batch:
            return
        vectors = embeddings.embed_documents([text for _, text in batch])
        session.execute(
            update(Passage),
            [
                {"id": id, "embedding": vector}
                for (id, _), vector in zip(batch, vectors, strict=True)
            ],
        )
        session.commit()
        say(f"  {embeddings_left(session, book)} passages to go")


def make_summaries(
    session: Session, book: Book, llm: BaseChatModel, say: Callable[[str], None]
) -> float:
    """Summarise each chapter that has no summary yet. Returns what it cost."""
    cost = 0.0
    book_id, title, author = book.id, book.title, book.author
    for chapter in chapters_without(session, book, ChapterSummary):
        position, name = chapter.position, chapter_name(chapter)
        paragraphs = paragraph_texts(chapter.html)
        before_a_long_wait(session)
        reply = summarise(llm, title, author, position, name, paragraphs)
        notes, raw = reply["parsed"], reply["raw"]
        model = raw.response_metadata.get("model_name", "?")
        # Written down at once: the call is paid for even if its reply can't be used.
        record(session, "summary", model, book_id=book_id, message=raw)
        session.commit()
        cost += cost_of(model, tokens_of(raw))
        if notes is None:
            raise PrepareError(
                f"Claude's summary of chapter {position} couldn't be read"
                f" (it stopped because: {why_it_stopped(raw)})."
            )
        session.add(
            ChapterSummary(
                book_id=book_id,
                chapter=position,
                summary=notes.summary,
                one_line=notes.one_line,
                events=notes.events,
                model=model,
            )
        )
        session.commit()
        say(f"  chapter {position}: {notes.one_line}  (${cost:.2f} so far)")
    return cost


def make_lore(
    session: Session, book: Book, llm: BaseChatModel, say: Callable[[str], None]
) -> float:
    """Read each chapter not read yet for the lore map, in order. Returns what it cost."""
    cost = 0.0
    book_id, title, author = book.id, book.title, book.author
    for chapter in chapters_without(session, book, LoreChapter):
        position = chapter.position
        paragraphs = paragraph_texts(chapter.html)
        cast = cast_list(session, book_id)
        before_a_long_wait(session)
        reply = read_chapter_lore(llm, title, author, cast, paragraphs)
        found, raw = reply["parsed"], reply["raw"]
        model = raw.response_metadata.get("model_name", "?")
        # Written down at once: the call is paid for even if its reply can't be used.
        record(session, "lore", model, book_id=book_id, message=raw)
        session.commit()
        cost += cost_of(model, tokens_of(raw))
        if found is None:
            raise PrepareError(
                f"Claude's lore for chapter {position} couldn't be read"
                f" (it stopped because: {why_it_stopped(raw)})."
            )
        done = save_chapter_lore(session, book_id, position, paragraphs, found, model)
        say(
            f"  chapter {position}: {done.saved} saved, {len(done.dropped)}"
            f" dropped  (${cost:.2f} so far)"
        )
    return cost


def prepare(
    session: Session,
    book: Book,
    steps: list[str],
    embeddings: Callable[[], Embeddings],
    llm: Callable[[Job], BaseChatModel],
    say: Callable[[str], None] = print,
) -> float:
    """Run these steps for the book. Returns what the Claude calls cost, in dollars.

    embeddings() and llm(job) are only called when a step needs them, so the free steps
    work without an API key.
    """
    book.ai_status = "preparing"
    session.commit()
    cost = 0.0
    try:
        if "passages" in steps and passages_left(session, book):
            say(f"Passages: {save_passages(session, book.id)} made.")
        if "embeddings" in steps and embeddings_left(session, book):
            say(f"Embeddings: {embeddings_left(session, book)} passages.")
            # The first time, loading the meaning model means downloading it.
            before_a_long_wait(session)
            make_embeddings(session, book, embeddings(), say)
        if "summaries" in steps and chapters_without(session, book, ChapterSummary):
            say("Summaries:")
            cost += make_summaries(session, book, llm("summary"), say)
        if "lore" in steps and chapters_without(session, book, LoreChapter):
            say("Lore:")
            cost += make_lore(session, book, llm("lore"), say)
    except BaseException:
        session.rollback()
        book.ai_status = "failed"
        session.commit()
        raise
    if is_prepared(session, book):
        book.ai_status = "ready"
        book.ai_prepared_at = func.now()
    else:
        book.ai_status = "none"
    session.commit()
    return cost
