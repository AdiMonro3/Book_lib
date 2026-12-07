"""Reading EPUB files: is it an EPUB we can open safely, what book is it, and its text.

An EPUB is a zip file with a fixed layout inside:

    mimetype                  just the words "application/epub+zip"
    META-INF/container.xml    says where the package file is
    epub/content.opf          the package: the book's details, its files, their order
    epub/toc.xhtml            the table of contents
    epub/text/*.xhtml         the chapters, as small web pages

This file opens the zip safely and reads the package. epub_text.py turns the web pages
into chapters. read_epub() at the bottom does both.

Look inside an EPUB from backend/:

    uv run python -m backend.epub data/epubs/the-great-gatsby.epub
    uv run python -m backend.epub data/epubs/the-great-gatsby.epub --chapter 1
"""

import argparse
import html
import posixpath
import re
import sys
import zipfile
import zlib
from dataclasses import dataclass, field
from urllib.parse import unquote

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

# Limits for a zip file someone else made. A real EPUB has tens or hundreds of files and
# unpacks to a few megabytes. A "zip bomb" is a small file that unpacks to gigabytes.
MAX_FILES = 2_000
MAX_UNPACKED_BYTES = 200 * 1024 * 1024

# XML names have two parts: a namespace (a long, unique address) and the short name.
# ElementTree writes them as "{namespace}name", so these go in front of the short names.
CONTAINER = "{urn:oasis:names:tc:opendocument:xmlns:container}"
XMLENC = "{http://www.w3.org/2001/04/xmlenc#}"
OPF = "{http://www.idpf.org/2007/opf}"
DC = "{http://purl.org/dc/elements/1.1/}"

# The kinds of file that hold the book's text.
TEXT_TYPES = {"application/xhtml+xml", "text/html"}

# A description longer than this is cut short: it's for the book page, not the whole book.
MAX_DESCRIPTION = 3_000


class EpubError(Exception):
    """The file isn't an EPUB we can read. The message says why, for the person who uploaded it."""


# ---- Opening the zip safely ----


def open_epub(file) -> zipfile.ZipFile:
    """Open an EPUB (a path, or a file that's already open) and check it's safe to read.

    Use it with `with`, so the file is closed afterwards. Raises EpubError if it's no good.
    """
    try:
        epub = zipfile.ZipFile(file)
    except zipfile.BadZipFile:
        raise EpubError("That file isn’t an EPUB: it isn’t even a zip file.") from None

    try:
        check_epub(epub)
    except EpubError:
        # Giving up on it, so close what we opened before passing the error on.
        epub.close()
        raise
    return epub


def check_epub(epub: zipfile.ZipFile) -> None:
    """The checks open_epub makes before anything else reads the zip."""
    files = epub.infolist()
    if len(files) > MAX_FILES:
        raise EpubError(f"That EPUB has more than {MAX_FILES:,} files inside.")

    # file_size is how big each file says it is once unpacked. zipfile never reads past
    # that, so adding them up tells us the most memory reading everything could take.
    if sum(info.file_size for info in files) > MAX_UNPACKED_BYTES:
        megabytes = MAX_UNPACKED_BYTES // (1024 * 1024)
        raise EpubError(f"That EPUB unpacks to more than {megabytes} MB.")

    # The first thing every EPUB reader checks.
    if read_file(epub, "mimetype").strip() != b"application/epub+zip":
        raise EpubError("That zip file isn’t an EPUB: its mimetype file is wrong.")

    if is_locked(epub):
        raise EpubError("That EPUB is copy-protected (DRM), so its text can’t be read.")


def read_file(epub: zipfile.ZipFile, path: str) -> bytes:
    """One file from inside the EPUB, unpacked."""
    try:
        return epub.read(path)
    except KeyError:
        raise EpubError(f"That EPUB is missing a file it needs: {path}") from None
    except (zipfile.BadZipFile, zlib.error, NotImplementedError):
        # A damaged file, or one packed in a way Python can't unpack.
        raise EpubError(f"That EPUB is damaged: {path} can’t be unpacked.") from None


def read_xml(epub: zipfile.ZipFile, path: str):
    """One of the EPUB's XML files, parsed into a tree of elements.

    defusedxml refuses the XML tricks that make a parser use huge amounts of memory
    (entities that expand to billions of characters) or read files from our server.
    """
    try:
        return ElementTree.fromstring(read_file(epub, path))
    except (ElementTree.ParseError, DefusedXmlException):
        raise EpubError(f"That EPUB’s {path} isn’t valid XML.") from None


def is_locked(epub: zipfile.ZipFile) -> bool:
    """True if the chapters are encrypted (DRM).

    Some EPUBs scramble only their fonts, so they can't be copied out. That's allowed:
    we never use their fonts. The text is what matters.
    """
    if "META-INF/encryption.xml" not in epub.namelist():
        return False
    encryption = read_xml(epub, "META-INF/encryption.xml")
    for reference in encryption.iter(f"{XMLENC}CipherReference"):
        if reference.get("URI", "").lower().endswith((".xhtml", ".html", ".htm")):
            return True
    return False


def find_package(epub: zipfile.ZipFile) -> str:
    """Where the package file is inside the EPUB, like "epub/content.opf"."""
    container = read_xml(epub, "META-INF/container.xml")
    rootfile = container.find(f"{CONTAINER}rootfiles/{CONTAINER}rootfile")
    path = rootfile.get("full-path") if rootfile is not None else None
    if not path:
        raise EpubError("That EPUB doesn’t say where its package file is.")
    return path


# ---- The package: the book's details, its files, and their order ----


@dataclass
class Item:
    """One file listed in the package's manifest."""

    id: str
    # Where it is inside the zip, like "epub/text/chapter-1.xhtml".
    path: str
    media_type: str
    # Words like "nav" (the table of contents) or "cover-image".
    properties: set[str] = field(default_factory=set)


@dataclass
class Details:
    """What the package says about the book. It describes the ebook, not the original:
    `date` is when the ebook was made (Standard Ebooks' Gatsby says 2021)."""

    title: str = ""
    authors: list[str] = field(default_factory=list)
    language: str | None = None
    # Plain text, without the HTML some EPUBs put in it.
    description: str | None = None
    subjects: list[str] = field(default_factory=list)
    # Usually a web address or an ISBN.
    identifier: str | None = None
    date: str | None = None


@dataclass
class Package:
    path: str
    details: Details
    # Every file the package lists, by its id.
    manifest: dict[str, Item]
    # The text files, in reading order.
    spine: list[Item]
    # The table of contents: EPUB 3 has a web page (nav), EPUB 2 an XML file (NCX).
    nav: Item | None
    ncx: Item | None
    cover: Item | None


def clean_text(text: str | None) -> str:
    """Spaces, tabs and new lines squeezed to single spaces, with none at either end."""
    return " ".join((text or "").split())


def link_target(base: str, href: str) -> tuple[str | None, str | None]:
    """A link inside the EPUB → (the file it points to, inside the zip; its #fragment).

    Links are relative to the file they're in: "chapter-2.xhtml#p5" in epub/text/chapter-1.xhtml
    means ("epub/text/chapter-2.xhtml", "p5"). The path is None if the link leaves the EPUB.
    """
    path, _, fragment = href.partition("#")
    path = unquote(path)
    if "://" in path or path.startswith("/"):
        return None, None
    if path:
        path = posixpath.normpath(posixpath.join(posixpath.dirname(base), path))
        if path.startswith("../") or path == "..":
            return None, None
    else:
        # Just "#p5": a place in the same file.
        path = base
    return path, unquote(fragment) or None


def without_tags(text: str) -> str:
    """HTML written as text (as some descriptions are) → plain text. Tags that end a line
    (paragraphs, line breaks) become spaces; the rest, like <a> and <i>, just go."""
    text = re.sub(r"</?(?:p|br|div|li|h\d)\b[^>]*>", " ", text, flags=re.IGNORECASE)
    return clean_text(html.unescape(re.sub(r"<[^>]*>", "", text)))


def read_package(epub: zipfile.ZipFile) -> Package:
    """Read the package file: the book's details, its files, and their reading order."""
    path = find_package(epub)
    root = read_xml(epub, path)
    if root.tag != f"{OPF}package":
        raise EpubError("That EPUB’s package file isn’t one we understand.")

    metadata = root.find(f"{OPF}metadata")
    if metadata is None:
        metadata = ElementTree.fromstring("<metadata/>")

    # EPUB 3 adds facts about an element in separate <meta refines="#its-id"> elements.
    # {"author": [("role", "aut"), ("file-as", "Milne, A. A.")], ...}
    refinements: dict[str, list[tuple[str, str]]] = {}
    for meta in metadata.iter(f"{OPF}meta"):
        refines = meta.get("refines", "")
        if refines.startswith("#"):
            refinements.setdefault(refines[1:], []).append(
                (meta.get("property", ""), clean_text(meta.text))
            )

    def refined(element, name: str) -> list[str]:
        return [
            value
            for prop, value in refinements.get(element.get("id", ""), [])
            if prop == name
        ]

    def texts(name: str) -> list:
        return [
            element
            for element in metadata.iter(f"{DC}{name}")
            if clean_text(element.text)
        ]

    # The main title, if there are several (a title and a subtitle, say).
    titles = texts("title")
    main_titles = [title for title in titles if "main" in refined(title, "title-type")]
    title = (main_titles or titles or [None])[0]

    # Creators can be authors, illustrators, translators... EPUB 2 says which with an
    # opf:role attribute, EPUB 3 with a refinement. One without a role counts as an author.
    authors = []
    for creator in texts("creator"):
        roles = refined(creator, "role") + [creator.get(f"{OPF}role", "")]
        roles = [role for role in roles if role]
        if not roles or "aut" in roles:
            authors.append(clean_text(creator.text))

    # The package's own identifier is the one named by unique-identifier.
    identifiers = texts("identifier")
    unique = [i for i in identifiers if i.get("id") == root.get("unique-identifier")]
    identifier = (unique or identifiers or [None])[0]

    descriptions = texts("description")
    description = without_tags(descriptions[0].text) if descriptions else None
    if description and len(description) > MAX_DESCRIPTION:
        description = description[: MAX_DESCRIPTION - 1].rstrip() + "…"

    languages = texts("language")
    dates = texts("date")
    details = Details(
        title=clean_text(title.text) if title is not None else "",
        authors=authors,
        language=clean_text(languages[0].text) if languages else None,
        description=description or None,
        subjects=[clean_text(subject.text) for subject in texts("subject")],
        identifier=clean_text(identifier.text) if identifier is not None else None,
        date=clean_text(dates[0].text) if dates else None,
    )

    manifest = {}
    for element in root.iterfind(f"{OPF}manifest/{OPF}item"):
        item_path, _ = link_target(path, element.get("href", ""))
        if element.get("id") and item_path:
            manifest[element.get("id")] = Item(
                id=element.get("id"),
                path=item_path,
                media_type=element.get("media-type", ""),
                properties=set(element.get("properties", "").split()),
            )

    # The reading order. linear="no" marks extras a reader only reaches by a link.
    spine_element = root.find(f"{OPF}spine")
    spine = []
    for itemref in root.iterfind(f"{OPF}spine/{OPF}itemref"):
        item = manifest.get(itemref.get("idref", ""))
        if item and item.media_type in TEXT_TYPES and itemref.get("linear") != "no":
            spine.append(item)
    if not spine:
        raise EpubError("That EPUB has no text to read: its reading order is empty.")

    nav = next((item for item in manifest.values() if "nav" in item.properties), None)
    ncx_id = spine_element.get("toc") if spine_element is not None else None
    ncx = manifest.get(ncx_id or "") or next(
        (i for i in manifest.values() if i.media_type == "application/x-dtbncx+xml"),
        None,
    )

    # EPUB 3 marks the cover image with a property; EPUB 2 names it in a <meta name="cover">.
    cover = next(
        (item for item in manifest.values() if "cover-image" in item.properties), None
    )
    if cover is None:
        for meta in metadata.iter(f"{OPF}meta"):
            if meta.get("name") == "cover":
                cover = manifest.get(meta.get("content", ""))
    if cover is not None and not cover.media_type.startswith("image/"):
        cover = None

    return Package(path, details, manifest, spine, nav, ncx, cover)


# ---- Everything at once ----


@dataclass
class Chapter:
    """One chapter, ready to store: its text is safe HTML (see epub_text.py)."""

    # Like "Chapter I" or "Letter IV". None when the heading is only a title.
    label: str | None
    # Like "Down the Rabbit-Hole". None when the heading is only a label.
    title: str | None
    # The part of the book it's in, like "Part I". None for most books.
    part: str | None
    html: str
    words: int
    # False for the extras a reader may not want: a dedication, an epigraph...
    include: bool


@dataclass
class Ebook:
    details: Details
    # In reading order, including the ones left out at first (include=False).
    chapters: list[Chapter]
    # The cover image, as the EPUB has it (JPEG, PNG...), or None.
    cover: bytes | None
    # What a person should know: pictures left out, a missing table of contents...
    warnings: list[str]


def read_epub(file) -> Ebook:
    """Open an EPUB, check it, and read everything Shelf needs from it.

    Raises EpubError, with a message for the person who uploaded it, if it's no good.
    """
    # Imported here because epub_text.py imports from this file.
    from backend.epub_text import read_chapters

    with open_epub(file) as epub:
        package = read_package(epub)
        chapters, warnings = read_chapters(epub, package)
        cover = None
        if package.cover is not None:
            try:
                cover = read_file(epub, package.cover.path)
            except EpubError:
                warnings.append("The EPUB’s cover image is missing or damaged.")
    return Ebook(package.details, chapters, cover, warnings)


def describe(ebook: Ebook) -> str:
    """What the command below prints about an EPUB."""
    details = ebook.details
    lines = [
        f"{details.title or '(no title)'}, by {', '.join(details.authors) or '(no author)'}",
        f"Language: {details.language or '?'} · ebook date: {details.date or '?'}",
        f"Identifier: {details.identifier or '?'}",
        f"Subjects: {'; '.join(details.subjects) or 'none'}",
        f"Cover image: {'yes' if ebook.cover else 'no'}",
    ]
    included = [chapter for chapter in ebook.chapters if chapter.include]
    lines.append(
        f"\n{len(included)} chapters, {sum(c.words for c in included):,} words"
        " (and the extras marked “left out”, which a person can tick to keep):"
    )
    for number, chapter in enumerate(ebook.chapters, 1):
        name = " · ".join(filter(None, [chapter.part, chapter.label, chapter.title]))
        extra = "" if chapter.include else "  (left out)"
        lines.append(f"  {number:>3}  {name:<60} {chapter.words:>7,} words{extra}")
    if ebook.warnings:
        lines.append("\nWarnings:")
        lines.extend(f"  - {warning}" for warning in ebook.warnings)
    return "\n".join(lines)


def main(arguments: list[str] | None = None) -> int:
    """Look inside one EPUB and say what was found. Returns the exit code."""
    parser = argparse.ArgumentParser(
        prog="python -m backend.epub",
        description="Read an EPUB the way the upload page does, and say what's in it.",
    )
    parser.add_argument("path", help="the .epub file")
    parser.add_argument(
        "--chapter", type=int, help="print this chapter's HTML (1 is the first)"
    )
    args = parser.parse_args(arguments)

    try:
        ebook = read_epub(args.path)
    except (EpubError, OSError) as error:
        print(f"Can’t read {args.path}. {error}", file=sys.stderr)
        return 1

    if args.chapter is None:
        print(describe(ebook))
        return 0
    if not 1 <= args.chapter <= len(ebook.chapters):
        print(f"It has {len(ebook.chapters)} chapters.", file=sys.stderr)
        return 1
    print(ebook.chapters[args.chapter - 1].html)
    return 0


if __name__ == "__main__":
    sys.exit(main())
