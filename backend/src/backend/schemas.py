from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    HttpUrl,
    StringConstraints,
    UrlConstraints,
)
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class CoverStyle(CamelModel):
    bg: str
    ink: str
    lines: list[str]
    title_size: float = 25


class BookRead(CamelModel):
    id: str
    title: str
    author: str
    genre: str
    year: int
    cover_url: str | None = None
    cover: CoverStyle
    # A few sentences about the book, from its EPUB. None until its text is published.
    description: str | None = None
    # How many chapters can be read: 0 means "Not available to read yet".
    chapter_count: int = 0
    # True once the reading companion has been prepared for this book.
    ai_ready: bool = False


class BookList(CamelModel):
    books: list[BookRead]
    total: int
    genre_counts: dict[str, int]


class GenreRead(CamelModel):
    slug: str
    label: str


class HealthStatus(CamelModel):
    status: str
    database: str


class ErrorMessage(CamelModel):
    """The shape of every error FastAPI sends back: {"detail": "Book not found"}."""

    detail: str


# A name, with spaces at either end removed first, so "   " counts as empty.
Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]

# A real-looking email address, then lowercased, so Ada@X.com and ada@x.com match.
Email = Annotated[EmailStr, AfterValidator(str.lower)]


class SignUp(CamelModel):
    """What the Join page sends to create an account."""

    name: Name
    email: Email
    password: str = Field(min_length=8, max_length=128)


class LogIn(CamelModel):
    """What the Log in page sends."""

    email: Email
    # No minimum: at login we only check whether the password is right.
    password: str = Field(max_length=128)


# What an account may do: every account is a reader; a publisher may also upload covers.
Role = Literal["reader", "publisher"]


class UserRead(CamelModel):
    """An account, as the API shows it. There is no password field, on purpose."""

    id: int
    name: str
    email: str
    role: Role
    # Admins review the applications to become a publisher.
    is_admin: bool


# A shelf's name, with spaces at either end removed first, so "   " counts as empty.
ShelfName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)
]


class ShelfIn(CamelModel):
    """What the page sends to create a shelf, or to rename one."""

    name: ShelfName


class ShelfRead(CamelModel):
    """One of your shelves, with the ids of the books on it."""

    id: int
    name: str
    book_ids: list[str]


# ---- Becoming a publisher ----

ApplicationStatus = Literal["pending", "approved", "rejected"]


def empty_is_none(value):
    """An empty box on the form means "no website", not an invalid one."""
    return value or None


# A link to the publisher's own site: http:// or https://, at most 200 characters.
Website = Annotated[
    Annotated[HttpUrl, UrlConstraints(max_length=200)] | None,
    BeforeValidator(empty_is_none),
]


class ApplicationIn(CamelModel):
    """What the "Become a publisher" form sends."""

    house_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]
    website: Website = None
    # How an admin can check that they really are this publisher.
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]
    # The books they publish: at least one.
    book_ids: list[str] = Field(min_length=1, max_length=50)


class BookChoice(CamelModel):
    """A book on the application form. `available` is false if it already has a publisher."""

    id: str
    title: str
    author: str
    year: int
    available: bool


class RequestedBook(CamelModel):
    """A book an application asks for."""

    id: str
    title: str
    author: str


class ApplicationRead(CamelModel):
    """An application, as its applicant sees it."""

    id: int
    house_name: str
    website: str | None
    message: str
    books: list[RequestedBook]
    status: ApplicationStatus
    # Why it was rejected. Empty unless it was.
    reason: str | None
    created_at: datetime
    decided_at: datetime | None


class AccountBrief(CamelModel):
    """Just enough about an account to know who it is."""

    id: int
    name: str
    email: str


class ReviewBook(RequestedBook):
    """A requested book, for the admin: who publishes it now (None if nobody)."""

    publisher: AccountBrief | None


class ApplicationReview(CamelModel):
    """An application, as an admin sees it on the review page."""

    id: int
    applicant: AccountBrief
    house_name: str
    website: str | None
    message: str
    books: list[ReviewBook]
    status: ApplicationStatus
    reason: str | None
    created_at: datetime
    decided_at: datetime | None
    decided_by: AccountBrief | None


class RejectIn(CamelModel):
    """Why an application is rejected. The applicant sees it."""

    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]


# ---- Books from EPUBs ----

UploadStatus = Literal["draft", "submitted", "published", "rejected"]


def none_if_empty(value):
    """A box left empty on the form means "nothing", not an empty title."""
    if isinstance(value, str) and not value.strip():
        return None
    return value


def text_up_to(length: int):
    """Text with spaces at either end removed, at most `length` characters, or None if empty."""
    return Annotated[
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=length)]
        | None,
        BeforeValidator(none_if_empty),
    ]


class UploadDetails(CamelModel):
    """What the EPUB says about the book, as corrected by hand."""

    title: str | None
    author: str | None
    # The year the book was first published: the EPUB's own date is the ebook's.
    year: int | None
    # One of the genre slugs, like "romance".
    genre: str | None
    description: str | None
    language: str | None
    # Use the EPUB's cover image for the book (instead of the drawn one, or its old cover).
    use_cover: bool
    # Read from the EPUB, to help check the rest. They can't be changed.
    identifier: str | None
    subjects: list[str]
    ebook_date: str | None


class UploadChapter(CamelModel):
    """One chapter found in the EPUB. Ticked ones (include) become the book's chapters."""

    # 1 for the first one found. Its text is at /api/uploads/{id}/chapters/{position}.
    position: int
    label: str | None
    title: str | None
    part: str | None
    words: int
    include: bool


class UploadChapterText(UploadChapter):
    """One chapter found in the EPUB, with its text, to preview it."""

    html: str


class UploadRead(CamelModel):
    """An upload, as its uploader (or an admin) sees it on the review page."""

    id: int
    status: UploadStatus
    original_name: str
    uploader: AccountBrief
    # The existing book it's for (or, once published, the book it went into). None: a new book.
    book: RequestedBook | None
    details: UploadDetails
    chapters: list[UploadChapter]
    warnings: list[str]
    cover_url: str | None
    # What must be fixed before it can be submitted or published. Empty when it's ready.
    problems: list[str]
    # A book already on Shelf with the same title, which the uploader may add this text to.
    suggested_book: RequestedBook | None
    reason: str | None
    created_at: datetime
    submitted_at: datetime | None
    decided_at: datetime | None
    decided_by: AccountBrief | None


class UploadBrief(CamelModel):
    """An upload in a list: enough to recognise it and see how it's going."""

    id: int
    status: UploadStatus
    title: str | None
    author: str | None
    original_name: str
    uploader: AccountBrief
    book: RequestedBook | None
    # How many chapters are ticked.
    chapter_count: int
    cover_url: str | None
    reason: str | None
    created_at: datetime
    submitted_at: datetime | None
    decided_at: datetime | None


class DetailsPatch(CamelModel):
    """Corrections to an upload's details. Only the fields sent are changed."""

    title: text_up_to(200) = None
    author: text_up_to(200) = None
    year: int | None = Field(default=None, ge=1, le=9999)
    genre: str | None = None
    description: text_up_to(3000) = None
    language: text_up_to(35) = None
    use_cover: bool | None = None


class ChapterPatch(CamelModel):
    """Tick or untick a chapter, and correct its title."""

    include: bool
    title: text_up_to(200) = None


class UploadPatch(CamelModel):
    """What the review page saves. Only the parts sent are changed."""

    details: DetailsPatch | None = None
    # The existing book this is the text of, or null for a new book.
    book_id: str | None = None
    # One for every chapter found, in the same order.
    chapters: list[ChapterPatch] | None = None


# ---- Reading ----


class ChapterInfo(CamelModel):
    """One chapter in a book's contents."""

    position: int
    label: str | None
    title: str | None
    part: str | None
    words: int


class BookContents(CamelModel):
    """A book and its chapters, for the reading room's contents list."""

    book: BookRead
    chapters: list[ChapterInfo]
    total_words: int


class ChapterText(ChapterInfo):
    """One chapter to read, with what the reading room needs to say how far in it is."""

    # Safe HTML: only plain tags like <p> and <em>, with no attributes.
    html: str
    words_before: int
    total_words: int
    chapter_count: int


class PlaceIn(CamelModel):
    """Where you are in a book: a chapter (1 is the first) and a paragraph (0 is the first)."""

    chapter: int = Field(ge=1, le=10_000)
    paragraph: int = Field(ge=0, le=100_000)


class ReadingPlace(CamelModel):
    """Where you stopped in one book."""

    book_id: str
    chapter: int
    paragraph: int
    updated_at: datetime


class ContinueReading(CamelModel):
    """A book you've started, for "Continue reading"."""

    book: BookRead
    chapter: int
    paragraph: int
    # The chapter's title, or its label if it has none ("Chapter I").
    chapter_name: str
    # How much of the book comes before your place, from 0 to 100.
    percent: int
    updated_at: datetime


class BookmarkIn(PlaceIn):
    """A paragraph to bookmark."""

    book_id: str


class BookmarkRead(CamelModel):
    id: int
    book_id: str
    chapter: int
    paragraph: int
    excerpt: str
    chapter_name: str
    created_at: datetime


# ---- The reading companion ----


class CompanionPlace(CamelModel):
    """The spoiler line: the last paragraph the reader has seen to its end. The companion
    uses nothing after it. paragraph -1 means they haven't finished a paragraph of this
    chapter yet."""

    chapter: int = Field(ge=1, le=10_000)
    paragraph: int = Field(ge=-1, le=100_000)


class AskIn(CompanionPlace):
    """A question about the book, from a reader at this place."""

    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]


class LoreEntry(CamelModel):
    """Someone or something on the lore map, as far as the reader knows them."""

    key: str
    name: str
    kind: Literal["person", "place", "group", "thing"]
    # Their other names the reader has come across.
    aliases: list[str]
    # How many facts the reader knows about them: bigger on the map.
    facts: int
    first_chapter: int


class LoreLinkRead(CamelModel):
    """A line on the map. It reads source label target: "Jane" "is the sister of" "Elizabeth"."""

    source: str
    target: str
    label: str
    kind: Literal["relation", "identity"]
    chapter: int


class LoreMap(CamelModel):
    entries: list[LoreEntry]
    links: list[LoreLinkRead]


class LoreFactRead(CamelModel):
    text: str
    chapter: int
    paragraph: int


class LoreCardLink(CamelModel):
    """One of an entry's links, seen from its own side: "is the sister of" Elizabeth."""

    key: str
    name: str
    label: str
    kind: Literal["relation", "identity"]
    # "out": this entry, label, the other. "in": the other, label, this entry.
    direction: Literal["out", "in"]
    chapter: int


class LoreCard(CamelModel):
    """Everything the reader knows about one entry by their place."""

    key: str
    name: str
    kind: Literal["person", "place", "group", "thing"]
    aliases: list[str]
    first_chapter: int
    first_paragraph: int
    facts: list[LoreFactRead]
    links: list[LoreCardLink]
