"""Checking Claude's evidence: a quote must really be in the paragraph it says it's from.

Claude has read many classics, so it can "remember" things the reader hasn't reached, or make
up a line that sounds right. Every lore item comes with a paragraph number and a short quote,
and anything whose quote isn't in that paragraph is dropped.
"""

import re
import unicodedata

# Where Claude left words out of a quote: "she said … and left".
GAP = re.compile(r"\.\.\.|…")


def plain(text: str) -> str:
    """Just the words, to compare: no capitals, no punctuation or quote marks, single spaces,
    and no invisible characters (Standard Ebooks puts word joiners around dashes).
    "“Don’t go,” said the Hatter" → "don t go said the hatter"."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    return " ".join(re.sub(r"[^\w\s]|_", " ", text.casefold()).split())


def quote_is_in(quote: str, paragraph: str) -> bool:
    """True if the quote's words are in the paragraph, whole and in the same order.

    A quote with "…" in it counts if each piece is there, in order. A quote of one word
    shows too little, so it doesn't count.
    """
    # Spaces at both ends, so only whole words match: "cat" isn't found in "cattle".
    text = f" {plain(paragraph)} "
    pieces = [plain(piece) for piece in GAP.split(quote)]
    pieces = [piece for piece in pieces if piece]
    if sum(len(piece.split()) for piece in pieces) < 2:
        return False
    start = 0
    for piece in pieces:
        found = text.find(f" {piece} ", start)
        if found == -1:
            return False
        start = found + len(piece) + 1
    return True


def name_is_in(name: str, paragraph: str) -> bool:
    """True if this name is used in the paragraph ("the White Rabbit" also counts as "White
    Rabbit")."""
    wanted = plain(name).removeprefix("the ")
    return bool(wanted) and f" {wanted} " in f" {plain(paragraph)} "
