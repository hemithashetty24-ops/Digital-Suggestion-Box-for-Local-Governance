import os, re, sqlite3, uuid
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, g
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "suggestions.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

DEPARTMENTS = {
    "BBMP": ["Garbage collection", "Potholes", "Streetlights", "Drainage"],
    "BESCOM": ["Electricity problems", "Power outages"],
    "BWSSB": ["Water supply", "Pipeline leakage"],
    "BMTC": ["Bus services", "Bus shelters"],
    "BMRCL": ["Namma Metro services"],
    "Bengaluru Traffic Police": ["Traffic signals", "Parking"],
    "Bengaluru Police": ["Public safety concerns"],
    "Other Civic Services": ["Other civic issue"],
}
STATUSES = ["Submitted", "Under Review", "In Progress", "Resolved", "Rejected"]

# Basic prototype filter. Add localized terms and review false positives before production.
BLOCKED_WORDS = {
    "stupid", "idiot", "idiots", "idiotic", "moron", "morons",
    "dumb", "fool", "fools", "loser", "losers", "jerk", "jerks",
    "asshole", "assholes", "bastard", "bastards"
}

def contains_inappropriate_language(value):
    tokens = re.findall(r"[a-z]+", (value or "").lower())
    return any(token in BLOCKED_WORDS for token in tokens)

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    db = sqlite3.connect(DATABASE)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('citizen','department','admin')),
        department TEXT
    );
    CREATE TABLE IF NOT EXISTS complaints (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tracking_id TEXT UNIQUE NOT NULL,
        citizen_id INTEGER NOT NULL,
        department TEXT NOT NULL,
        category TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        location TEXT NOT NULL,
        latitude TEXT,
        longitude TEXT,
        photo TEXT,
        status TEXT NOT NULL DEFAULT 'Submitted',
        created_at TEXT NOT NULL,
        FOREIGN KEY(citizen_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS updates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        complaint_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        status TEXT NOT NULL,
        remark TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY(complaint_id) REFERENCES complaints(id),
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    """)
    # Demo accounts are created only when the database is first initialized.
    count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if count == 0:
        db.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                   ("Demo Admin", "admin@civic.local", generate_password_hash("Admin@123"), "admin"))
        for dept in DEPARTMENTS:
            slug = re.sub(r"[^a-z0-9]+", ".", dept.lower()).strip(".")
            db.execute("INSERT INTO users(name,email,password_hash,role,department) VALUES(?,?,?,?,?)",
                       (dept + " Team", slug + "@civic.local", generate_password_hash("Dept@123"), "department", dept))
        db.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                   ("Demo Citizen", "citizen@example.com", generate_password_hash("Citizen@123"), "citizen"))
    db.commit()
    db.close()

def login_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login"))
            if roles and session.get("role") not in roles:
                flash("You do not have permission to access that page.", "error")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapped
    return decorator

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route("/")
def index():
    return render_template("index.html", departments=DEPARTMENTS)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name, a valid email and a password of at least 8 characters.", "error")
        else:
            try:
                db = get_db()
                cur = db.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                                 (name, email, generate_password_hash(password), "citizen"))
                db.commit()
                session.update(user_id=cur.lastrowid, name=name, role="citizen")
                return redirect(url_for("dashboard"))
            except sqlite3.IntegrityError:
                flash("That email is already registered.", "error")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session.update(user_id=user["id"], name=user["name"], role=user["role"],
                           department=user["department"])
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required()
def dashboard():
    db = get_db()
    role = session["role"]
    if role == "admin":
        complaints = db.execute("""SELECT c.*,u.name AS citizen_name FROM complaints c
                                   JOIN users u ON u.id=c.citizen_id ORDER BY c.id DESC""").fetchall()
    elif role == "department":
        complaints = db.execute("""SELECT c.*,u.name AS citizen_name FROM complaints c
                                   JOIN users u ON u.id=c.citizen_id
                                   WHERE c.department=? ORDER BY c.id DESC""",
                                (session["department"],)).fetchall()
    else:
        complaints = db.execute("SELECT * FROM complaints WHERE citizen_id=? ORDER BY id DESC",
                                 (session["user_id"],)).fetchall()
    return render_template("dashboard.html", complaints=complaints, departments=DEPARTMENTS)

@app.route("/complaint/new", methods=["GET", "POST"])
@login_required("citizen")
def new_complaint():
    if request.method == "POST":
        department = request.form.get("department", "")
        category = request.form.get("category", "").strip()
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        location = request.form.get("location", "").strip()
        latitude = request.form.get("latitude", "").strip()
        longitude = request.form.get("longitude", "").strip()
        photo = request.files.get("photo")

        if department not in DEPARTMENTS or category not in DEPARTMENTS.get(department, []):
            flash("Please choose a valid department and complaint category.", "error")
        elif not title or not description or not location:
            flash("Please complete the title, description and location fields.", "error")
        elif contains_inappropriate_language(description) or contains_inappropriate_language(title):
            flash("Please use respectful language. Remove insulting or abusive words before submitting.", "error")
        else:
            photo_name = None
            if photo and photo.filename:
                if not allowed_file(photo.filename):
                    flash("Photo must be PNG, JPG, JPEG, GIF or WEBP.", "error")
                    return render_template("new_complaint.html", departments=DEPARTMENTS)
                photo_name = uuid.uuid4().hex + "_" + secure_filename(photo.filename)
                photo.save(os.path.join(app.config["UPLOAD_FOLDER"], photo_name))
            tracking_id = "BLR-" + uuid.uuid4().hex[:8].upper()
            db = get_db()
            cur = db.execute("""INSERT INTO complaints
                (tracking_id,citizen_id,department,category,title,description,location,latitude,longitude,photo,status,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (tracking_id, session["user_id"], department, category, title, description,
                 location, latitude, longitude, photo_name, "Submitted", datetime.now().strftime("%d %b %Y, %I:%M %p")))
            db.commit()
            db.execute("INSERT INTO updates(complaint_id,user_id,status,remark,created_at) VALUES(?,?,?,?,?)",
                       (cur.lastrowid, session["user_id"], "Submitted", "Complaint received.", datetime.now().strftime("%d %b %Y, %I:%M %p")))
            db.commit()
            flash("Your complaint has been submitted. Tracking ID: " + tracking_id, "success")
            return redirect(url_for("dashboard"))
    return render_template("new_complaint.html", departments=DEPARTMENTS)

def fetch_complaint(complaint_id):
    return get_db().execute("""SELECT c.*,u.name AS citizen_name FROM complaints c
                               JOIN users u ON u.id=c.citizen_id WHERE c.id=?""",
                            (complaint_id,)).fetchone()

def can_view_complaint(complaint):
    if not complaint: return False
    role = session.get("role")
    if role == "admin": return True
    if role == "department": return complaint["department"] == session.get("department")
    return complaint["citizen_id"] == session.get("user_id")

@app.route("/complaint/<int:complaint_id>", methods=["GET", "POST"])
@login_required()
def complaint_detail(complaint_id):
    complaint = fetch_complaint(complaint_id)
    if not can_view_complaint(complaint):
        flash("Complaint not found or you do not have access.", "error")
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        if session["role"] not in ("department", "admin"):
            flash("Only department staff or admins can update a complaint.", "error")
            return redirect(url_for("complaint_detail", complaint_id=complaint_id))
        status = request.form.get("status", "")
        remark = request.form.get("remark", "").strip()
        if status not in STATUSES or not remark:
            flash("Choose a valid status and enter an update remark.", "error")
        elif contains_inappropriate_language(remark):
            flash("Please use respectful language in your update.", "error")
        else:
            db = get_db()
            db.execute("UPDATE complaints SET status=? WHERE id=?", (status, complaint_id))
            db.execute("INSERT INTO updates(complaint_id,user_id,status,remark,created_at) VALUES(?,?,?,?,?)",
                       (complaint_id, session["user_id"], status, remark, datetime.now().strftime("%d %b %Y, %I:%M %p")))
            db.commit()
            flash("Complaint updated.", "success")
            return redirect(url_for("complaint_detail", complaint_id=complaint_id))
    updates = get_db().execute("""SELECT up.*,u.name AS author FROM updates up JOIN users u ON u.id=up.user_id
                                  WHERE complaint_id=? ORDER BY up.id DESC""", (complaint_id,)).fetchall()
    return render_template("complaint_detail.html", complaint=complaint, updates=updates, statuses=STATUSES)

@app.route("/track", methods=["GET", "POST"])
def track():
    complaint = None
    if request.method == "POST":
        tracking_id = request.form.get("tracking_id", "").strip().upper()
        complaint = get_db().execute("""SELECT tracking_id,department,category,title,location,status,created_at
                                        FROM complaints WHERE tracking_id=?""", (tracking_id,)).fetchone()
        if not complaint: flash("No complaint found with that tracking ID.", "error")
    return render_template("track.html", complaint=complaint)

@app.errorhandler(413)
def too_large(_error):
    flash("The uploaded photo is too large. Maximum size is 5 MB.", "error")
    return redirect(url_for("new_complaint"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
