import os

# Set before importing the app so tests never use the database in .env.
# Port 1 has no server, so the default engine always fails to connect.
os.environ["DATABASE_URL"] = "postgresql+psycopg://test@127.0.0.1:1/test"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from db import Settings, get_session
from main import app

client = TestClient(app)


def test_health_ok():
    app.dependency_overrides[get_session] = lambda: Session(create_engine("sqlite://"))
    try:
        response = client.get("/health")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_database_down():
    assert client.get("/health").status_code == 503


def test_settings_ignore_other_env_keys(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("ALPACA_KEY_ID=example\n")
    Settings(_env_file=env_file)
