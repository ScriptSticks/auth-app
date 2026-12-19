import sqlite3

import db
from helpers import signup, login, get_csrf_token


def get_login_events():
    """Return every row in login_events, oldest first."""
    conn = sqlite3.connect(db.DATABASE)
    conn.row_factory = sqlite3.Row
    events = conn.execute("SELECT * FROM login_events ORDER BY id").fetchall()
    conn.close()
    return events

def test_successful_login_is_recorded(client):
    signup(client, "alice", "correct-horse-42")
    login(client, "alice", "correct-horse-42")

    events = get_login_events()
    assert len(events) == 1
    assert events[0]["succeeded"] == 1
    assert events[0]["ip_address"] == "127.0.0.1"


def test_wrong_password_is_recorded_as_failed(client):
    signup(client, "alice", "correct-horse-42")
    login(client, "alice", "wrong-password")

    events = get_login_events()
    assert len(events) == 1
    assert events[0]["succeeded"] == 0

def test_unknown_username_is_not_recorded(client):
    response = login(client, "nobody", "some-password")

    assert response.headers["Location"] == "/login"
    assert get_login_events() == []


def test_spoofed_x_forwarded_for_is_ignored(client):
    signup(client, "alice", "correct-horse-42")
    token = get_csrf_token(client, "/login")

    client.post(
        "/login",
        data={"csrf_token": token, "username": "alice", "password": "correct-horse-42"},
        headers={"X-Forwarded-For": "203.0.113.7"},
    )

    events = get_login_events()
    assert len(events) == 1
    assert events[0]["ip_address"] == "127.0.0.1"

