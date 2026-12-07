"""Reading EPUB files (epub.py and epub_text.py), using tiny EPUBs made by epub_maker.py."""

import io
import re

import pytest
from epub_maker import METADATA, chapter, make_book, make_epub, page, tiny_book

from backend import epub, epub_text
from backend.epub import EpubError, find_package, link_target, open_epub, read_epub
from backend.epub_text import ALLOWED_TAGS


def package_of(data: bytes) -> str:
    """Open EPUB bytes as if they were a file, and find its package file."""
    with open_epub(io.BytesIO(data)) as book:
        return find_package(book)


def test_finding_the_package():
    assert package_of(make_epub()) == "OEBPS/content.opf"


def test_a_file_that_is_not_a_zip():
    with pytest.raises(EpubError, match="isn’t even a zip file"):
        package_of(b"Call me Ishmael.")


def test_a_zip_that_is_not_an_epub():
    with pytest.raises(EpubError, match="its mimetype file is wrong"):
        package_of(make_epub(mimetype="application/zip"))


def test_a_missing_container():
    with pytest.raises(EpubError, match="missing a file it needs: META-INF/container"):
        package_of(make_epub({"META-INF/container.xml": None}))


def test_a_container_that_does_not_name_the_package():
    container = '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"/>'
    with pytest.raises(EpubError, match="doesn’t say where its package file is"):
        package_of(make_epub({"META-INF/container.xml": container}))


def test_broken_xml():
    with pytest.raises(EpubError, match="isn’t valid XML"):
        package_of(make_epub({"META-INF/container.xml": "<container><rootfiles>"}))


def test_xml_bombs_are_refused():
    # "Billion laughs": each entity is ten of the one before. A few more lines like the
    # second, and it expands to gigabytes. defusedxml refuses entities altogether.
    bomb = """<?xml version="1.0"?>
<!DOCTYPE container [
  <!ENTITY lol "lol">
  <!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">
]>
<container>&lol2;</container>"""
    with pytest.raises(EpubError, match="isn’t valid XML"):
        package_of(make_epub({"META-INF/container.xml": bomb}))


def test_too_many_files(monkeypatch):
    # Smaller limits for this test only, so it doesn't need 2,000 files.
    monkeypatch.setattr(epub, "MAX_FILES", 3)
    with pytest.raises(EpubError, match="more than 3 files"):
        package_of(make_epub({"OEBPS/a.xhtml": "a", "OEBPS/b.xhtml": "b"}))


def test_unpacking_too_big(monkeypatch):
    monkeypatch.setattr(epub, "MAX_UNPACKED_BYTES", 1_000)
    with pytest.raises(EpubError, match="unpacks to more than"):
        package_of(make_epub({"OEBPS/big.xhtml": "x" * 2_000}))


ENCRYPTION_XML = """<encryption xmlns="urn:oasis:names:tc:opendocument:xmlns:container"
    xmlns:enc="http://www.w3.org/2001/04/xmlenc#">
  <enc:EncryptedData>
    <enc:CipherData><enc:CipherReference URI="{uri}"/></enc:CipherData>
  </enc:EncryptedData>
</encryption>"""


def test_copy_protected_text_is_refused():
    encryption = ENCRYPTION_XML.format(uri="OEBPS/chapter-1.xhtml")
    with pytest.raises(EpubError, match="copy-protected"):
        package_of(make_epub({"META-INF/encryption.xml": encryption}))


def test_scrambled_fonts_are_fine():
    encryption = ENCRYPTION_XML.format(uri="OEBPS/fonts/League-Spartan.otf")
    assert package_of(make_epub({"META-INF/encryption.xml": encryption})) == (
        "OEBPS/content.opf"
    )


# ---- The book's details ----


def read(data: bytes):
    return read_epub(io.BytesIO(data))


def names(book) -> list[str]:
    """Each chapter as "label · title", with "(left out)" after the unticked ones."""
    found = []
    for item in book.chapters:
        name = " · ".join(filter(None, [item.part, item.label, item.title]))
        found.append(name if item.include else f"{name} (left out)")
    return found


def test_details_from_the_package():
    metadata = """
        <dc:identifier id="other">urn:isbn:9780000000000</dc:identifier>
        <dc:identifier id="uid">https://example.com/ebooks/alice</dc:identifier>
        <dc:title id="sub">Or, What Alice Found</dc:title>
        <meta property="title-type" refines="#sub">subtitle</meta>
        <dc:title id="main">Alice’s Adventures   in Wonderland</dc:title>
        <meta property="title-type" refines="#main">main</meta>
        <dc:creator id="author">Lewis Carroll</dc:creator>
        <meta property="role" refines="#author">aut</meta>
        <dc:creator id="artist">John Tenniel</dc:creator>
        <meta property="role" refines="#artist">ill</meta>
        <dc:language>en-GB</dc:language>
        <dc:date>2014-06-27T00:00:00Z</dc:date>
        <dc:subject>Fantasy fiction</dc:subject>
        <dc:subject>Children's stories</dc:subject>
        <dc:description>&lt;p&gt;A girl falls down a &lt;i&gt;rabbit&lt;/i&gt;-hole&lt;/p&gt;&lt;p&gt;&amp;amp; more.&lt;/p&gt;</dc:description>
    """
    details = read(
        make_book({"one.xhtml": chapter("I", "One", "Text.")}, None, metadata)
    ).details
    assert details.title == "Alice’s Adventures in Wonderland"
    # The illustrator isn't an author.
    assert details.authors == ["Lewis Carroll"]
    assert details.language == "en-GB"
    assert details.date == "2014-06-27T00:00:00Z"
    assert details.subjects == ["Fantasy fiction", "Children's stories"]
    # The package's own identifier: the one unique-identifier names.
    assert details.identifier == "https://example.com/ebooks/alice"
    # HTML in the description becomes plain text.
    assert details.description == "A girl falls down a rabbit-hole & more."


def test_epub2_creator_roles():
    metadata = """
        <dc:title>Old Style</dc:title>
        <dc:creator xmlns:opf="http://www.idpf.org/2007/opf" opf:role="aut">First Author</dc:creator>
        <dc:creator xmlns:opf="http://www.idpf.org/2007/opf" opf:role="trl">A Translator</dc:creator>
        <dc:creator>No Role Given</dc:creator>
    """
    details = read(
        make_book({"one.xhtml": chapter("I", "One", "Text.")}, None, metadata)
    ).details
    assert details.authors == ["First Author", "No Role Given"]


def test_the_cover_image():
    book = read(
        make_book({"one.xhtml": chapter("I", "One", "Text.")}, None, cover=b"picture")
    )
    assert book.cover == b"picture"
    assert read(make_book({"one.xhtml": chapter("I", "One", "Text.")})).cover is None


def test_links_inside_the_epub():
    assert link_target("epub/text/one.xhtml", "two.xhtml#p5") == (
        "epub/text/two.xhtml",
        "p5",
    )
    assert link_target("epub/toc.xhtml", "text/one%20two.xhtml") == (
        "epub/text/one two.xhtml",
        None,
    )
    assert link_target("epub/text/one.xhtml", "#note") == (
        "epub/text/one.xhtml",
        "note",
    )
    # Links that leave the EPUB point nowhere.
    assert link_target("epub/toc.xhtml", "../../etc/passwd") == (None, None)
    assert link_target("epub/toc.xhtml", "https://example.com/") == (None, None)


# ---- The chapters ----


def test_chapters_follow_the_table_of_contents():
    pages = {
        "titlepage.xhtml": page(
            '<section epub:type="titlepage"><h1>A Tiny Book</h1></section>',
            "frontmatter",
        ),
        "dedication.xhtml": page(
            '<section epub:type="dedication"><p>For my mother.</p></section>',
            "frontmatter",
        ),
        "preface.xhtml": page(
            '<section epub:type="preface"><h2 epub:type="title">Preface</h2><p>Why I wrote it.</p></section>',
            "frontmatter",
        ),
        "chapter-1.xhtml": chapter(
            "I", "Down the Rabbit-Hole", "Alice was beginning to get very tired."
        ),
        "chapter-2.xhtml": chapter("II", None, "Curiouser and curiouser!"),
        "colophon.xhtml": page(
            '<section epub:type="colophon"><p>Made by Standard Ebooks.</p></section>',
            "backmatter",
        ),
        "uncopyright.xhtml": page(
            '<section epub:type="copyright-page"><p>CC0.</p></section>', "backmatter"
        ),
    }
    titles = [
        "Titlepage",
        "Dedication",
        "Preface",
        "I: Down the Rabbit-Hole",
        "II",
        "Colophon",
        "Uncopyright",
    ]
    toc = [(f"text/{name}", title) for name, title in zip(pages, titles, strict=True)]
    book = read(make_book(pages, toc))
    # Title pages and licences are left out; a dedication is listed, but not ticked.
    assert names(book) == [
        "Dedication (left out)",
        "Preface",
        "Chapter I · Down the Rabbit-Hole",
        "Chapter II",
    ]
    # The heading became the label and title, so it isn't in the text twice.
    assert book.chapters[2].html == "<p>Alice was beginning to get very tired.</p>"
    assert book.chapters[2].words == 7
    assert book.warnings == []


def test_titles_from_the_table_of_contents():
    pages = {
        "chapter-1.xhtml": chapter("I", None, "Text."),
        "chapter-2.xhtml": chapter("II", None, "More."),
    }
    toc = [("text/chapter-1.xhtml", "I: The Beginning"), ("text/chapter-2.xhtml", "II")]
    assert names(read(make_book(pages, toc))) == [
        "Chapter I · The Beginning",
        "Chapter II",
    ]


def test_pages_missing_from_the_contents_are_still_chapters():
    # Standard Ebooks' Gatsby lists none of its chapters in its table of contents.
    pages = {
        "halftitle.xhtml": page(
            '<section epub:type="halftitlepage"><h2>Gatsby</h2></section>',
            "frontmatter",
        ),
        "chapter-1.xhtml": chapter(
            "I", None, "In my younger and more vulnerable years."
        ),
        "chapter-2.xhtml": chapter(
            "II", None, "About half way between West Egg and New York."
        ),
    }
    book = read(make_book(pages, [("text/halftitle.xhtml", "The Great Gatsby")]))
    assert names(book) == ["Chapter I", "Chapter II"]


def test_no_table_of_contents():
    book = read(
        make_book(
            {
                "a.xhtml": chapter("I", "One", "Text."),
                "b.xhtml": chapter("II", "Two", "More."),
            }
        )
    )
    assert names(book) == ["Chapter I · One", "Chapter II · Two"]
    assert book.warnings == [
        "The EPUB has no table of contents, so each of its pages became a chapter."
    ]


def test_one_page_cut_where_the_contents_point():
    # Standard Ebooks' Milne has all 44 poems in one page, each an <article> with an id.
    poems = "".join(
        f'<article id="poem-{n}" epub:type="z3998:poem"><h2 epub:type="title">Poem {n}</h2>'
        f"<p><span>Line one of {n},</span><br/><span>line two.</span></p></article>"
        for n in (1, 2, 3)
    )
    pages = {
        "halftitle.xhtml": page(
            '<section epub:type="halftitlepage"><h2>A Tiny Book</h2></section>',
            "frontmatter",
        ),
        "poetry.xhtml": page(poems),
    }
    toc = [
        (
            "text/halftitle.xhtml",
            "A Tiny Book",
            [(f"text/poetry.xhtml#poem-{n}", f"Poem {n}") for n in (1, 2, 3)],
        )
    ]
    book = read(make_book(pages, toc))
    # The half-title page names the book itself, so it isn't a part.
    assert names(book) == ["Poem 1", "Poem 2", "Poem 3"]
    assert book.chapters[1].html == "<p>Line one of 2,<br>line two.</p>"


def test_parts_name_their_chapters():
    part = page(
        '<section id="part-1" epub:type="part"><h2><span epub:type="label">Part</span> <span epub:type="ordinal">I</span></h2></section>'
    )
    pages = {
        "part-1.xhtml": part,
        "chapter-1.xhtml": chapter("I", "One", "Text."),
        "chapter-2.xhtml": chapter("II", "Two", "More."),
    }
    toc = [
        (
            "text/part-1.xhtml",
            "Part I",
            [("text/chapter-1.xhtml", "I: One"), ("text/chapter-2.xhtml", "II: Two")],
        )
    ]
    assert names(read(make_book(pages, toc))) == [
        "Part I · Chapter I · One",
        "Part I · Chapter II · Two",
    ]


@pytest.mark.parametrize(
    ("heading", "expected"),
    [
        ("<h2>Chapter IV. The Pool of Tears</h2>", "Chapter IV · The Pool of Tears"),
        ("<h2>CHAPTER 4</h2>", "Chapter 4"),
        ("<h2>iv.</h2>", "Chapter iv"),
        ("<h2>Letter <span>II</span></h2>", "Letter II"),
        ("<h2>The Red-Headed League</h2>", "The Red-Headed League"),
        (
            '<h2><span epub:type="label">Stave</span> <span epub:type="ordinal">I</span></h2>',
            "Stave I",
        ),
    ],
)
def test_headings_without_markup(heading, expected):
    book = read(
        make_book({"one.xhtml": page(f"<section>{heading}<p>Text.</p></section>")})
    )
    assert names(book) == [expected]


def test_an_empty_anchor_before_the_heading():
    # Older EPUBs mark where a chapter starts with an empty link the contents point to.
    body = '<p><a id="ch1"></a></p><h2>Chapter I</h2><p>One.</p><p><a id="ch2"></a></p><h2>Chapter II</h2><p>Two.</p>'
    toc = [("text/all.xhtml#ch1", "Chapter I"), ("text/all.xhtml#ch2", "Chapter II")]
    book = read(make_book({"all.xhtml": page(body)}, toc))
    assert names(book) == ["Chapter I", "Chapter II"]
    assert [item.html for item in book.chapters] == ["<p>One.</p>", "<p>Two.</p>"]


def test_the_gutenberg_licence_is_left_out():
    licence = page(
        "<h2>The Full Project Gutenberg License</h2><p>Please read this before you distribute.</p>"
    )
    book = read(
        make_book({"one.xhtml": chapter("I", "One", "Text."), "licence.xhtml": licence})
    )
    assert names(book) == ["Chapter I · One"]


def test_a_contents_entry_that_points_nowhere():
    toc = [("text/one.xhtml", "I: One"), ("text/one.xhtml#missing", "Lost")]
    book = read(make_book({"one.xhtml": chapter("I", "One", "Text.")}, toc))
    assert names(book) == ["Chapter I · One"]
    assert book.warnings == [
        "1 entry in the EPUB’s table of contents points to nothing, so it was skipped."
    ]


def test_a_book_with_no_text():
    title_only = page(
        '<section epub:type="titlepage"><h1>Nothing</h1></section>', "frontmatter"
    )
    with pytest.raises(EpubError, match="no text we could read"):
        read(make_book({"title.xhtml": title_only}))


def test_a_package_without_a_reading_order():
    with pytest.raises(EpubError, match="reading order is empty"):
        read(
            make_epub(
                {
                    "OEBPS/content.opf": '<package xmlns="http://www.idpf.org/2007/opf"><metadata/></package>'
                }
            )
        )


# ---- Safe HTML ----


def test_only_plain_tags_remain():
    body = """<section epub:type="chapter"><h2>Chapter I</h2>
        <p class="first" style="color: red" onclick="steal()">Plain <i>italic</i>, <b>bold</b>,
           <a href="javascript:steal()">a link</a>, <span class="sc">small caps</span>.</p>
        <script>steal()</script><style>p { display: none }</style>
        <iframe src="https://evil.example"></iframe>
        <form action="/api/auth/logout"><button>Go</button></form>
        <p>Before<br/>after <img src="x" onerror="steal()"/> <svg><script>steal()</script></svg></p>
        <p>Inline <script>steal()</script><style>p { color: red }</style><button>Click</button> end.</p>
        <hr/>
        <blockquote><header><p>Dear Sir,</p></header><p>A letter.</p></blockquote>
        <h3>A subheading</h3>
        <ul><li>One</li><li>Two</li></ul>
        <p>   </p>
    </section>"""
    book = read(make_book({"one.xhtml": page(body)}))
    assert book.chapters[0].html == (
        "<p>Plain <em>italic</em>, <strong>bold</strong>, a link, small caps.</p>"
        "<p>Before<br>after</p>"
        "<p>Inline end.</p>"
        "<hr>"
        "<blockquote><p>Dear Sir,</p><p>A letter.</p></blockquote>"
        "<h2>A subheading</h2>"
        "<ul><li>One</li><li>Two</li></ul>"
    )
    assert (
        "2 pictures were left out: the reading room shows the text only."
        in book.warnings
    )


def test_text_is_escaped():
    body = "<h2>Chapter I</h2><p>Fish &amp; chips &lt;script&gt;alert(1)&lt;/script&gt;</p>"
    book = read(make_book({"one.xhtml": page(body)}))
    assert (
        book.chapters[0].html
        == "<p>Fish &amp; chips &lt;script&gt;alert(1)&lt;/script&gt;</p>"
    )


def test_note_links_are_left_out():
    body = '<h2>Chapter I</h2><p>A wide-awake<a href="notes.xhtml#n1" epub:type="noteref">1</a> hat.</p>'
    book = read(make_book({"one.xhtml": page(body)}))
    assert book.chapters[0].html == "<p>A wide-awake hat.</p>"
    assert "1 link to a note was left out, and so were the notes." in book.warnings


def test_deep_nesting_does_not_crash():
    body = "<div>" * 50_000 + "<p>Deep down.</p>" + "</div>" * 50_000
    book = read(make_book({"one.xhtml": page(body)}))
    assert "Deep down." in book.chapters[0].html


def test_too_much_text(monkeypatch):
    monkeypatch.setattr(epub_text, "MAX_TEXT_BYTES", 1_000)
    with pytest.raises(EpubError, match="more than 30 MB of text"):
        read(make_book({"one.xhtml": chapter("I", "One", "x " * 1_000)}))


def test_every_chapter_of_a_book_is_safe():
    book = read(tiny_book(chapters=5))
    for item in book.chapters:
        assert set(re.findall(r"</?([a-z0-9]+)", item.html)) <= ALLOWED_TAGS
        assert not re.search(r"<[a-z0-9]+\s", item.html)


def test_the_look_inside_command(capsys):
    path_free = io.BytesIO(tiny_book())
    assert epub.describe(read_epub(path_free)).startswith("A Tiny Book, by Ann Author")
    assert epub.main(["/no/such/file.epub"]) == 1
    assert "Can’t read /no/such/file.epub" in capsys.readouterr().err


def test_metadata_default_is_valid():
    # The shared METADATA has every field a test expects.
    assert "Ann Author" in METADATA
