import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from ai.prediction import predict_wait_time
from ai.chatbot import register_chatbot

app = Flask(__name__)
app.secret_key = "queueai_secret_key_change_me"

DB_PATH = os.path.join("database", "queueai.db")
SCHEMA_PATH = os.path.join("database", "database.sql")


# --- Database Helpers ---
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs("database", exist_ok=True)
    with get_db() as conn:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())

        admin = conn.execute("SELECT id FROM users WHERE role = 'admin'").fetchone()
        if not admin:
            conn.execute(
                "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
                ("Admin", "admin@queueai.com", generate_password_hash("admin123"), "admin"),
            )
            conn.commit()


# --- Auth Decorators ---
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin privileges required.")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated


# --- Public & Auth Routes ---
@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("All fields are required.")
            return render_template("register.html")

        try:
            with get_db() as conn:
                conn.execute(
                    "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, 'user')",
                    (name, email, generate_password_hash(password)),
                )
                conn.commit()
            flash("Account created! Please log in.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("An account with this email already exists.")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        with get_db() as conn:
            user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["role"] = user["role"]
            return redirect(url_for("admin" if user["role"] == "admin" else "dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# --- User Dashboard & Queue Actions ---
@app.route("/dashboard")
@login_required
def dashboard():
    with get_db() as conn:
        active_token = conn.execute(
            """
            SELECT * FROM queue
            WHERE user_id = ? AND status IN ('waiting', 'serving')
            ORDER BY id DESC LIMIT 1
            """,
            (session["user_id"],),
        ).fetchone()

        now_serving = conn.execute(
            "SELECT token_number FROM queue WHERE status = 'serving' ORDER BY id DESC LIMIT 1"
        ).fetchone()

        people_ahead = 0
        wait_time = 0
        if active_token and active_token["status"] == "waiting":
            people_ahead = conn.execute(
                "SELECT COUNT(*) FROM queue WHERE status = 'waiting' AND id < ?",
                (active_token["id"],),
            ).fetchone()[0]
            wait_time = predict_wait_time(people_ahead, active_token["service_type"])

    return render_template(
        "dashboard.html",
        user_name=session["user_name"],
        token=active_token,
        people_ahead=people_ahead,
        wait_time=wait_time,
        now_serving=now_serving["token_number"] if now_serving else "None",
    )


@app.route("/join-queue", methods=["POST"])
@login_required
def join_queue():
    service_type = request.form.get("service_type", "General")

    with get_db() as conn:
        existing = conn.execute(
            "SELECT id FROM queue WHERE user_id = ? AND status IN ('waiting', 'serving')",
            (session["user_id"],),
        ).fetchone()

        if existing:
            flash("You already have an active token in the queue.")
            return redirect(url_for("dashboard"))

        last_token = conn.execute("SELECT MAX(token_number) FROM queue").fetchone()[0]
        next_token = (last_token or 100) + 1

        conn.execute(
            "INSERT INTO queue (user_id, token_number, service_type, status) VALUES (?, ?, ?, 'waiting')",
            (session["user_id"], next_token, service_type),
        )
        conn.commit()

    flash(f"Joined queue! Your token number is #{next_token}.")
    return redirect(url_for("dashboard"))


@app.route("/cancel-queue/<int:queue_id>", methods=["POST"])
@login_required
def cancel_queue(queue_id):
    with get_db() as conn:
        conn.execute(
            "DELETE FROM queue WHERE id = ? AND user_id = ? AND status = 'waiting'",
            (queue_id, session["user_id"]),
        )
        conn.commit()
    flash("Your queue token has been cancelled.")
    return redirect(url_for("dashboard"))


# --- Admin Panel ---
@app.route("/admin")
@login_required
@admin_required
def admin():
    with get_db() as conn:
        queue_list = conn.execute(
            """
            SELECT q.id, q.token_number, q.service_type, q.status, q.created_at, u.name, u.email
            FROM queue q
            JOIN users u ON q.user_id = u.id
            WHERE q.status IN ('waiting', 'serving')
            ORDER BY CASE WHEN q.status = 'serving' THEN 0 ELSE 1 END, q.id ASC
            """
        ).fetchall()

        waiting_count = conn.execute("SELECT COUNT(*) FROM queue WHERE status = 'waiting'").fetchone()[0]
        serving_count = conn.execute("SELECT COUNT(*) FROM queue WHERE status = 'serving'").fetchone()[0]
        completed_count = conn.execute("SELECT COUNT(*) FROM queue WHERE status = 'completed'").fetchone()[0]

    return render_template(
        "admin.html",
        queue_list=queue_list,
        waiting_count=waiting_count,
        serving_count=serving_count,
        completed_count=completed_count,
    )


@app.route("/admin/serve/<int:queue_id>", methods=["POST"])
@login_required
@admin_required
def serve_token(queue_id):
    with get_db() as conn:
        conn.execute("UPDATE queue SET status = 'serving' WHERE id = ?", (queue_id,))
        conn.commit()
    return redirect(url_for("admin"))


@app.route("/admin/complete/<int:queue_id>", methods=["POST"])
@login_required
@admin_required
def complete_token(queue_id):
    with get_db() as conn:
        conn.execute("UPDATE queue SET status = 'completed' WHERE id = ?", (queue_id,))
        conn.commit()
    return redirect(url_for("admin"))


# --- JSON API Endpoint for Live Frontend Polling ---
@app.route("/api/queue-status")
def api_queue_status():
    with get_db() as conn:
        waiting_count = conn.execute("SELECT COUNT(*) FROM queue WHERE status = 'waiting'").fetchone()[0]
        now_serving = conn.execute(
            "SELECT token_number FROM queue WHERE status = 'serving' ORDER BY id DESC LIMIT 1"
        ).fetchone()

    return jsonify({
        "waiting_count": waiting_count,
        "now_serving": now_serving["token_number"] if now_serving else None,
        "estimated_wait_minutes": predict_wait_time(waiting_count),
    })


register_chatbot(app, get_db)
if __name__ == "__main__":
    init_db()
    app.run(debug=True)