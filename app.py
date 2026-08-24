import os
import re
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

from services.ai_service import get_first_aid_guidance

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "firstsense_default_session_secret_key_2026")

# Database configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_DIR = os.path.join(BASE_DIR, "database")
DB_PATH = os.path.join(DB_DIR, "app.db")


def get_db():
    """Returns an active SQLite database connection with row access by column name."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initializes the database schema if tables do not already exist."""
    os.makedirs(DB_DIR, exist_ok=True)
    conn = get_db()
    cursor = conn.cursor()

    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # Consultations table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS consultations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            user_message TEXT NOT NULL,
            ai_response TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        );
    """)

    conn.commit()
    conn.close()


# Ensure database is initialized at app startup
init_db()


def login_required(f):
    """Decorator to restrict route access to authenticated users only."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


# ============================================================================
# AUTHENTICATION ROUTES
# ============================================================================

@app.route("/signup", methods=["GET", "POST"])
def signup():
    """Handles new user registration with input validation and secure password hashing."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # Form validation
        if not name or not email or not password or not confirm_password:
            flash("All fields are required.", "error")
            return render_template("signup.html", name=name, email=email)

        # Simple email regex validation
        email_pattern = r"^[\w\.-]+@[\w\.-]+\.\w+$"
        if not re.match(email_pattern, email):
            flash("Please enter a valid email address.", "error")
            return render_template("signup.html", name=name, email=email)

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return render_template("signup.html", name=name, email=email)

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("signup.html", name=name, email=email)

        conn = get_db()
        cursor = conn.cursor()

        # Check if email is already registered
        cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
        existing_user = cursor.fetchone()

        if existing_user:
            conn.close()
            flash("An account with this email already exists. Please log in.", "error")
            return render_template("signup.html", name=name, email=email)

        # Hash password and insert user
        password_hash = generate_password_hash(password)
        cursor.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, password_hash)
        )
        conn.commit()
        conn.close()

        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Authenticates existing users and creates a session."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter both email and password.", "error")
            return render_template("login.html", email=email)

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid email or password. Please try again.", "error")
            return render_template("login.html", email=email)

    return render_template("login.html")


@app.route("/logout")
def logout():
    """Clears user session and redirects to login page."""
    session.clear()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for("login"))


# ============================================================================
# APPLICATION ROUTES
# ============================================================================

@app.route("/")
def index():
    """Entry point: redirect authenticated users to dashboard and guests to login."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    """Displays the main AI first-aid consultation assistant interface."""
    return render_template("dashboard.html", user_name=session.get("user_name"))


@app.route("/history")
@login_required
def history():
    """Displays chronological past consultations for the logged-in user."""
    user_id = session.get("user_id")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, user_message, ai_response, created_at FROM consultations WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,)
    )
    consultations = cursor.fetchall()
    conn.close()

    return render_template(
        "history.html",
        user_name=session.get("user_name"),
        consultations=consultations
    )


@app.route("/api/chat", methods=["POST"])
@login_required
def chat():
    """
    API endpoint to process natural language injury descriptions.
    Sends prompt to Gemini AI, saves consultation record to SQLite,
    and returns structured guidance.
    """
    data = request.get_json(silent=True) or {}
    user_message = data.get("message", "").strip()

    if not user_message:
        return jsonify({
            "status": "error",
            "message": "Please describe your injury, symptoms, or emergency situation."
        }), 400

    # Query Gemini API via isolated AI service
    ai_response = get_first_aid_guidance(user_message)

    # Persist the consultation history in SQLite
    user_id = session.get("user_id")
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO consultations (user_id, user_message, ai_response) VALUES (?, ?, ?)",
            (user_id, user_message, ai_response)
        )
        conn.commit()
        conn.close()
    except Exception as db_err:
        # If DB write fails, still return AI response to user so medical guidance is not blocked
        print(f"Warning: Failed to log consultation to database: {db_err}")

    return jsonify({
        "status": "success",
        "response": ai_response
    })


# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def page_not_found(e):
    return render_template("login.html" if "user_id" not in session else "dashboard.html"), 404


@app.errorhandler(500)
def internal_server_error(e):
    return jsonify({
        "status": "error",
        "message": "An internal server error occurred. Please try again."
    }), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)