import os

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import DeclarativeBase, Session


class Base(DeclarativeBase):
    pass


url = URL.create(
    "postgresql+psycopg",
    username="postgres",
    password=os.environ["POSTGRES_PASSWORD"],
    host=os.getenv("POSTGRES_HOST", "localhost"),
    port=int(os.getenv("POSTGRES_PORT", "5432")),
    database=os.getenv("POSTGRES_DB", "access"),
)
engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3})


def get_db():
    with Session(engine, expire_on_commit=False) as db:
        yield db
