from flask import Flask
from markupsafe import escape

app = Flask(__name__)

@app.route("/")
def home():
    return "<h1>Hello from Flask! <i>My auth app is alive.</i></h1>"

@app.route("/hello/<name>")
def hello(name):
    return f"<p>Hello, {escape(name)}!</p>"

@app.route("/secret")
def secret():
    return "<p>Nothing to see here.</p>", 403


if __name__ == "__main__":
    app.run(debug=True)

if __name__ == "__main__":
    app.run(debug=True)