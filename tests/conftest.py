import os

# Must be set BEFORE importing app, because app.py refuses to start without it.
os.environ["SECRET_KEY"] = "test-secret-key"

import pytest

import db
from app import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATABASE", str(tmp_path / "test.db"))
    db.init_db()
    app.config["TESTING"] = True
    return app.test_client()