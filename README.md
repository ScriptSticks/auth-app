# auth-app

A small sign-up and login web app built with Python, Flask and SQLite.
I built it step by step to understand how authentication works, and how to test it. In the near future, I'll expand on this project and add more features to it and expand the test scope to include BAC, BOLA, Directory Traversal and other attacks. Once I'm done, I'll then release a vulnerable version of whatever I built so security researchers and learners can use this for testing purposes.

## Stack

- Python 3.12 and Flask
- SQLite (Python's built-in sqlite3 module, plain SQL)
- Jinja2 templates, plain HTML and CSS
- pytest for tests

## How to run it
```powershell
git clone https://github.com/scriptsticks/auth-app.git
cd auth-app
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
```

Create the database once (see db.py for init_db), then start the app:

```powershell
flask --app app run
```
Open http://127.0.0.1:5000/signup in your browser.