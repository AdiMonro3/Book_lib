"""The chat model: only ai/llm.py knows it's Claude, and every job gets its own settings."""

from pathlib import Path
from typing import ClassVar

import pytest
from langchain_core.messages import AIMessage
from pydantic import SecretStr

from backend.ai.llm import (
    EFFORT,
    CompanionOff,
    chat_model,
    error_message,
    was_refused,
    why_it_stopped,
)
from backend.config import settings

SOURCE = Path(__file__).parent.parent / "src" / "backend"

# Code that only the model's own file should contain: building Claude, or reading Claude's
# own words for things LangChain has a shared name for.
CLAUDE_ONLY = ["langchain_anthropic", "ChatAnthropic", "stop_reason", "output_config"]


@pytest.fixture
def with_a_key(monkeypatch):
    """A made-up key: enough to build the model (nothing is sent anywhere)."""
    monkeypatch.setattr(settings, "anthropic_api_key", SecretStr("test-key"))
    chat_model.cache_clear()
    yield
    chat_model.cache_clear()


def test_only_llm_py_knows_its_claude():
    found = [
        f"{path.relative_to(SOURCE)}: {word}"
        for path in SOURCE.rglob("*.py")
        if path.name != "llm.py"
        for word in CLAUDE_ONLY
        if word in path.read_text()
    ]
    assert found == []


@pytest.mark.usefixtures("with_a_key")
def test_each_job_gets_its_own_settings():
    assert chat_model("answer").output_config == {"effort": EFFORT["answer"]}
    assert chat_model("lore").output_config == {"effort": "medium"}
    # Made once per job, then reused.
    assert chat_model("lore") is chat_model("lore")


def test_no_key_no_model(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    chat_model.cache_clear()
    with pytest.raises(CompanionOff, match="ANTHROPIC_API_KEY"):
        chat_model("answer")
    chat_model.cache_clear()


def test_refusals_in_langchains_own_words():
    refused = AIMessage(
        content="", response_metadata={"normalized_finish_reason": "refusal"}
    )
    finished = AIMessage(
        content="Hi", response_metadata={"normalized_finish_reason": "stop"}
    )
    assert was_refused(refused)
    assert not was_refused(finished)
    assert why_it_stopped(finished) == "stop"
    assert why_it_stopped(AIMessage(content="")) == "unknown"


def test_error_messages_in_a_sentence():
    class FromTheAPI(Exception):
        body: ClassVar[dict] = {
            "type": "error",
            "error": {"type": "overloaded_error", "message": "Overloaded"},
        }

    assert error_message(FromTheAPI("Error code: 529")) == "Overloaded"
    assert error_message(ConnectionError("Connection error.")) == "Connection error."
    assert error_message(TimeoutError()) == "TimeoutError"
