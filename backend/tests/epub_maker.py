"""Tiny EPUB files made in memory, for the tests: only the parts each test needs."""

import io
import zipfile

CONTAINER_XML = """<?xml version="1.0" encoding="utf-8"?>
<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>"""


def make_epub(files=None, mimetype="application/epub+zip") -> bytes:
    """An EPUB as bytes: its mimetype, a container that points at OEBPS/content.opf, and
    `files` ({path inside the zip: text}). A file given as None is left out."""
    contents = {
        "META-INF/container.xml": CONTAINER_XML,
        "OEBPS/content.opf": "<package/>",
    } | (files or {})

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as epub:
        # The mimetype file comes first, and isn't compressed: a rule for every EPUB.
        epub.writestr("mimetype", mimetype, compress_type=zipfile.ZIP_STORED)
        for path, text in contents.items():
            if text is not None:
                epub.writestr(path, text, compress_type=zipfile.ZIP_DEFLATED)
    return output.getvalue()


# ---- Whole books ----

XHTML = 'xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"'

METADATA = """
    <dc:identifier id="uid">https://example.com/ebooks/tiny-book</dc:identifier>
    <dc:title>A Tiny Book</dc:title>
    <dc:creator id="author">Ann Author</dc:creator>
    <meta property="role" refines="#author" scheme="marc:relators">aut</meta>
    <dc:language>en-GB</dc:language>
    <dc:date>2026-01-01T00:00:00Z</dc:date>
"""


def page(body: str, body_type: str = "bodymatter") -> str:
    """A web page of the book: `body` inside a whole XHTML document."""
    return (
        f'<?xml version="1.0" encoding="utf-8"?>\n<html {XHTML}><head><title>Page</title></head>'
        f'<body epub:type="{body_type}">{body}</body></html>'
    )


def chapter(number: str, title: str | None, *paragraphs: str, kind="chapter") -> str:
    """A chapter the way Standard Ebooks marks it up: a section with a heading."""
    if title:
        heading = (
            f'<hgroup><h2 epub:type="z3998:ordinal">{number}</h2>'
            f'<p epub:type="title">{title}</p></hgroup>'
        )
    else:
        heading = f'<h2 epub:type="z3998:ordinal">{number}</h2>'
    text = "".join(f"<p>{paragraph}</p>" for paragraph in paragraphs)
    return page(
        f'<section id="{kind}-{number}" epub:type="{kind}">{heading}{text}</section>'
    )


def nav_list(entries) -> str:
    """[(href, title), (href, title, [children...])] → nested <ol> lists."""
    items = []
    for entry in entries:
        href, title, *children = entry
        inner = nav_list(children[0]) if children else ""
        items.append(f'<li><a href="{href}">{title}</a>{inner}</li>')
    return f"<ol>{''.join(items)}</ol>"


def make_book(
    pages: dict[str, str],
    toc=None,
    metadata: str = METADATA,
    cover: bytes | None = None,
) -> bytes:
    """A whole EPUB 3 as bytes.

    pages: {file name in text/: XHTML}, in reading order (see page() and chapter()).
    toc: the table of contents as [(href, title, [children])], hrefs relative to the
         package, like "text/chapter-1.xhtml". None: no table of contents at all.
    cover: an image file to use as the cover, or None.
    """
    items = [
        f'<item id="page-{number}" href="text/{name}" media-type="application/xhtml+xml"/>'
        for number, name in enumerate(pages)
    ]
    files = {f"OEBPS/text/{name}": xhtml for name, xhtml in pages.items()}
    if toc is not None:
        items.append(
            '<item id="nav" href="toc.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
        )
        files["OEBPS/toc.xhtml"] = page(
            f'<nav epub:type="toc">{nav_list(toc)}</nav>', "frontmatter"
        )
    if cover is not None:
        items.append(
            '<item id="cover" href="images/cover.png" media-type="image/png" properties="cover-image"/>'
        )
    spine = "".join(f'<itemref idref="page-{number}"/>' for number in range(len(pages)))
    files["OEBPS/content.opf"] = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">{metadata}</metadata>
  <manifest>{"".join(items)}</manifest>
  <spine>{spine}</spine>
</package>"""

    data = make_epub(files)
    if cover is None:
        return data
    # Add the cover's bytes (make_epub only takes text).
    output = io.BytesIO(data)
    with zipfile.ZipFile(output, "a") as epub:
        epub.writestr("OEBPS/images/cover.png", cover)
    return output.getvalue()


def tiny_book(
    title: str = "A Tiny Book", chapters: int = 3, cover: bytes | None = None
) -> bytes:
    """A small, ordinary book: a title page, then chapters I, II, III... with titles."""
    numerals = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
    pages = {
        "titlepage.xhtml": page(
            f'<section epub:type="titlepage"><h1>{title}</h1></section>', "frontmatter"
        )
    }
    toc = [("text/titlepage.xhtml", "Titlepage")]
    for number in range(1, chapters + 1):
        numeral = numerals[number - 1]
        pages[f"chapter-{number}.xhtml"] = chapter(
            numeral,
            f"The {numeral} Chapter",
            f"This is chapter {number}. It has a few words in it.",
            "A second paragraph, so there is something to bookmark.",
            "<em>And</em> a third, with an emphasised word.",
        )
        toc.append(
            (f"text/chapter-{number}.xhtml", f"{numeral}: The {numeral} Chapter")
        )
    metadata = METADATA.replace("A Tiny Book", title)
    return make_book(pages, toc, metadata, cover)
