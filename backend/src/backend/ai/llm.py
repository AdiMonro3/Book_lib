"""The chat model the reading companion uses, and what its calls cost.

This is the only file that knows the model is Claude. The rest of the code asks for a model
by its job, chat_model("answer"), and gets back a LangChain BaseChatModel. It reads replies
only through LangChain's shared fields (.text, .usage_metadata, why_it_stopped()), which are
the same for every model. That's why the tests can put a fake in its place.
"""

from functools import cache
from typing import Literal

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langchain_core.runnables import Runnable
from pydantic import BaseModel

from backend.config import settings

# What a call is for. The rest of the code says which job, never how the model is tuned.
Job = Literal["answer", "summary", "lore"]

# How hard Claude thinks for each job ("effort"): answers and summaries quickly and cheaply,
# the lore more carefully, because it has to find everyone and quote the text exactly.
EFFORT: dict[Job, str] = {"answer": "low", "summary": "low", "lore": "medium"}

# Turns on "fallbacks": if Claude's safety checks decline a request, the API runs it
# again on another model, inside the same call, instead of handing back a refusal.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

# Dollars per million tokens, (input, output), from Anthropic's price list.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}


class CompanionOff(Exception):
    """No chat model is set up (for Claude: there's no ANTHROPIC_API_KEY in .env)."""


@cache
def chat_model(job: Job = "answer") -> BaseChatModel:
    """The chat model for this job. Made the first time each job asks, then reused."""
    if settings.anthropic_api_key is None:
        raise CompanionOff(
            "Add an ANTHROPIC_API_KEY line to backend/.env to switch on the companion."
        )
    return ChatAnthropic(
        model=settings.ai_model,
        api_key=settings.anthropic_api_key,
        max_tokens=16000,
        output_config={"effort": EFFORT[job]},
        betas=[FALLBACK_BETA],
        model_kwargs={"fallbacks": "default"},
    )


def structured(model: BaseChatModel, schema: type[BaseModel]) -> Runnable:
    """The model, made to answer in the shape of schema. Its result is {"parsed": the answer
    as a schema object, or None if it didn't fit; "raw": the reply, for its tokens; …}.

    json_schema: the model's own structured outputs. (LangChain's default instead forces a
    tool call, which Opus 5.5 refuses.)
    """
    return model.with_structured_output(schema, method="json_schema", include_raw=True)


def why_it_stopped(reply: BaseMessage) -> str:
    """Why a reply ended, in LangChain's words, the same for every model: "stop" (it
    finished), "length" (it ran out of room), "refusal" (it declined)…"""
    return reply.response_metadata.get("normalized_finish_reason", "unknown")


def was_refused(reply: BaseMessage) -> bool:
    return why_it_stopped(reply) == "refusal"


def error_message(error: Exception) -> str:
    """What went wrong talking to the model, in a sentence: the API's own message when it
    sent one ("Your credit balance is too low…"), or else the error itself."""
    body = getattr(error, "body", None)
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        message = body["error"].get("message")
        if message:
            return message
    return str(error) or type(error).__name__


def prices_of(model: str) -> tuple[float, float]:
    """(input, output) dollars per million tokens. A model not in the list is priced like
    Opus, so estimates come out too high rather than too low."""
    return PRICES.get(model, PRICES["claude-opus-5-5"])


def cost_of(model: str, usage: dict) -> float:
    """Roughly what one call cost, in dollars, from the tokens it used."""
    input_price, output_price = prices_of(model)
    return (
        usage["input_tokens"] * input_price + usage["output_tokens"] * output_price
    ) / 1_000_000
