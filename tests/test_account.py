import sqlite3

import db
from helpers import signup, login, get_csrf_token


def get_user(username):
    """Look a user up directly in the test database. Returns a row or None."""
    conn = sqlite3.connect(db.DATABASE)
    conn.row_factory = sqlite3.Row
    user = conn.execute(
        "SELECT id, username FROM users WHERE username = ?", (username,)
    ).fetchone()
    conn.close()
    return user

def change_username(client, new_username, extra_fields=None):
    """Submit the change-username form, like a browser (or Burp) would."""
    token = get_csrf_token(client, "/account")
    data = {"csrf_token": token, "new_username": new_username}
    if extra_fields:
        data.update(extra_fields)
    return client.post("/account/username", data=data)

def test_account_page_requires_login(client):
    response = client.get("/account")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_change_username_works(client):
    signup(client, "alice", "password123")
    login(client, "alice", "password123")

    response = change_username(client, "alice_new")

    assert response.status_code == 302
    assert get_user("alice_new") is not None
    assert get_user("alice") is None
    # The nav reads g.user, so the new name shows on the very next page.
    page = client.get("/dashboard")
    assert b"alice_new" in page.data

def test_change_username_to_taken_name_fails(client):
    signup(client, "alice", "password123")
    signup(client, "bob", "password123")
    login(client, "bob", "password123")

    change_username(client, "alice")

    page = client.get("/account")
    assert b"already taken" in page.data
    assert get_user("bob") is not None


def test_change_username_rejects_invalid_name(client):
    signup(client, "bob", "password123")
    login(client, "bob", "password123")

    change_username(client, "b!")

    assert get_user("bob") is not None
    assert get_user("b!") is None

def test_tampered_user_id_cannot_rename_someone_else(client):
    signup(client, "alice", "password123")
    signup(client, "bob", "password123")
    alice_id = get_user("alice")["id"]
    login(client, "bob", "password123")

    # Bob adds a forged user_id field, exactly like the Burp attack.
    change_username(client, "hacked", extra_fields={"user_id": alice_id})

    assert get_user("alice") is not None          # alice is untouched
    assert get_user("hacked")["id"] != alice_id   # only bob's row changed