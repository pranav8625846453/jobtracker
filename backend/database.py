from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import StaticPool

from .config import DATABASE_URL as CONFIGURED_DATABASE_URL


DATABASE_URL = (
    make_url(CONFIGURED_DATABASE_URL)
    if CONFIGURED_DATABASE_URL
    else URL.create(
        "sqlite",
        database=str(Path(__file__).resolve().with_name("job_tracker.db")),
    )
)
connect_args = {"check_same_thread": False} if DATABASE_URL.get_backend_name() == "sqlite" else {}
engine_kwargs = {"connect_args": connect_args}
if (
    DATABASE_URL.get_backend_name() == "sqlite"
    and (DATABASE_URL.database is None or DATABASE_URL.database == ":memory:")
):
    engine_kwargs["poolclass"] = StaticPool

engine = create_engine(DATABASE_URL, **engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()