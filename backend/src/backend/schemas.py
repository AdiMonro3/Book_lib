from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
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


class UserRead(CamelModel):
    """An account, as the API shows it. There is no password field, on purpose."""

    id: int
    name: str
    email: str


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
