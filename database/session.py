from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL

from .settings import get_database_url


def create_database_engine(url: URL) -> Engine:
    # Phiên PostgreSQL luôn ở UTC để timestamptz đọc ra cùng múi giờ với utc_now() của các service.
    return create_engine(url, pool_pre_ping=True, connect_args={"options": "-c timezone=UTC"})


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_database_engine(get_database_url())
