from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session

from database.session import get_engine
from database.transactions import begin_read, begin_write


@contextmanager
def transaction(*, write: bool = False) -> Iterator[Session]:
    with Session(get_engine(), expire_on_commit=False) as session:
        try:
            if write:
                begin_write(session, "settlement")
            else:
                begin_read(session)
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
