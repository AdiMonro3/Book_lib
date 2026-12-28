from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.config import settings

# pool_pre_ping: before reusing a connection, check it still works. Neon closes
# connections while its database sleeps (after 5 idle minutes), and without the check
# the first request after a quiet spell would fail.
engine = create_engine(settings.db_url, pool_pre_ping=True)


def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
