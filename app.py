from flask import Flask, redirect, render_template, url_for
from markupsafe import escape
app = Flask(__name__)

@app.route("/")
def home():
    # For now the home page just sends visitors to the login page.
    return redirect(url_for("login"))


@app.route("/signup")
def signup():
    return render_template("signup.html")


@app.route("/login")
def login():
    return render_template("login.html")

if __name__ == "__main__":
    app.run(debug=True)
