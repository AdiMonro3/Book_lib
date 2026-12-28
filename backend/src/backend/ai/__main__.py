"""The reading companion's commands, run from backend/ with `uv run python -m backend.ai`.

uv run python -m backend.ai prepare alices-adventures-in-wonderland
uv run python -m backend.ai prepare moby-dick --step passages --step embeddings
uv run python -m backend.ai search moby-dick "Who is Queequeg?" --at 12 30
uv run python -m backend.ai costs
uv run python -m backend.ai try "Who wrote Frankenstein?"
uv run python -m backend.ai passages moby-dick --chapter 3
"""

import argparse
import sys
from textwrap import shorten

from langchain_core.prompts import ChatPromptTemplate
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.ai.embeddings import get_embeddings
from backend.ai.llm import (
    CompanionOff,
    chat_model,
    cost_of,
    was_refused,
    why_it_stopped,
)
from backend.ai.passages import save_passages
from backend.ai.prepare import (
    STEPS,
    PrepareError,
    before_a_long_wait,
    estimate,
    prepare,
    work_left,
)
from backend.ai.search import KeywordRetriever, MeaningRetriever, PassageRetriever
from backend.ai.usage import cost_report
from backend.config import settings
from backend.db import engine
from backend.models import Book, Passage

SYSTEM = (
    "You are the reading companion on Shelf, an online library of classic books. "
    "Answer in two or three sentences."
)

# The messages sent to Claude. {question} is filled in each time the chain runs.
PROMPT = ChatPromptTemplate.from_messages([("system", SYSTEM), ("human", "{question}")])


def try_model(question: str) -> None:
    """Ask the chat model one question, and show the answer, the tokens and the cost."""
    chain = PROMPT | chat_model("answer")
    reply = chain.invoke({"question": question})

    if was_refused(reply):
        print("The model declined to answer that.")
        return
    print(reply.text)

    model = reply.response_metadata["model_name"]
    usage = reply.usage_metadata
    print()
    print(f"Model: {model} · stopped because: {why_it_stopped(reply)}")
    print(
        f"Tokens: {usage['input_tokens']} in, {usage['output_tokens']} out"
        f" · about ${cost_of(model, usage):.4f}"
    )


def cut_into_passages(book_id: str, chapter: int) -> None:
    """Cut a book into passages and save them, then list one chapter's passages."""
    with Session(engine) as session:
        book = session.get(Book, book_id)
        if book is None:
            sys.exit(f"No book has the id {book_id}.")
        if save_passages(session, book_id) == 0:
            sys.exit(f"{book.title} has no text yet. Publish an EPUB for it first.")

        # Read them back from the table, in book order.
        passages = session.scalars(
            select(Passage)
            .where(Passage.book_id == book_id)
            .order_by(Passage.chapter, Passage.first_paragraph)
        ).all()
        sizes = [passage.word_count for passage in passages]
        print(
            f"{book.title}: {len(passages)} passages from {book.chapter_count} chapters,"
            f" {sum(sizes) // len(sizes)} words long on average"
            f" (the shortest {min(sizes)}, the longest {max(sizes)})."
        )
        print(f"\nChapter {chapter}:")
        for passage in passages:
            if passage.chapter == chapter:
                place = f"¶{passage.first_paragraph}–{passage.last_paragraph}"
                start = shorten(passage.text, 60, placeholder="…")
                print(f"  {place:9} {passage.word_count:4} words  {start}")


def search_book(
    book_id: str, question: str, chapter: int, paragraph: int, how: str
) -> None:
    """Show the passages a search finds for a question, for a reader at this place."""
    with Session(engine) as session:
        book = session.get(Book, book_id)
        if book is None:
            sys.exit(f"No book has the id {book_id}.")
        place = {
            "session": session,
            "book_id": book_id,
            "chapter": chapter,
            "paragraph": paragraph,
        }
        if how == "keyword":
            retriever = KeywordRetriever(**place)
        elif how == "meaning":
            retriever = MeaningRetriever(**place, embeddings=get_embeddings())
        else:
            retriever = PassageRetriever(**place, embeddings=get_embeddings())
        documents = retriever.invoke(question)

        print(f"{book.title}, read up to chapter {chapter} ¶{paragraph}:")
        print(f"Passages found by {how} search for “{question}”: {len(documents)}\n")
        for document in documents:
            found = document.metadata
            place = f"Ch. {found['chapter']} ¶{found['first_paragraph']}–{found['last_paragraph']}"
            if "all_words" in found and how == "keyword":
                why = (
                    "all words" if found["all_words"] else "some"
                ) + f" {found['rank']:5.2f}"
            elif how == "meaning":
                why = f"distance {found['distance']:.3f}"
            else:
                why = f"score {found['score']:.4f}"
            start = shorten(document.page_content, 50, placeholder="…")
            print(f"  {place:15} {why:15}  {start}")


def prepare_book(book_id: str, steps: list[str], yes: bool) -> None:
    """Prepare a book for the companion, after saying what the paid steps will cost."""
    with Session(engine) as session:
        book = session.get(Book, book_id)
        if book is None:
            sys.exit(f"No book has the id {book_id}.")
        if book.chapter_count == 0:
            sys.exit(f"{book.title} has no text yet. Publish an EPUB for it first.")
        left = work_left(session, book)
        print(
            f"{book.title}: still to do: "
            + ", ".join(f"{step} {left[step]}" for step in steps)
        )
        dollars = estimate(session, book, steps, settings.ai_model)
        if dollars and not yes:
            # Nobody knows how long the answer takes, so nothing stays open meanwhile.
            before_a_long_wait(session)
            answer = input(
                f"The calls to {settings.ai_model} will cost about ${dollars:.2f}."
                " Go on? [y/N] "
            )
            if answer.strip().lower() not in ("y", "yes"):
                sys.exit("Stopped: nothing was sent to the model.")
        try:
            spent = prepare(session, book, steps, get_embeddings, chat_model)
        except PrepareError as error:
            sys.exit(f"{error} Run the same command again to carry on from there.")
        if book.ai_status == "ready":
            print(f"\n{book.title} is ready for the companion.", end=" ")
        else:
            left = work_left(session, book)
            todo = ", ".join(f"{step} {count}" for step, count in left.items() if count)
            print(f"\nDone. Still to do before it's ready: {todo}.", end=" ")
        print(f"The model's calls cost about ${spent:.2f}.")


def show_costs() -> None:
    """What every kind of call to the model has cost so far, from the ai_request table."""
    with Session(engine) as session:
        report = cost_report(session)
    if not report:
        print("No calls to the model yet.")
        return
    total = 0.0
    for kind, calls, input_tokens, output_tokens, dollars in report:
        total += dollars
        print(
            f"  {kind:8} {calls:5} calls  {input_tokens:>10,} in  {output_tokens:>9,} out"
            f"  ${dollars:8.2f}"
        )
    print(f"  {'total':8} {'':38}  ${total:8.2f}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m backend.ai", description="The reading companion's commands."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    try_command = commands.add_parser("try", help="Ask the chat model one question.")
    try_command.add_argument("question")
    passages_command = commands.add_parser(
        "passages", help="Cut a book into passages, and save them."
    )
    passages_command.add_argument("book", help="the book's id, like moby-dick")
    passages_command.add_argument(
        "--chapter", type=int, default=1, help="the chapter to list (1 if left out)"
    )
    search_command = commands.add_parser(
        "search", help="Find the passages that help answer a question."
    )
    search_command.add_argument("book", help="the book's id, like moby-dick")
    search_command.add_argument("question")
    search_command.add_argument(
        "--how",
        choices=["keyword", "meaning", "both"],
        default="both",
        help="which search: by words, by meaning, or both merged (the companion's)",
    )
    search_command.add_argument(
        "--at",
        nargs=2,
        type=int,
        required=True,
        metavar=("CHAPTER", "PARAGRAPH"),
        help="the reader's place: nothing after it is searched",
    )
    prepare_command = commands.add_parser(
        "prepare",
        help="Get a book ready for the companion (summaries and lore cost money).",
    )
    prepare_command.add_argument("book", help="the book's id, like moby-dick")
    prepare_command.add_argument(
        "--step",
        action="append",
        choices=STEPS,
        help="only this step (can be given more than once); all four if left out",
    )
    prepare_command.add_argument(
        "--yes", action="store_true", help="don't ask before spending money"
    )
    commands.add_parser("costs", help="What the calls to the model have cost so far.")
    args = parser.parse_args()

    try:
        if args.command == "try":
            try_model(args.question)
        elif args.command == "passages":
            cut_into_passages(args.book, args.chapter)
        elif args.command == "search":
            search_book(args.book, args.question, *args.at, args.how)
        elif args.command == "prepare":
            prepare_book(args.book, args.step or list(STEPS), args.yes)
        elif args.command == "costs":
            show_costs()
    except CompanionOff as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
