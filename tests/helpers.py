def get_csrf_token(client, page):
    """Visit a page so the app creates a CSRF token, then read it from the session."""
    client.get(page)
    with client.session_transaction() as sess:
        return sess["csrf_token"]


def signup(client, username, password):
    token = get_csrf_token(client, "/signup")
    return client.post(
        "/signup",
        data={"username": username, "password": password, "csrf_token": token},
    )


def login(client, username, password):
    token = get_csrf_token(client, "/login")
    return client.post(
        "/login",
        data={"username": username, "password": password, "csrf_token": token},
    )