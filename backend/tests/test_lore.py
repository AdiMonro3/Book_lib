"""The lore map: only the people, names, facts and links the reader has reached, and only
what the text backs up."""

import uuid

import pytest
from epub_maker import chapter, make_book
from fakes import FakeClaude, prepare_with_fakes
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_companion import ASK, claude  # noqa: F401 (claude is a fixture)
from test_reading import ALICE, give_text, join

from backend.ai.evidence import name_is_in, quote_is_in
from backend.ai.lore import ChapterLore, NewAlias, NewEntity, NewFact, NewLink, slug
from backend.main import app
from backend.models import LoreChapter

pytestmark = pytest.mark.usefixtures("books_back_as_they_were")

LORE = f"/api/books/{ALICE}/lore"

GARDEN = [
    [
        "Mary Lennox arrived at the manor on a grey afternoon.",
        "The housekeeper, Mrs. Medlock, led her up the long stairs.",
        "In the night Mary heard someone crying far away.",
    ],
    [
        "Mary found a robin in the walled garden.",
        "The crying came from a boy called Colin.",
        "Colin was the master’s son, and he called Mary his cousin.",
    ],
]

CHAPTER_1 = ChapterLore(
    new_entities=[
        NewEntity(
            key="mary",
            name="Mary Lennox",
            kind="person",
            paragraph=0,
            quote="Mary Lennox arrived at the manor",
        ),
        NewEntity(
            key="medlock",
            name="Mrs. Medlock",
            kind="person",
            paragraph=1,
            quote="The housekeeper, Mrs. Medlock",
        ),
        NewEntity(
            key="manor",
            name="the manor",
            kind="place",
            paragraph=0,
            quote="arrived at the manor on a grey afternoon",
        ),
        # Its quote isn't in the text: dropped.
        NewEntity(
            key="ghost",
            name="the Ghost",
            kind="person",
            paragraph=2,
            quote="the ghost wailed in the hall",
        ),
    ],
    aliases=[],
    facts=[
        NewFact(
            key="medlock",
            fact="Is the housekeeper.",
            paragraph=1,
            quote="The housekeeper, Mrs. Medlock",
        ),
        NewFact(
            key="mary",
            fact="Hears crying at night.",
            paragraph=2,
            quote="Mary heard someone crying",
        ),
        # Made up: dropped.
        NewFact(
            key="mary", fact="Is a princess.", paragraph=0, quote="Mary was a princess"
        ),
    ],
    links=[
        NewLink(
            source="medlock",
            target="manor",
            label="works at",
            kind="relation",
            paragraph=1,
            quote="led her up the long stairs",
        ),
    ],
)

CHAPTER_2 = ChapterLore(
    new_entities=[
        NewEntity(
            key="colin",
            name="Colin",
            kind="person",
            paragraph=1,
            quote="a boy called Colin",
        ),
    ],
    aliases=[
        NewAlias(
            key="colin",
            alias="the master’s son",
            paragraph=2,
            quote="Colin was the master's son",
        ),
    ],
    facts=[
        NewFact(
            key="colin",
            fact="Was the one crying.",
            paragraph=1,
            quote="The crying came from a boy",
        ),
        # Before Colin first appears (¶1): dropped.
        NewFact(
            key="colin",
            fact="Lives in the garden.",
            paragraph=0,
            quote="the walled garden",
        ),
    ],
    links=[
        NewLink(
            source="colin",
            target="mary-lennox",
            label="is the cousin of",
            kind="relation",
            paragraph=2,
            quote="called Mary his cousin",
        ),
        # Joins someone that doesn't exist: dropped.
        NewLink(
            source="colin",
            target="nobody",
            label="friend of",
            kind="relation",
            paragraph=2,
            quote="called Mary his cousin",
        ),
    ],
)


def garden_book() -> bytes:
    pages = {}
    toc = []
    for number, texts in enumerate(GARDEN, start=1):
        pages[f"chapter-{number}.xhtml"] = chapter(str(number), None, *texts)
        toc.append((f"text/chapter-{number}.xhtml", f"Chapter {number}"))
    return make_book(pages, toc)


@pytest.fixture
def garden(db_session, tmp_path) -> FakeClaude:
    """Alice's text is the garden story, prepared with CHAPTER_1 and CHAPTER_2 as its lore.
    Returns the fake that prepared it."""
    give_text(db_session, tmp_path, ALICE, garden_book())
    fake = FakeClaude()
    prepare_with_fakes(
        db_session, ALICE, fake, steps=["passages", "embeddings", "summaries"]
    )
    fake.replies = [CHAPTER_1, CHAPTER_2]
    prepare_with_fakes(db_session, ALICE, fake, steps=["lore"])
    return fake


@pytest.fixture
def reader() -> TestClient:
    return join(f"lore.{uuid.uuid4().hex[:8]}@example.com")


def lore_at(reader, chapter: int, paragraph: int) -> dict:
    response = reader.get(LORE, params={"chapter": chapter, "paragraph": paragraph})
    assert response.status_code == 200
    return response.json()


def keys(lore: dict) -> list[str]:
    return [entry["key"] for entry in lore["entries"]]


# ---- Checking the evidence ----


def test_a_quote_must_really_be_there():
    paragraph = "“Don’t go,” said the Hatter﻿—and poured the tea."
    assert quote_is_in("Don't go, said the Hatter", paragraph)
    assert quote_is_in("Don’t go … poured the tea", paragraph)
    assert not quote_is_in("poured the tea … Don’t go", paragraph)
    assert not quote_is_in("said the March Hare", paragraph)
    # One word shows too little.
    assert not quote_is_in("Hatter", paragraph)
    # Whole words only.
    assert not quote_is_in("the Hat", paragraph)


def test_a_name_must_be_used():
    assert name_is_in("the Hatter", "said the Hatter")
    assert name_is_in("The Hatter", "Hatter came in")
    assert not name_is_in("the Queen", "said the Hatter")


def test_keys_come_from_the_first_name():
    assert slug("The White Rabbit") == "the-white-rabbit"
    assert slug("Mrs. Medlock") == "mrs-medlock"
    assert slug("Zoë") == "zoe"


# ---- What gets saved ----


@pytest.mark.usefixtures("garden")
def test_what_the_text_doesnt_back_up_is_dropped(db_session):
    found = {
        row.chapter: row
        for row in db_session.scalars(
            select(LoreChapter).where(LoreChapter.book_id == ALICE)
        )
    }
    # Chapter 1: three entities, two facts and a link; the ghost and the princess dropped.
    assert found[1].saved == 6
    assert sorted(item["why"] for item in found[1].dropped) == [
        "the quote isn't in that paragraph",
        "the quote isn't in that paragraph",
    ]
    # Chapter 2: Colin, his other name, a fact and a link; the rest dropped.
    assert found[2].saved == 4
    assert sorted(item["why"] for item in found[2].dropped) == [
        "it doesn't join two entries known at that point",
        "it's about nobody known at that point",
    ]


def test_the_cast_so_far_goes_with_each_chapter(garden):
    # The second lore call (chapter 2) was told about everyone found in chapter 1.
    lore_prompts = garden.prompts[-2:]
    assert "mary-lennox | Mary Lennox | person" not in lore_prompts[0]
    assert "mary-lennox | Mary Lennox | person" in lore_prompts[1]
    assert "[1] The crying came from a boy called Colin." in lore_prompts[1]


# ---- The map and the cards ----


@pytest.mark.usefixtures("garden")
def test_the_map_grows_as_you_read(reader):
    assert keys(lore_at(reader, 1, -1)) == []
    assert keys(lore_at(reader, 1, 0)) == ["mary-lennox", "the-manor"]
    at_end_of_1 = lore_at(reader, 1, 2)
    assert keys(at_end_of_1) == ["mary-lennox", "the-manor", "mrs-medlock"]
    assert at_end_of_1["links"] == [
        {
            "source": "mrs-medlock",
            "target": "the-manor",
            "label": "works at",
            "kind": "relation",
            "chapter": 1,
        }
    ]
    # Colin first appears in chapter 2, paragraph 1.
    assert "colin" not in keys(lore_at(reader, 2, 0))
    at_colin = lore_at(reader, 2, 1)
    assert "colin" in keys(at_colin)
    colin = at_colin["entries"][-1]
    assert colin == {
        "key": "colin",
        "name": "Colin",
        "kind": "person",
        "aliases": [],
        "facts": 1,
        "firstChapter": 2,
    }
    # His other name and his link to Mary come in paragraph 2.
    assert len(at_colin["links"]) == 1
    at_end = lore_at(reader, 2, 2)
    assert at_end["entries"][-1]["aliases"] == ["the master’s son"]
    assert len(at_end["links"]) == 2


@pytest.mark.usefixtures("garden")
def test_a_card_says_what_you_know(reader):
    card = reader.get(f"{LORE}/colin", params={"chapter": 2, "paragraph": 2}).json()
    assert card["name"] == "Colin"
    assert card["aliases"] == ["the master’s son"]
    assert card["facts"] == [
        {"text": "Was the one crying.", "chapter": 2, "paragraph": 1}
    ]
    assert card["links"] == [
        {
            "key": "mary-lennox",
            "name": "Mary Lennox",
            "label": "is the cousin of",
            "kind": "relation",
            "direction": "out",
            "chapter": 2,
        }
    ]
    mary = reader.get(
        f"{LORE}/mary-lennox", params={"chapter": 2, "paragraph": 2}
    ).json()
    assert mary["links"][0]["direction"] == "in"
    assert [fact["text"] for fact in mary["facts"]] == ["Hears crying at night."]


@pytest.mark.usefixtures("garden")
def test_someone_you_havent_met_is_not_found(reader):
    early = reader.get(f"{LORE}/colin", params={"chapter": 2, "paragraph": 0})
    missing = reader.get(f"{LORE}/nobody", params={"chapter": 2, "paragraph": 2})
    # The same answer, so it gives nothing away.
    assert early.status_code == missing.status_code == 404
    assert early.json() == missing.json()


def test_the_lore_needs_a_login_and_a_ready_book(db_session, tmp_path, reader):
    params = {"chapter": 1, "paragraph": 0}
    assert TestClient(app).get(LORE, params=params).status_code == 401
    give_text(db_session, tmp_path, ALICE, garden_book())
    assert reader.get(LORE, params=params).status_code == 409


# ---- Lore in answers ----


@pytest.mark.usefixtures("garden")
def test_answers_get_notes_on_who_the_question_names(claude, reader):  # noqa: F811
    reader.post(ASK, json={"question": "Who is Colin?", "chapter": 2, "paragraph": 2})
    assert (
        "Colin (person; also called the master’s son): Was the one crying."
        in claude.prompts[-1]
    )
    # Before Colin first appears, there's nothing to say about him.
    reader.post(ASK, json={"question": "Who is Colin?", "chapter": 2, "paragraph": 0})
    assert "Colin (person" not in claude.prompts[-1]
    # One word of a name is enough: "Medlock".
    reader.post(
        ASK, json={"question": "What does Medlock do?", "chapter": 1, "paragraph": 2}
    )
    assert "Mrs. Medlock (person): Is the housekeeper." in claude.prompts[-1]
