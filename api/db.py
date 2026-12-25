from collections.abc import Iterator

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str


engine = create_engine(
    Settings().database_url,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 5},
)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
