import os
import sqlite3
from pathlib import Path
from contextlib import closing
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ["SECRET_KEY"], SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=os.getenv("HTTPS_ONLY")=="1",
                  MAX_CONTENT_LENGTH=1024*1024)
CSRFProtect(app)
manager = LoginManager(app)
manager.login_view = "login"
manager.login_message = "Войдите в аккаунт."
Path(app.instance_path).mkdir(parents=True, exist_ok=True)
DB = Path(app.instance_path) / "users.db"

def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    return db

with closing(connect()) as db, db:
    db.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL)")

with closing(connect()) as db, db:
    db.execute("""CREATE TABLE IF NOT EXISTS predictions (
        id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL,
        card TEXT NOT NULL, confidence REAL NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")

class User(UserMixin):
    def __init__(self, row):
        self.id = row["id"]
        self.username = row["username"]

@manager.user_loader
def load_user(user_id):
    with closing(connect()) as db:
        row = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return User(row) if row else None

@app.get("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        if not 3 <= len(name) <= 50 or not 8 <= len(password) <= 128:
            flash("Логин: 3–50 символов. Пароль: 8–128 символов.")
        elif password != request.form.get("confirm"):
            flash("Пароли не совпадают.")
        else:
            try:
                with closing(connect()) as db, db:
                    db.execute("INSERT INTO users(username,password) VALUES (?,?)", (name, generate_password_hash(password)))
                flash("Аккаунт создан. Войдите.")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("Логин уже занят.")
    return render_template("auth.html", register=True)

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        with closing(connect()) as db:
            row = db.execute("SELECT * FROM users WHERE username=?", (name,)).fetchone()
        if row and len(password)<=128 and check_password_hash(row["password"], password):
            login_user(User(row))
            return redirect(url_for("dashboard"))
        flash("Неверный логин или пароль.")
    return render_template("auth.html", register=False)

@app.get("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")

@app.post("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("index"))

@app.get("/history")
@login_required
def history():
    with closing(connect()) as db:
        rows = db.execute("SELECT * FROM predictions WHERE user_id=? ORDER BY id DESC", (current_user.id,)).fetchall()
    return render_template("history.html", rows=rows)

@app.post("/history/clear")
@login_required
def clear_history():
    with closing(connect()) as db, db:
        db.execute("DELETE FROM predictions WHERE user_id=?", (current_user.id,))
    flash("История очищена.")
    return redirect(url_for("history"))

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        name = request.form.get("username", "").strip().lower()
        old = request.form.get("old_password", "")
        new = request.form.get("new_password", "")
        with closing(connect()) as db, db:
            row = db.execute("SELECT * FROM users WHERE id=?", (current_user.id,)).fetchone()
            if not row or len(old)>128 or not check_password_hash(row["password"], old):
                flash("Неверный текущий пароль.")
            elif not 3 <= len(name) <= 50 or (new and not 8 <= len(new) <= 128):
                flash("Логин: 3–50 символов; новый пароль: 8–128.")
            else:
                try:
                    db.execute("UPDATE users SET username=?, password=? WHERE id=?", (name, generate_password_hash(new) if new else row["password"], current_user.id))
                    flash("Профиль обновлён.")
                    return redirect(url_for("profile"))
                except sqlite3.IntegrityError:
                    flash("Логин уже занят.")
    return render_template("profile.html")

@app.get("/about")
def about():
    return render_template("about.html")

if __name__ == "__main__":
    app.run(debug=False)
