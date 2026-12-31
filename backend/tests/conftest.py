import os
import tempfile

# Set before the app is imported, so tests never touch real data or a real API key.
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(prefix="sahayak-test-"), "test.db")
os.environ["LLM_API_KEY"] = ""
os.environ["GROQ_API_KEY"] = ""
os.environ["SESSIONS_PER_HOUR"] = "1000"

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.security import limiter


@pytest.fixture(scope="session")
def server():
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def client(server):
    """A client with its own fresh, empty session."""
    limiter.reset()
    token = server.post("/api/session").json()["token"]
    server.headers["Authorization"] = f"Bearer {token}"
    yield server
    server.headers.pop("Authorization", None)


@pytest.fixture
def session_id():
    db.init()
    return db.resolve_session(db.create_session())
