import os
import sqlite3
from flask import g

# Build full paths from the folder this file lives in, so the
# database lands in auth-app/ no matter where you run Python from.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "auth.db")
SCHEMA = os.path.join(BASE_DIR, "schema.sql")

def get_db():
    """Return this request's database connection, opening it if needed."""
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

def close_db(error=None):
    """Close this request's connection, if one was opened."""
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    """Create a fresh, empty database from schema.sql."""
    conn = sqlite3.connect(DATABASE)
    with open(SCHEMA, encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.close()


if __name__ == "__main__":
    init_db()
    print(f"Database created at {DATABASE}")