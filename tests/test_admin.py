from app import app
from helpers import signup, login


def make_admin(username):
    """Run our make-admin command, as if we typed it in PowerShell."""
    return app.test_cli_runner().invoke(args=["make-admin", username])

def test_admin_page_redirects_when_logged_out(client):
    response = client.get("/admin/users")

    assert response.status_code == 302
    assert response.headers["Location"] == "/login"


def test_normal_user_gets_403(client):
    signup(client, "bob", "battery-staple-7")
    login(client, "bob", "battery-staple-7")

    response = client.get("/admin/users")

    assert response.status_code == 403
    assert b'href="/admin/users"' not in client.get("/dashboard").data

def test_admin_sees_the_user_list(client):
    signup(client, "alice", "correct-horse-42")
    signup(client, "bob", "battery-staple-7")
    make_admin("alice")
    login(client, "alice", "correct-horse-42")

    response = client.get("/admin/users")

    assert response.status_code == 200
    assert b"<td>bob</td>" in response.data
    assert b'href="/admin/users"' in client.get("/dashboard").data


def test_make_admin_rejects_unknown_username(client):
    result = make_admin("nobody")

    assert result.exit_code == 1
    assert "No user called nobody." in result.output

