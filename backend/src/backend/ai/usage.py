"""Every call to Claude is written down (ai_request): for each reader's daily limit, and to
see what the companion costs."""

from datetime import timedelta

from langchain_core.messages import BaseMessage
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.ai.llm import cost_of
from backend.models import AiRequest

# Readers' requests count toward their limit for this long.
LIMIT_WINDOW = timedelta(hours=24)

# The kinds a reader asks for, which count toward their limit.
READER_KINDS = ("ask", "recap")


def tokens_of(message: BaseMessage | None) -> dict:
    """{"input_tokens": …, "output_tokens": …} from a reply, or 0s if it doesn't say."""
    usage = getattr(message, "usage_metadata", None) or {}
    return {
        "input_tokens": usage.get("input_tokens", 0),
        "output_tokens": usage.get("output_tokens", 0),
    }


def record(
    session: Session,
    kind: str,
    model: str,
    book_id: str | None = None,
    user_id: int | None = None,
    message: BaseMessage | None = None,
) -> AiRequest:
    """Write one call down, with the tokens its reply used (if there is one yet)."""
    request = AiRequest(
        kind=kind, model=model, book_id=book_id, user_id=user_id, **tokens_of(message)
    )
    session.add(request)
    session.commit()
    return request


def used_today(session: Session, user_id: int) -> int:
    """How many answers and recaps this reader asked for in the last 24 hours."""
    return session.scalar(
        select(func.count())
        .select_from(AiRequest)
        .where(AiRequest.user_id == user_id)
        .where(AiRequest.kind.in_(READER_KINDS))
        .where(AiRequest.created_at > func.now() - LIMIT_WINDOW)
    )


def cost_report(session: Session) -> list[tuple[str, int, int, int, float]]:
    """Every kind of call so far: (kind, calls, input tokens, output tokens, dollars)."""
    rows = session.execute(
        select(
            AiRequest.kind,
            AiRequest.model,
            func.count(),
            func.sum(AiRequest.input_tokens),
            func.sum(AiRequest.output_tokens),
        )
        .group_by(AiRequest.kind, AiRequest.model)
        .order_by(AiRequest.kind)
    )
    report = []
    for kind, model, calls, input_tokens, output_tokens in rows:
        usage = {"input_tokens": input_tokens, "output_tokens": output_tokens}
        report.append((kind, calls, input_tokens, output_tokens, cost_of(model, usage)))
    return report
