"""Every EPUB in data/epubs/ reads, and every chapter it gives is safe to show.

data/epubs/ isn't in git: put EPUBs there (from Standard Ebooks, say) to try the reader on
real books. With none there, these tests are skipped.
"""

import re

import pytest

from backend.config import BACKEND_DIR
from backend.epub import read_epub
from backend.epub_text import ALLOWED_TAGS

EPUBS = sorted((BACKEND_DIR / "data" / "epubs").glob("*.epub"))


@pytest.mark.parametrize("path", EPUBS, ids=[path.stem for path in EPUBS])
def test_a_real_epub(path):
    book = read_epub(path)
    assert book.details.title
    assert book.details.authors
    assert any(chapter.include for chapter in book.chapters)
    for chapter in book.chapters:
        assert chapter.title or chapter.label
        assert chapter.words > 0
        assert set(re.findall(r"</?([a-z0-9]+)", chapter.html)) <= ALLOWED_TAGS
        # No attributes at all: no styles, no links, no event handlers.
        assert not re.search(r"<[a-z0-9]+\s", chapter.html)
        assert "Project Gutenberg License" not in chapter.html
        assert "Uncopyright" not in chapter.html
