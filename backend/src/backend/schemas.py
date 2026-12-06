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
