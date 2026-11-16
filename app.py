from flask import Flask, render_template

app = Flask(__name__)


@app.route("/")
@app.route("/inicio")
def landing_page():
    return render_template("landingPage.html")


@app.route("/login")
def login():
    return render_template("login.html")


if __name__ == "__main__":
    app.run(debug=True)