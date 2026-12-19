"""The reading companion: ask the book a question, or ask "Where was I?".

Both answers stream back as server-sent events (text/event-stream), a few words at a time:

    event: sources                 (ask only) the passages the answer may cite, numbered from 1
    data: {"sources": [{"n": 1, "chapter": 3, "firstParagraph": 10, ...}]}

    event: text                    the next few words of the answer
    data: {"text": "The White Rabbit is "}

    event: done                    the answer is complete
    data: {"cached": false}

    event: error                   it stopped: the message says why, for the reader
    data: {"message": "The companion can't answer that."}
"""

import json
import logging
from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import Runnable
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session

from backend.ai import answer, recap
from backend.ai.embeddings import get_embeddings
from backend.ai.llm import CompanionOff, chat_model, error_message, was_refused
from backend.ai.lore import lore_notes
from backend.ai.search import PassageRetriever, page_before
from backend.ai.usage import record, tokens_of, used_today
from backend.config import settings
from backend.db import SessionDep
from backend.models import AiRecap, AiRequest, Book, Chapter
from backend.reading import chapter_name
from backend.routers.books import BookId, find_book
from backend.schemas import AskIn, CompanionPlace, ErrorMessage
from backend.security import CurrentUser

router = APIRouter(prefix="/api/books", tags=["companion"])
log = logging.getLogger(__name__)

NOT_SET_UP = "The reading companion isn't set up on this server."
NOT_READY = "The reading companion isn't ready for this book yet."
REFUSED = "The companion can't answer that."
FAILED = "The companion couldn't answer: {}"

# Sent with every stream: don't keep it, and don't hold it back (some proxies buffer).
STREAM_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}

ERRORS = {
    401: {"model": ErrorMessage, "description": "Not logged in"},
    404: {"model": ErrorMessage, "description": "No book has this id"},
    409: {
        "model": ErrorMessage,
        "description": "The companion isn't ready for this book",
    },
    429: {"model": ErrorMessage, "description": "The reader's daily limit is used up"},
    503: {"model": ErrorMessage, "description": "No ANTHROPIC_API_KEY on this server"},
}
STREAM = {200: {"content": {"text/event-stream": {}}, "description": "The answer"}}


def companion_llm() -> BaseChatModel:
    """The chat model for answers and recaps. A dependency, so tests can put a fake in its
    place."""
    try:
        return chat_model("answer")
    except CompanionOff:
        raise HTTPException(status_code=503, detail=NOT_SET_UP) from None


CompanionLLM = Annotated[BaseChatModel, Depends(companion_llm)]
BookEmbeddings = Annotated[Embeddings, Depends(get_embeddings)]


def ready_book(session: Session, book_id: str) -> Book:
    """The book, if the companion has been prepared for it: 404 or 409 if not."""
    book = find_book(session, book_id)
    if book.ai_status != "ready":
        raise HTTPException(status_code=409, detail=NOT_READY)
    return book


def inside(book: Book, place: CompanionPlace) -> tuple[int, int]:
    """The place, kept inside the book: a chapter past the end means the whole book."""
    if place.chapter > book.chapter_count:
        return book.chapter_count, 100_000
    return place.chapter, place.paragraph


def check_limit(session: Session, user_id: int) -> None:
    used = used_today(session, user_id)
    if used >= settings.ai_daily_limit:
        raise HTTPException(
            status_code=429,
            detail=f"You've asked the companion {used} times today, the most for one day."
            " It can answer again tomorrow.",
        )


def event(name: str, data: dict) -> str:
    """One server-sent event."""
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


def stream_answer(
    chain: Runnable,
    inputs: dict,
    engine: Engine,
    request_id: int,
    when_done: Callable[[Session, str], None] | None = None,
) -> Iterator[str]:
    """Stream Claude's answer as "text" events, then "done" (or "error").

    This runs after the endpoint has returned, so it opens its own session (on the same
    database) to write down the tokens, and anything when_done saves.
    """
    reply = None
    try:
        for chunk in chain.stream(inputs):
            reply = chunk if reply is None else reply + chunk
            if chunk.text:
                yield event("text", {"text": chunk.text})
    except Exception as error:
        log.exception("The companion's answer failed")
        # The model's own words: "Your credit balance is too low…", "Overloaded"…
        yield event("error", {"message": FAILED.format(error_message(error))})
        return
    with Session(engine) as session:
        session.execute(
            update(AiRequest)
            .where(AiRequest.id == request_id)
            .values(**tokens_of(reply))
        )
        session.commit()
        if reply is None or was_refused(reply):
            yield event("error", {"message": REFUSED})
            return
        if when_done:
            when_done(session, reply.text)
    yield event("done", {"cached": False})


@router.post(
    "/{book_id}/ask",
    response_class=StreamingResponse,
    responses={**STREAM, **ERRORS},
)
def ask(
    book_id: BookId,
    body: AskIn,
    user: CurrentUser,
    session: SessionDep,
    llm: CompanionLLM,
    embeddings: BookEmbeddings,
) -> StreamingResponse:
    """Ask about the book. The answer uses only what the reader has read: the passages
    that best match the question up to their place, and the page they're on.

    Streams `sources` (the numbered passages), then `text` events, then `done`. The answer
    cites passages like [2]: `sources` says which chapter and paragraphs each number is.
    Each question counts toward the reader's daily limit."""
    book = ready_book(session, book_id)
    chapter, paragraph = inside(book, body)
    check_limit(session, user.id)

    found = PassageRetriever(
        session=session,
        embeddings=embeddings,
        book_id=book.id,
        chapter=chapter,
        paragraph=paragraph,
    ).invoke(body.question)
    names = {
        row.position: chapter_name(row)
        for row in session.scalars(select(Chapter).where(Chapter.book_id == book.id))
    }
    sources = [
        {
            "n": number,
            "chapter": d.metadata["chapter"],
            "firstParagraph": d.metadata["first_paragraph"],
            "lastParagraph": d.metadata["last_paragraph"],
            "chapterName": names.get(d.metadata["chapter"], ""),
        }
        for number, d in enumerate(found, start=1)
    ]
    inputs = answer.answer_inputs(
        book.title,
        book.author,
        chapter,
        body.question,
        found,
        page_before(session, book.id, chapter, paragraph),
        lore_notes(session, book.id, chapter, paragraph, body.question),
    )
    # Plain values from here on: the stream runs after this function has returned.
    request_id = record(session, "ask", settings.ai_model, book.id, user.id).id
    engine = session.get_bind()

    def events() -> Iterator[str]:
        yield event("sources", {"sources": sources})
        yield from stream_answer(answer.PROMPT | llm, inputs, engine, request_id)

    return StreamingResponse(
        events(), media_type="text/event-stream", headers=STREAM_HEADERS
    )


@router.post(
    "/{book_id}/recap",
    response_class=StreamingResponse,
    responses={**STREAM, **ERRORS},
)
def where_was_i(
    book_id: BookId,
    body: CompanionPlace,
    user: CurrentUser,
    session: SessionDep,
    llm: CompanionLLM,
) -> StreamingResponse:
    """ "Where was I?": a short recap of the story up to the reader's place, ending with
    "You stopped at: …".

    Streams `text` events, then `done`. A recap already written for this exact place is
    sent again at once (`done` says `"cached": true`), and doesn't count toward the limit."""
    book = ready_book(session, book_id)
    chapter, paragraph = inside(book, body)

    cached = session.get(AiRecap, (book.id, chapter, paragraph, settings.ai_model))
    if cached:
        again = [event("text", {"text": cached.text}), event("done", {"cached": True})]
        return StreamingResponse(
            iter(again), media_type="text/event-stream", headers=STREAM_HEADERS
        )

    check_limit(session, user.id)
    inputs = recap.recap_inputs(
        session, book.title, book.author, book.id, chapter, paragraph
    )
    # Plain values from here on: the stream runs after this function has returned.
    book_key = book.id
    request_id = record(session, "recap", settings.ai_model, book_key, user.id).id

    def keep(new_session: Session, text: str) -> None:
        new_session.merge(
            AiRecap(
                book_id=book_key,
                chapter=chapter,
                paragraph=paragraph,
                model=settings.ai_model,
                text=text,
            )
        )
        new_session.commit()

    return StreamingResponse(
        stream_answer(
            recap.PROMPT | llm, inputs, session.get_bind(), request_id, when_done=keep
        ),
        media_type="text/event-stream",
        headers=STREAM_HEADERS,
    )
