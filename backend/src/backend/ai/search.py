"""Finding the passages that help answer a question, never past the reader's place.

Two searches, merged:
- KeywordRetriever: passages that use the question's words (PostgreSQL full-text search).
- MeaningRetriever: passages about the same thing, even in other words (pgvector).
- PassageRetriever runs both and merges them with Reciprocal Rank Fusion.
Every one of them filters with read_by(): the spoiler line.
"""

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.retrievers import BaseRetriever
from sqlalchemy import ColumnElement, func, select, tuple_
from sqlalchemy.orm import Session

from backend.models import Chapter, Passage
from backend.reading import paragraph_texts

# Reciprocal Rank Fusion: a passage gets 1 / (RRF_K + its place) from each list it's in.
# 60 is the usual number: it keeps one list's top result from outweighing everything else.
RRF_K = 60

# How many words of "the page you're on" Claude gets: the text just before the reader's place.
PAGE_WORDS = 600


def read_by(chapter: int, paragraph: int) -> ColumnElement[bool]:
    """The spoiler line: only passages the reader has read all of, up to this place."""
    return tuple_(Passage.chapter, Passage.last_paragraph) <= tuple_(chapter, paragraph)


def as_document(passage: Passage, **details) -> Document:
    """A passage as a LangChain Document: its text, and where it is in the book."""
    return Document(
        id=str(passage.id),
        page_content=passage.text,
        metadata={
            "id": passage.id,
            "chapter": passage.chapter,
            "first_paragraph": passage.first_paragraph,
            "last_paragraph": passage.last_paragraph,
            **details,
        },
    )


class KeywordRetriever(BaseRetriever):
    """Finds the passages that use the question's words, in one book, up to a place."""

    session: Session
    book_id: str
    # The reader's place: the last paragraph they have read.
    chapter: int
    paragraph: int
    # How many passages to find, at most.
    k: int = 20

    def _get_relevant_documents(
        self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> list[Document]:
        # "Who stole the tarts?" → 'stole' & 'tart': every word of the question.
        # Small words like "who" and "the" are left out, and each word is cut to its stem.
        all_words = func.websearch_to_tsquery("english", query)
        # "Who or stole or the or tarts?" → 'stole' | 'tart': any of them.
        any_word = func.websearch_to_tsquery("english", " or ".join(query.split()))

        has_all_words = Passage.search.bool_op("@@")(all_words)
        # Higher when the words come up more often, and closer together.
        rank = func.ts_rank_cd(Passage.search, any_word)

        rows = self.session.execute(
            select(Passage, has_all_words, rank)
            .where(Passage.book_id == self.book_id)
            .where(read_by(self.chapter, self.paragraph))
            .where(Passage.search.bool_op("@@")(any_word))
            # Passages with every word first; then the best ranked.
            .order_by(has_all_words.desc(), rank.desc(), Passage.id)
            .limit(self.k)
        )
        return [
            as_document(passage, all_words=has_all, rank=score)
            for passage, has_all, score in rows
        ]


class MeaningRetriever(BaseRetriever):
    """Finds the passages closest in meaning to the question, in one book, up to a place."""

    session: Session
    embeddings: Embeddings
    book_id: str
    chapter: int
    paragraph: int
    k: int = 20

    def _get_relevant_documents(
        self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> list[Document]:
        # 0 when they point the same way (the same meaning), up to 2 for opposites.
        distance = Passage.embedding.cosine_distance(self.embeddings.embed_query(query))
        # Every passage of the book is compared (a few hundred), so nothing is missed:
        # an index would be quicker on millions of rows, but could skip some before the line.
        rows = self.session.execute(
            select(Passage, distance)
            .where(Passage.book_id == self.book_id)
            .where(read_by(self.chapter, self.paragraph))
            .where(Passage.embedding.is_not(None))
            .order_by(distance, Passage.id)
            .limit(self.k)
        )
        return [as_document(passage, distance=away) for passage, away in rows]


def fuse(*results: list[Document]) -> list[Document]:
    """Reciprocal Rank Fusion: merge ranked lists into one, best first.

    A passage scores 1 / (RRF_K + place) in each list it's in, added up. So a passage near the
    top of both lists beats one at the top of only one.
    """
    scores: dict[str, float] = {}
    documents: dict[str, Document] = {}
    for ranked in results:
        for place, document in enumerate(ranked, start=1):
            scores[document.id] = scores.get(document.id, 0) + 1 / (RRF_K + place)
            documents.setdefault(document.id, document)
    best = sorted(scores, key=lambda key: scores[key], reverse=True)
    return [
        Document(
            id=key,
            page_content=documents[key].page_content,
            metadata={**documents[key].metadata, "score": scores[key]},
        )
        for key in best
    ]


class PassageRetriever(BaseRetriever):
    """The companion's search: keyword and meaning search together, the best k passages,
    in book order (so Claude reads them as the story goes)."""

    session: Session
    embeddings: Embeddings
    book_id: str
    chapter: int
    paragraph: int
    k: int = 8

    def _get_relevant_documents(
        self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> list[Document]:
        place = {
            "session": self.session,
            "book_id": self.book_id,
            "chapter": self.chapter,
            "paragraph": self.paragraph,
        }
        by_words = KeywordRetriever(**place).invoke(query)
        by_meaning = MeaningRetriever(**place, embeddings=self.embeddings).invoke(query)
        best = fuse(by_words, by_meaning)[: self.k]
        return sorted(
            best,
            key=lambda d: (d.metadata["chapter"], d.metadata["first_paragraph"]),
        )


def page_before(
    session: Session, book_id: str, chapter: int, paragraph: int, words=PAGE_WORDS
) -> str:
    """The last few hundred words the reader has read: the paragraphs just before their
    place (and the end of the chapter before, if they've only just started this one)."""
    kept: list[str] = []
    count = 0
    # This chapter up to the place, then the whole of the one before.
    for number, last in ((chapter, paragraph), (chapter - 1, None)):
        row = session.get(Chapter, (book_id, number))
        if row is None or count >= words:
            break
        texts = paragraph_texts(row.html)
        read = texts if last is None else texts[: last + 1]
        for text in reversed(read):
            if count >= words:
                break
            if text:
                kept.append(text)
                count += len(text.split())
    return "\n\n".join(reversed(kept))
