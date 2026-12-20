import sqlite3

import db
from app import app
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

# ---------- Lesson 17: the Recent sign-ins page ----------

def login_with_browser(client, username, password, user_agent):
    """Log in while claiming to be a particular browser."""
    token = get_csrf_token(client, "/login")
    return client.post(
        "/login",
        data={"csrf_token": token, "username": username, "password": password},
        headers={"User-Agent": user_agent},
    )


def set_up_alice_and_bob(client):
    """Sign both in from different browsers. `client` ends up logged in as alice."""
    signup(client, "alice", "correct-horse-42")
    signup(client, "bob", "battery-staple-7")

    bobs_browser = app.test_client()
    login_with_browser(bobs_browser, "bob", "battery-staple-7", "BobPhone")
    login_with_browser(client, "alice", "correct-horse-42", "AliceLaptop")


def get_user_id(username):
    """Look up a user's id directly in the test database."""
    conn = sqlite3.connect(db.DATABASE)
    row = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return row[0]


def test_activity_requires_login(client):
    response = client.get("/account/activity")
    assert response.status_code == 302
    assert response.headers["Location"] == "/login"


def test_user_sees_only_their_own_sign_ins(client):
    set_up_alice_and_bob(client)

    page = client.get("/account/activity")

    assert page.status_code == 200
    assert b"AliceLaptop" in page.data
    assert b"BobPhone" not in page.data


def test_user_id_in_url_is_ignored(client):
    set_up_alice_and_bob(client)
    bob_id = get_user_id("bob")

    page = client.get(f"/account/activity?user_id={bob_id}")

    assert b"AliceLaptop" in page.data
    assert b"BobPhone" not in page.data


def test_script_in_user_agent_is_escaped(client):
    signup(client, "alice", "correct-horse-42")
    login_with_browser(client, "alice", "correct-horse-42", "<script>alert(1)</script>")

    page = client.get("/account/activity")

    assert b"<script>alert(1)</script>" not in page.data
    assert b"&lt;script&gt;alert(1)&lt;/script&gt;" in page.data

