"""Stand-ins for Claude and the meaning model, so the tests make no network calls and cost
nothing."""

import re
import time
import zlib
from math import sqrt
from typing import Any

from epub_maker import chapter, make_book
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, Field

from backend.ai.prepare import STEPS, prepare
from backend.models import Book

# The tokens every fake reply says it used.
USAGE = {"input_tokens": 1000, "output_tokens": 100, "total_tokens": 1100}


class WordEmbeddings(Embeddings):
    """The meaning model's stand-in: texts that share words get similar vectors."""

    def vector(self, text: str) -> list[float]:
        numbers = [0.0] * 384
        # Never all zeros: a vector of zeros has no direction to compare.
        numbers[0] = 0.01
        for word in re.findall(r"[a-z]+", text.lower()):
            numbers[1 + zlib.crc32(word.encode()) % 383] += 1
        length = sqrt(sum(n * n for n in numbers))
        return [n / length for n in numbers]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self.vector(text)


class FakeClaude(BaseChatModel):
    """Claude's stand-in. It answers with `replies` in turn, and keeps every prompt it got.

    A reply is the answer's text; or, for structured output, the object to send back (or a
    function that makes one from the prompt's text). refuse=True stops with a refusal, and
    error=SomeError(...) raises it instead of answering. wait=seconds makes each answer
    take that long, like a real call.
    """

    replies: list[Any] = Field(default_factory=list)
    refuse: bool = False
    # An error to raise instead of answering, like the API's when there's no credit.
    error: Exception | None = None
    wait: float = 0.0
    prompts: list[str] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "fake-claude"

    def next_reply(
        self, messages: list[BaseMessage], default: Any = "An answer."
    ) -> Any:
        prompt = "\n\n".join(str(message.content) for message in messages)
        self.prompts.append(prompt)
        time.sleep(self.wait)
        reply = self.replies.pop(0) if self.replies else default
        return reply(prompt) if callable(reply) else reply

    def ending(self) -> dict:
        # Like LangChain's own: the model's words (stop_reason), and the shared ones.
        return {
            "model_name": "fake-claude",
            "stop_reason": "refusal" if self.refuse else "end_turn",
            "normalized_finish_reason": "refusal" if self.refuse else "stop",
        }

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        text = "" if self.refuse else self.next_reply(messages)
        message = AIMessage(
            content=text, usage_metadata=USAGE, response_metadata=self.ending()
        )
        return ChatResult(generations=[ChatGeneration(message=message)])

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        if self.error:
            raise self.error
        text = "" if self.refuse else self.next_reply(messages)
        for word in re.findall(r"\S+\s*", text):
            yield ChatGenerationChunk(message=AIMessageChunk(content=word))
        yield ChatGenerationChunk(
            message=AIMessageChunk(
                content="", usage_metadata=USAGE, response_metadata=self.ending()
            )
        )

    def with_structured_output(self, schema, **kwargs) -> RunnableLambda:
        """Like ChatAnthropic's, with include_raw=True: {"raw", "parsed", "parsing_error"}."""

        def answer(prompt) -> dict:
            reply = self.next_reply(
                prompt.to_messages(), lambda text: default_for(schema, text)
            )
            raw = AIMessage(
                content="", usage_metadata=USAGE, response_metadata=self.ending()
            )
            return {
                "raw": raw,
                "parsed": None if self.refuse else reply,
                "parsing_error": None,
            }

        return RunnableLambda(answer)

    def seen(self) -> str:
        """Every prompt it was sent, as one text."""
        return "\n\n".join(self.prompts)


def default_for(schema: type[BaseModel], prompt: str) -> BaseModel:
    """What the fake sends back when no reply was given: a chapter summary that says which
    chapter it's of (SUMMARY-OF-CHAPTER-2), or no lore at all."""
    if schema.__name__ == "ChapterNotes":
        number = re.search(r"Chapter (\d+) \(", prompt)[1]
        return schema(
            summary=f"SUMMARY-OF-CHAPTER-{number}",
            one_line=f"LINE-OF-CHAPTER-{number}",
            events=[],
        )
    return schema(new_entities=[], aliases=[], facts=[], links=[])


def prepare_with_fakes(session, book_id: str, claude: FakeClaude, steps=STEPS) -> None:
    """Prepare a published book for the companion, with the fakes in place of the models."""
    book = session.get(Book, book_id)
    prepare(
        session,
        book,
        list(steps),
        WordEmbeddings,
        lambda job: claude,
        lambda _: None,
    )


# About 60 words, so a passage holds about four of these paragraphs.
FILLER = (
    "The gardener walked slowly past the old stone wall while the birds sang in the "
    "orchard, and the wind moved through the long grass beside the pond. Nobody in the "
    "house had seen him since morning, but the dogs followed him everywhere he went, "
    "and the cook left bread and cheese for him on the kitchen step."
)


def marker_book(chapters: int = 3, paragraphs: int = 6, extra: str = "") -> bytes:
    """An EPUB whose every paragraph says where it is: "Marker c2p3." is chapter 2,
    paragraph 3. Any marker in what Claude was sent shows exactly what it saw.

    extra: XHTML added to the very first paragraph."""
    pages = {}
    toc = []
    for number in range(1, chapters + 1):
        texts = [f"Marker c{number}p{p}. {FILLER}" for p in range(paragraphs)]
        if number == 1:
            texts[0] += f" {extra}"
        pages[f"chapter-{number}.xhtml"] = chapter(str(number), None, *texts)
        toc.append((f"text/chapter-{number}.xhtml", f"Chapter {number}"))
    return make_book(pages, toc)


def markers(text: str) -> set[tuple[int, int]]:
    """The places of the markers in a text: {(2, 3), ...}."""
    return {(int(c), int(p)) for c, p in re.findall(r"\bc(\d+)p(\d+)\b", text)}
