import base64
import hashlib
import hmac
import json
import os
import sqlite3
import time
from pathlib import Path

from flask import Flask, g, render_template, request, redirect, url_for, session, flash, make_response

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "challenge.db"
FLAG = os.environ.get("FLAG", "CRCTF{order_by_blind_sqli_to_forge_the_promotion_token}")
INVITE_KEY = os.environ.get("INVITE_KEY", "violet-alpaca-4815162342")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def b64u_decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def make_token(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    body = b64u(raw)
    sig = hmac.new(INVITE_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def verify_token(token: str):
    try:
        body, sig = token.split(".", 1)
        good = hmac.new(INVITE_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(good, sig):
            return None
        return json.loads(b64u_decode(body))
    except Exception:
        return None


def init_db():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.executescript(
        """
        DROP TABLE IF EXISTS users;
        DROP TABLE IF EXISTS public_notes;
        DROP TABLE IF EXISTS settings;

        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        );

        CREATE TABLE public_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            teaser TEXT NOT NULL
        );

        CREATE TABLE settings (
            name TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """
    )
    cur.execute("INSERT INTO users(username, password, role) VALUES (?, ?, ?)", ("guest", "guest", "intern"))
    # The admin password is intentionally random. The intended path is not password cracking.
    cur.execute("INSERT INTO users(username, password, role) VALUES (?, ?, ?)", ("admin", os.urandom(16).hex(), "admin"))
    # Titles are intentionally arranged so title-order and id-order are visibly different.
    notes = [
        ("Zebra Rollout", "Last created note, first by numeric id."),
        ("Alpha Welcome", "First by title. Useful for comparing sort behavior."),
        ("Coffee Budget", "Interns keep asking for more coffee."),
        ("Debug Cleanup", "The old report builder accepted flexible sort expressions."),
        ("Launch Prep", "Private data must never be stored in public notes."),
    ]
    cur.executemany("INSERT INTO public_notes(title, teaser) VALUES (?, ?)", notes)
    cur.execute("INSERT INTO settings(name, value) VALUES (?, ?)", ("invite_key", INVITE_KEY))
    cur.execute("INSERT INTO settings(name, value) VALUES (?, ?)", ("token_format", "base64url(json).hmac_sha256_hex"))
    con.commit()
    con.close()


@app.route("/")
def index():
    if session.get("user"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT username, role FROM users WHERE username = ? AND password = ?",
            (username, password),
        ).fetchone()
        if user:
            session["user"] = user["username"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
def dashboard():
    if not session.get("user"):
        return redirect(url_for("login"))
    token = make_token({"user": session.get("user"), "role": "intern", "iat": int(time.time())})
    return render_template("dashboard.html", user=session.get("user"), role=session.get("role"), token=token)


@app.route("/search")
def search():
    if not session.get("user"):
        return redirect(url_for("login"))

    q = request.args.get("q", "")
    sort = request.args.get("sort", "title")
    rows = []
    error = False

    # q is parameterized. The bug is subtler: sort is treated as a trusted SQL expression.
    # The UI only offers title/id, but the backend accepts arbitrary ORDER BY expressions.
    if len(sort) > 180:
        error = True
    else:
        sql = f"SELECT id, title, teaser FROM public_notes WHERE title LIKE ? ORDER BY {sort} LIMIT 5"
        try:
            rows = get_db().execute(sql, (f"%{q}%",)).fetchall()
        except Exception:
            # No verbose SQL errors for players.
            error = True

    return render_template("search.html", q=q, sort=sort, rows=rows, error=error)


@app.route("/promote", methods=["GET", "POST"])
def promote():
    if not session.get("user"):
        return redirect(url_for("login"))
    token = request.form.get("token") if request.method == "POST" else request.args.get("token", "")
    result = None
    if token:
        payload = verify_token(token.strip())
        if not payload:
            result = (False, "Invalid promotion token signature.")
        elif payload.get("role") == "admin":
            result = (True, f"Promotion approved. Flag: {FLAG}")
        else:
            result = (False, f"Valid token, but role={payload.get('role')!r} is not enough.")
    return render_template("promote.html", result=result, token=token)


@app.route("/robots.txt")
def robots():
    return "User-agent: *\nDisallow: /promote\nDisallow: /search?sort=debug\n", 200, {"Content-Type": "text/plain"}


@app.after_request
def add_headers(resp):
    resp.headers["X-Intern-Note"] = "Report builder v2 retired after flexible sorting incident"
    return resp


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000)
