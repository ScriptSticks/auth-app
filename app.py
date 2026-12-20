import os
import sqlite3
import secrets
import click

from functools import wraps
from flask import Flask, flash, redirect, render_template, request, url_for, session, abort, g
from werkzeug.security import check_password_hash, generate_password_hash


from db import close_db, get_db

app = Flask(__name__)
MIN_PASSWORD_LENGTH = 8

def get_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


app.jinja_env.globals["csrf_token"] = get_csrf_token

@app.before_request
def check_csrf_token():
    if request.method == "POST":
        sent_token = request.form.get("csrf_token", "")
        real_token = session.get("csrf_token", "")
        if not real_token or not secrets.compare_digest(sent_token.encode(), real_token.encode()):
            abort(400, "Missing or invalid CSRF token. Go back, refresh the page and try again.")

@app.before_request
def load_logged_in_user():
    """Load the logged-in user's row from the database into g.user.

    The cookie only says WHICH user this is. Everything else
    (username, and later role) comes fresh from the database.
    """
    g.user = None
    user_id = session.get("user_id")
    if user_id is None:
        return

    user = get_db().execute(
        "SELECT id, username, created_at, session_version, role FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()

    if user is None or user["session_version"] != session.get("session_version"):
        session.clear()
        return

    g.user = user

def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            flash("You must be logged in to access this page.")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped_view

def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            flash("You must be logged in to access this page.")
            return redirect(url_for("login"))
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped_view
  
app.secret_key = os.environ.get("SECRET_KEY")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE") == "1"
DEBUG_MODE = os.environ.get("FLASK_DEBUG") == "1"

if not app.secret_key:
    raise RuntimeError("SECRET_KEY environment variable not set. Please set it in your environment.")

# After every request, Flask will call close_db to tidy up the connection.
app.teardown_appcontext(close_db)

@app.route("/")
def index():
    if g.user:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

def username_errors(username):
    """Checks a username, and returns a list of problems, an empty list means everything is OK."""
    errors = []
    if not username:
        errors.append("Please choose a username!")
    elif len(username) < 3 or len(username) > 20:
        errors.append("Username must be between 3 and 20 characters long.")
    elif not username.replace("_", "").isalnum():
        errors.append("Username can only contain letters, numbers, and underscores.")
    return errors

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        if len(password) < MIN_PASSWORD_LENGTH:
            flash(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.", "error")
            return redirect(url_for("signup"))
        
        password_hash = generate_password_hash(password)

        errors = username_errors(username)

        if not password:
            errors.append("Please choose a password.")

        if errors:
            for error in errors:
                flash(error, "error")
            return render_template("signup.html", username=username)
        db = get_db()
        try:
            db.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, password_hash),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash("That username is already taken. Please choose another.", "error")
            return render_template("signup.html", username=username)
        
        flash(f"Account for {username} created. You can login now.", "success")
        return redirect(url_for("login"))
    
    return render_template("signup.html")

def record_login(user_id, succeeded):
    """Save one sign-in attempt for this user."""
    # remote_addr is the address that really connected to us.
    # Never read the IP from a header: the client can write anything there.
    ip_address = request.remote_addr
    user_agent = request.headers.get("User-Agent", "")[:300]

    db = get_db()
    db.execute(
        "INSERT INTO login_events (user_id, succeeded, ip_address, user_agent)"
        " VALUES (?, ?, ?, ?)",
        (user_id, succeeded, ip_address, user_agent),
    )
    db.commit()

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Please enter your username and password.")
            return redirect(url_for("login"))

        db = get_db()
        user = db.execute(
            "SELECT id, username, password_hash, session_version FROM users WHERE username = ?",
            (username,),
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            if user is not None:
                record_login(user["id"], False)
            flash("Invalid username or password.")
            return redirect(url_for("login"))

        record_login(user["id"], True)

        session.clear()
        session["user_id"] = user["id"]
        session["session_version"] = user["session_version"]

        flash(f"Welcome back, {user['username']}!")
        return redirect(url_for("dashboard"))

    return render_template("login.html")

@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", username=g.user["username"])

@app.route("/account")
@login_required
def account():
    return render_template("account.html")

@app.route("/account/username", methods=["POST"])
@login_required
def change_username():
    new_username = request.form.get("new_username", "").strip().lower()

    errors = username_errors(new_username)
    if errors:
        for error in errors:
            flash(error, "error")
        return redirect(url_for("account"))

    db = get_db()
    try:
        # Who you are comes from the session (g.user), never from the form.
        db.execute(
            "UPDATE users SET username = ? WHERE id = ?",
            (new_username, g.user["id"]),
        )
        db.commit()
    except sqlite3.IntegrityError:
        flash("That username is already taken. Please choose another.", "error")
        return redirect(url_for("account"))

    flash("Your username has been updated.", "success")
    return redirect(url_for("account"))


@app.route("/account/password", methods=["POST"])
@login_required
def change_password():
    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    db = get_db()
    user = db.execute(
        "SELECT password_hash FROM users WHERE id = ?", (g.user["id"],)
    ).fetchone()

    if not check_password_hash(user["password_hash"], current_password):
        flash("Your current password is incorrect.", "error")
        return redirect(url_for("account"))

    if len(new_password) < MIN_PASSWORD_LENGTH:
        flash(f"New password must be at least {MIN_PASSWORD_LENGTH} characters long.", "error")
        return redirect(url_for("account"))

    if new_password != confirm_password:
        flash("The two new passwords do not match.", "error")
        return redirect(url_for("account"))

    db.execute(
        "UPDATE users SET password_hash = ?, session_version = session_version + 1 WHERE id = ?",
        (generate_password_hash(new_password), g.user["id"]),
    )
    db.commit()

    new_version = db.execute(
        "SELECT session_version FROM users WHERE id = ?", (g.user["id"],)
    ).fetchone()["session_version"]
    session["session_version"] = new_version

    flash("Password changed. Any other devices have been signed out.", "success")
    return redirect(url_for("account"))

def describe_browser(user_agent):
    """Turn a long User-Agent into something like 'Chrome on Windows'."""
    browser = "Unknown browser"
    if "Edg" in user_agent:
        browser = "Edge"
    elif "Firefox" in user_agent:
        browser = "Firefox"
    elif "Chrome" in user_agent:
        browser = "Chrome"
    elif "Safari" in user_agent:
        browser = "Safari"

    system = "unknown system"
    if "Windows" in user_agent:
        system = "Windows"
    elif "Android" in user_agent:
        system = "Android"
    elif "iPhone" in user_agent:
        system = "iPhone"
    elif "Mac OS" in user_agent:
        system = "Mac"
    elif "Linux" in user_agent:
        system = "Linux"

    return f"{browser} on {system}"


app.jinja_env.globals["describe_browser"] = describe_browser

@app.route("/account/activity")
@login_required
def activity():
    """Show the logged-in user's own recent sign-ins."""
    # Whose history? Always g.user, never an id sent by the browser.
    events = get_db().execute(
        "SELECT created_at, ip_address, user_agent, succeeded"
        " FROM login_events WHERE user_id = ?"
        " ORDER BY id DESC LIMIT 20",
        (g.user["id"],),
    ).fetchall()
    return render_template("activity.html", events=events)

    
@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("login"))

@app.route("/admin/users")
@admin_required
def admin_users():
    """List every user. Admins only."""
    users = get_db().execute(
        "SELECT id, username, role, created_at FROM users ORDER BY id"
    ).fetchall()
    return render_template("admin_users.html", users=users)

@app.cli.command("make-admin")
@click.argument("username")
def make_admin(username):
    """Give USERNAME the admin role."""
    username = username.strip().lower()

    db = get_db()
    result = db.execute(
        "UPDATE users SET role = 'admin' WHERE username = ?", (username,)
    )
    db.commit()

    if result.rowcount == 0:
        raise click.ClickException(f"No user called {username}.")
    click.echo(f"{username} is now an admin.")

if __name__ == "__main__":
    app.run(debug=DEBUG_MODE)
