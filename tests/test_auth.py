import os
import sqlite3

from helpers import get_csrf_token, login, signup
# app.py refuses to start without SECRET_KEY (Lesson 9),
# so we set a throwaway one BEFORE importing the app.

import pytest

import db
from app import app


# ---------- Fixture: a fresh app + empty database for every test ----------

@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test.db"
    monkeypatch.setattr(db, "DATABASE", str(test_db))
    db.init_db()

    app.config["TESTING"] = True
    return app.test_client()


# ---------- Helpers: do what a real user does ----------

def get_csrf_token(client, page):
    client.get(page)
    with client.session_transaction() as sess:
        return sess["csrf_token"]


def signup(client, username, password):
    token = get_csrf_token(client, "/signup")
    return client.post(
        "/signup",
        data={"csrf_token": token, "username": username, "password": password},
    )


def login(client, username, password):
    token = get_csrf_token(client, "/login")
    return client.post(
        "/login",
        data={"csrf_token": token, "username": username, "password": password},
    )


# ---------- The tests ----------

def test_signup_page_loads(client):
    response = client.get("/signup")
    assert response.status_code == 200
    assert b'name="csrf_token"' in response.data


def test_signup_creates_user(client):
    response = signup(client, "alice", "correct-horse-42")

    assert response.status_code == 302
    assert response.headers["Location"] == "/login"

    conn = sqlite3.connect(db.DATABASE)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT username, password_hash FROM users WHERE username = ?",
        ("alice",),
    ).fetchone()
    conn.close()

    assert row is not None
    assert row["password_hash"] != "correct-horse-42"


def test_duplicate_signup_fails(client):
    signup(client, "alice", "correct-horse-42")
    response = signup(client, "alice", "another-password-9")

    assert response.status_code == 200
    assert b"already taken" in response.data


def test_login_with_correct_password_works(client):
    signup(client, "alice", "correct-horse-42")
    response = login(client, "alice", "correct-horse-42")

    assert response.status_code == 302
    assert response.headers["Location"] == "/dashboard"


def test_login_with_wrong_password_fails(client):
    signup(client, "alice", "correct-horse-42")
    response = login(client, "alice", "wrong-password")

    assert response.headers["Location"] == "/login"
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_dashboard_redirects_when_logged_out(client):
    response = client.get("/dashboard")

    assert response.status_code == 302
    assert response.headers["Location"] == "/login"


def test_post_without_csrf_token_is_rejected(client):
    response = client.post(
        "/login",
        data={"username": "alice", "password": "correct-horse-42"},
    )
    assert response.status_code == 400


def test_session_stores_only_user_id(client):
    signup(client, "alice", "password123")
    login(client, "alice", "password123")
    with client.session_transaction() as sess:
        assert "user_id" in sess
        assert "username" not in sess


def test_deleted_user_is_logged_out(client):
    signup(client, "alice", "password123")
    login(client, "alice", "password123")

    # Delete alice straight from the test database, behind the app's back.
    conn = sqlite3.connect(db.DATABASE)
    conn.execute("DELETE FROM users WHERE username = ?", ("alice",))
    conn.commit()
    conn.close()

    response = client.get("/dashboard")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
    with client.session_transaction() as sess:
        assert "user_id" not in sess