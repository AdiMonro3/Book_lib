"""The lore map: a book's people, places, groups and things, as far as the reader has read.

Nothing comes from Claude here (that was done when the book was prepared), so these cost
nothing and have no daily limit. Everything is filtered at the reader's place: someone they
haven't met yet doesn't exist, and their later names and facts don't either.
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query
from sqlalchemy import select

from backend.ai.lore import (
    aliases_of,
    fact_counts,
    known_entities,
    known_facts,
    known_links,
    met,
)
from backend.db import SessionDep
from backend.models import LoreEntity
from backend.routers.books import BookId
from backend.routers.companion import ERRORS, ready_book
from backend.schemas import (
    LoreCard,
    LoreCardLink,
    LoreEntry,
    LoreFactRead,
    LoreLinkRead,
    LoreMap,
)
from backend.security import CurrentUser

router = APIRouter(prefix="/api/books", tags=["lore"])

PlaceChapter = Annotated[
    int, Query(ge=1, le=10_000, description="The reader's place: the chapter, 1 first.")
]
PlaceParagraph = Annotated[
    int,
    Query(
        ge=-1,
        le=100_000,
        description="The reader's place: the last paragraph they've seen to its end"
        " (0 is the first; -1 means none of this chapter yet).",
    ),
]

LORE_ERRORS = {code: ERRORS[code] for code in (401, 404, 409)}


@router.get("/{book_id}/lore", responses=LORE_ERRORS)
def lore_map(
    book_id: BookId,
    chapter: PlaceChapter,
    paragraph: PlaceParagraph,
    user: CurrentUser,
    session: SessionDep,
) -> LoreMap:
    """Everyone and everything the reader has met by their place, and the links between
    them that they know about. `facts` counts what they know about each one."""
    book = ready_book(session, book_id)
    entities = known_entities(session, book.id, chapter, paragraph)
    ids = [entity.id for entity in entities]
    names = aliases_of(session, ids, (chapter, paragraph))
    counts = fact_counts(session, ids, chapter, paragraph)
    keys = {entity.id: entity.key for entity in entities}
    return LoreMap(
        entries=[
            LoreEntry(
                key=entity.key,
                name=entity.name,
                kind=entity.kind,
                aliases=names[entity.id],
                facts=counts.get(entity.id, 0),
                first_chapter=entity.first_chapter,
            )
            for entity in entities
        ],
        links=[
            LoreLinkRead(
                source=keys[link.source_id],
                target=keys[link.target_id],
                label=link.label,
                kind=link.kind,
                chapter=link.chapter,
            )
            for link in known_links(session, book.id, chapter, paragraph)
            if link.source_id in keys and link.target_id in keys
        ],
    )


@router.get(
    "/{book_id}/lore/{key}",
    responses={
        **LORE_ERRORS,
        404: {"description": "No such book, or the reader hasn't met this one yet"},
    },
)
def lore_card(
    book_id: BookId,
    key: Annotated[
        str,
        Path(description="The entry's key from the map, like `white-rabbit`."),
    ],
    chapter: PlaceChapter,
    paragraph: PlaceParagraph,
    user: CurrentUser,
    session: SessionDep,
) -> LoreCard:
    """Everything the reader knows about one entry by their place: its other names, the
    facts in the order they learned them, and its links.

    An entry they haven't met yet is a 404, the same as one that doesn't exist, so the
    answer can't give it away."""
    book = ready_book(session, book_id)
    entity = session.scalar(
        select(LoreEntity)
        .where(LoreEntity.book_id == book.id, LoreEntity.key == key)
        .where(met(chapter, paragraph))
    )
    if entity is None:
        raise HTTPException(status_code=404, detail="Not found")

    known = {e.id: e for e in known_entities(session, book.id, chapter, paragraph)}
    links = []
    for link in known_links(session, book.id, chapter, paragraph):
        if entity.id not in (link.source_id, link.target_id):
            continue
        is_out = link.source_id == entity.id
        other = known.get(link.target_id if is_out else link.source_id)
        if other is None:
            continue
        links.append(
            LoreCardLink(
                key=other.key,
                name=other.name,
                label=link.label,
                kind=link.kind,
                direction="out" if is_out else "in",
                chapter=link.chapter,
            )
        )
    return LoreCard(
        key=entity.key,
        name=entity.name,
        kind=entity.kind,
        aliases=aliases_of(session, [entity.id], (chapter, paragraph))[entity.id],
        first_chapter=entity.first_chapter,
        first_paragraph=entity.first_paragraph,
        facts=[
            LoreFactRead(text=fact.text, chapter=fact.chapter, paragraph=fact.paragraph)
            for fact in known_facts(session, entity.id, chapter, paragraph)
        ],
        links=links,
    )
