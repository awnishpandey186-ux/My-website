from flask import Flask, render_template, request, redirect, session, send_from_directory
import sqlite3, os
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "secret123"
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def db():
    return sqlite3.connect("users.db", check_same_thread=False)

def init():
    conn = db()
    conn.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY,
        username TEXT UNIQUE,
        password TEXT,
        trial_end TEXT,
        paid_until TEXT
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS payments(
        id INTEGER PRIMARY KEY,
        username TEXT,
        file TEXT,
        status TEXT
    )""")
    conn.commit()
init()

def is_active(user):
    now = datetime.now()
    trial = datetime.fromisoformat(user[3]) if user[3] else None
    paid = datetime.fromisoformat(user[4]) if user[4] else None
    return (trial and now < trial) or (paid and now < paid)

@app.route("/", methods=["GET","POST"])
def login():
    if request.method=="POST":
        u = request.form["u"]
        p = request.form["p"]
        user = db().execute(
            "SELECT * FROM users WHERE username=? AND password=?", (u,p)
        ).fetchone()
        if user:
            session["user"] = u
            return redirect("/dashboard")
    return render_template("login.html")

@app.route("/signup", methods=["GET","POST"])
def signup():
    if request.method=="POST":
        u = request.form["u"]
        p = request.form["p"]
        trial = (datetime.now()+timedelta(days=7)).isoformat()
        try:
            db().execute(
                "INSERT INTO users(username,password,trial_end) VALUES(?,?,?)",
                (u,p,trial)
            )
            db().commit()
            return redirect("/")
        except:
            return "Username already exists"
    return render_template("signup.html")

@app.route("/dashboard")
def dashboard():
    if "user" not in session: return redirect("/")
    user = db().execute(
        "SELECT * FROM users WHERE username=?", (session["user"],)
    ).fetchone()
    return render_template("dashboard.html", active=is_active(user))

@app.route("/upload", methods=["POST"])
def upload():
    if "user" not in session: return redirect("/")
    f = request.files["file"]
    name = secure_filename(f.filename)
    path = os.path.join(UPLOAD_FOLDER, name)
    f.save(path)

    db().execute(
        "INSERT INTO payments(username,file,status) VALUES(?,?,?)",
        (session["user"], name, "pending")
    )
    db().commit()
    return redirect("/dashboard")

@app.route("/admin")
def admin():
    payments = db().execute(
        "SELECT * FROM payments WHERE status='pending'"
    ).fetchall()
    return render_template("admin.html", payments=payments)

@app.route("/approve/<int:id>")
def approve(id):
    p = db().execute("SELECT * FROM payments WHERE id=?", (id,)).fetchone()
    paid_until = (datetime.now()+timedelta(days=30)).isoformat()

    db().execute(
        "UPDATE users SET paid_until=? WHERE username=?",
        (paid_until, p[1])
    )
    db().execute(
        "UPDATE payments SET status='approved' WHERE id=?", (id,)
    )
    db().commit()
    return redirect("/admin")

@app.route("/uploads/<filename>")
def files(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
