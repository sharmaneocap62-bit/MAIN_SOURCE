
import os, sqlite3
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, g, abort
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "development-only-change-me")
DB_PATH = os.environ.get("DATABASE_PATH", "/app/instance/gradetracker.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    conn = g.pop("db", None)
    if conn: conn.close()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
      password_hash TEXT NOT NULL, full_name TEXT NOT NULL,
      role TEXT NOT NULL CHECK(role IN ('student','instructor','admin')),
      student_no TEXT
    );
    CREATE TABLE IF NOT EXISTS courses(
      id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, title TEXT NOT NULL,
      instructor_id INTEGER REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS enrollments(
      id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER REFERENCES users(id),
      course_id INTEGER REFERENCES courses(id), UNIQUE(student_id,course_id)
    );
    CREATE TABLE IF NOT EXISTS assessments(
      id INTEGER PRIMARY KEY AUTOINCREMENT, course_id INTEGER REFERENCES courses(id),
      title TEXT NOT NULL, category TEXT NOT NULL, max_score REAL NOT NULL,
      due_date TEXT, weight REAL NOT NULL DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS scores(
      id INTEGER PRIMARY KEY AUTOINCREMENT, assessment_id INTEGER REFERENCES assessments(id),
      student_id INTEGER REFERENCES users(id), score REAL, status TEXT NOT NULL DEFAULT 'Missing',
      updated_at TEXT, UNIQUE(assessment_id,student_id)
    );
    CREATE TABLE IF NOT EXISTS notifications(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER REFERENCES users(id),
      message TEXT NOT NULL, created_at TEXT NOT NULL, is_read INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS audit_logs(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER REFERENCES users(id),
      action TEXT NOT NULL, details TEXT, created_at TEXT NOT NULL
    );
    """)
    # Seed demo users only when database is empty.
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        users = [
          ("admin","Admin123!","System Administrator","admin",None),
          ("teacher","Teacher123!","Demo Instructor","instructor",None),
          ("student","Student123!","Demo Student","student","2026-0001")
        ]
        for u in users:
            conn.execute("INSERT INTO users(username,password_hash,full_name,role,student_no) VALUES(?,?,?,?,?)",
                         (u[0],generate_password_hash(u[1]),u[2],u[3],u[4]))
        teacher = conn.execute("SELECT id FROM users WHERE username='teacher'").fetchone()[0]
        student = conn.execute("SELECT id FROM users WHERE username='student'").fetchone()[0]
        cur = conn.execute("INSERT INTO courses(code,title,instructor_id) VALUES(?,?,?)",
                           ("IS104","Information Systems",teacher))
        cid = cur.lastrowid
        conn.execute("INSERT INTO enrollments(student_id,course_id) VALUES(?,?)",(student,cid))
        a1 = conn.execute("INSERT INTO assessments(course_id,title,category,max_score,due_date,weight) VALUES(?,?,?,?,?,?)",
                          (cid,"Quiz 1","Quiz",20,"2026-12-15",1)).lastrowid
        a2 = conn.execute("INSERT INTO assessments(course_id,title,category,max_score,due_date,weight) VALUES(?,?,?,?,?,?)",
                          (cid,"Activity 1","Activity",50,"2026-12-18",1)).lastrowid
        conn.execute("INSERT INTO scores(assessment_id,student_id,score,status,updated_at) VALUES(?,?,?,?,?)",
                     (a1,student,16,"Recorded",datetime.now().isoformat(timespec="seconds")))
        conn.execute("INSERT INTO scores(assessment_id,student_id,score,status) VALUES(?,?,NULL,'Missing')",(a2,student))
    conn.commit(); conn.close()

def log(action, details=""):
    if session.get("user_id"):
        db().execute("INSERT INTO audit_logs(user_id,action,details,created_at) VALUES(?,?,?,?)",
                     (session["user_id"],action,details,datetime.now().isoformat(timespec="seconds")))
        db().commit()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"): return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def roles(*allowed):
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not session.get("user_id"): return redirect(url_for("login"))
            if session.get("role") not in allowed: abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return deco

@app.route("/")
def index():
    return redirect(url_for("dashboard") if session.get("user_id") else url_for("login"))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        user = db().execute("SELECT * FROM users WHERE username=?",(request.form.get("username","").strip(),)).fetchone()
        if user and check_password_hash(user["password_hash"],request.form.get("password","")):
            session.clear()
            session.update(user_id=user["id"],username=user["username"],name=user["full_name"],role=user["role"])
            log("LOGIN","Successful login")
            return redirect(url_for("dashboard"))
        flash("Incorrect username or password.","error")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    log("LOGOUT","User logged out")
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = session["user_id"]; role = session["role"]
    if role == "student":
        rows = db().execute("""
          SELECT c.code,c.title,a.title assessment,a.max_score,s.score,s.status
          FROM enrollments e JOIN courses c ON c.id=e.course_id
          JOIN assessments a ON a.course_id=c.id
          LEFT JOIN scores s ON s.assessment_id=a.id AND s.student_id=e.student_id
          WHERE e.student_id=? ORDER BY c.code,a.id
        """,(user,)).fetchall()
        recorded = [r for r in rows if r["status"]=="Recorded" and r["score"] is not None]
        avg = round(sum((r["score"]/r["max_score"]*100) for r in recorded)/len(recorded),1) if recorded else 0
        missing = sum(1 for r in rows if r["status"]!="Recorded")
        return render_template("student_dashboard.html", rows=rows, avg=avg, missing=missing)
    if role == "instructor":
        courses = db().execute("SELECT * FROM courses WHERE instructor_id=?",(user,)).fetchall()
        return render_template("instructor_dashboard.html",courses=courses)
    counts = db().execute("SELECT role,COUNT(*) n FROM users GROUP BY role").fetchall()
    return render_template("admin_dashboard.html",counts=counts)

@app.route("/course/<int:course_id>")
@roles("instructor","admin")
def course(course_id):
    c = db().execute("SELECT * FROM courses WHERE id=?",(course_id,)).fetchone()
    if not c: abort(404)
    if session["role"]=="instructor" and c["instructor_id"] != session["user_id"]: abort(403)
    students = db().execute("""
      SELECT u.id,u.full_name,u.student_no FROM enrollments e JOIN users u ON u.id=e.student_id
      WHERE e.course_id=? ORDER BY u.full_name
    """,(course_id,)).fetchall()
    assessments = db().execute("SELECT * FROM assessments WHERE course_id=? ORDER BY id",(course_id,)).fetchall()
    return render_template("course.html",course=c,students=students,assessments=assessments)

@app.route("/course/<int:course_id>/assessment", methods=["POST"])
@roles("instructor","admin")
def add_assessment(course_id):
    title=request.form.get("title","").strip(); category=request.form.get("category","Activity")
    try: maximum=float(request.form.get("max_score","0"))
    except ValueError: maximum=0
    if not title or maximum <= 0:
        flash("Enter an assessment title and a maximum score greater than zero.","error")
    else:
        db().execute("INSERT INTO assessments(course_id,title,category,max_score,due_date) VALUES(?,?,?,?,?)",
                     (course_id,title,category,maximum,request.form.get("due_date") or None))
        db().commit(); log("CREATE_ASSESSMENT",f"Course {course_id}: {title}")
        students=db().execute("SELECT student_id FROM enrollments WHERE course_id=?",(course_id,)).fetchall()
        aid=db().execute("SELECT last_insert_rowid()").fetchone()[0]
        for st in students:
            db().execute("INSERT OR IGNORE INTO scores(assessment_id,student_id,status) VALUES(?,?,'Missing')",(aid,st["student_id"]))
            db().execute("INSERT INTO notifications(user_id,message,created_at) VALUES(?,?,?)",
                         (st["student_id"],f"New requirement added: {title}",datetime.now().isoformat(timespec="seconds")))
        db().commit()
        flash("Assessment created and students notified.","success")
    return redirect(url_for("course",course_id=course_id))

@app.route("/score/<int:assessment_id>/<int:student_id>", methods=["POST"])
@roles("instructor","admin")
def record_score(assessment_id,student_id):
    a=db().execute("SELECT * FROM assessments WHERE id=?",(assessment_id,)).fetchone()
    if not a: abort(404)
    if session["role"]=="instructor":
        c=db().execute("SELECT instructor_id FROM courses WHERE id=?",(a["course_id"],)).fetchone()
        if not c or c["instructor_id"] != session["user_id"]: abort(403)
    raw=request.form.get("score","").strip()
    try:
        score=float(raw)
        if score < 0 or score > a["max_score"]: raise ValueError()
    except ValueError:
        flash(f"Score must be between 0 and {a['max_score']}.","error")
        return redirect(url_for("course",course_id=a["course_id"]))
    db().execute("""INSERT INTO scores(assessment_id,student_id,score,status,updated_at)
      VALUES(?,?,?,'Recorded',?) ON CONFLICT(assessment_id,student_id)
      DO UPDATE SET score=excluded.score,status='Recorded',updated_at=excluded.updated_at""",
      (assessment_id,student_id,score,datetime.now().isoformat(timespec="seconds")))
    db().execute("INSERT INTO notifications(user_id,message,created_at) VALUES(?,?,?)",
                 (student_id,f"Your score for {a['title']} was updated.",datetime.now().isoformat(timespec="seconds")))
    db().commit(); log("RECORD_SCORE",f"Assessment {assessment_id}, student {student_id}")
    flash("Score saved and student notified.","success")
    return redirect(url_for("course",course_id=a["course_id"]))

@app.route("/notifications")
@login_required
def notifications():
    items=db().execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC",(session["user_id"],)).fetchall()
    db().execute("UPDATE notifications SET is_read=1 WHERE user_id=?",(session["user_id"],)); db().commit()
    return render_template("notifications.html",items=items)

@app.route("/reports")
@roles("instructor","admin")
def reports():
    if session["role"]=="instructor":
        rows=db().execute("""
          SELECT c.code,c.title,COUNT(s.id) total,
          SUM(CASE WHEN s.status='Recorded' THEN 1 ELSE 0 END) recorded,
          SUM(CASE WHEN s.status!='Recorded' THEN 1 ELSE 0 END) missing
          FROM courses c LEFT JOIN assessments a ON a.course_id=c.id
          LEFT JOIN scores s ON s.assessment_id=a.id
          WHERE c.instructor_id=? GROUP BY c.id
        """,(session["user_id"],)).fetchall()
    else:
        rows=db().execute("""
          SELECT c.code,c.title,COUNT(s.id) total,
          SUM(CASE WHEN s.status='Recorded' THEN 1 ELSE 0 END) recorded,
          SUM(CASE WHEN s.status!='Recorded' THEN 1 ELSE 0 END) missing
          FROM courses c LEFT JOIN assessments a ON a.course_id=c.id
          LEFT JOIN scores s ON s.assessment_id=a.id GROUP BY c.id
        """).fetchall()
    return render_template("reports.html",rows=rows)

@app.route("/audit")
@roles("admin")
def audit():
    rows=db().execute("""SELECT l.*,u.username FROM audit_logs l LEFT JOIN users u ON u.id=l.user_id
                         ORDER BY l.id DESC LIMIT 100""").fetchall()
    return render_template("audit.html",rows=rows)

@app.errorhandler(403)
def forbidden(e): return render_template("message.html",message="You do not have permission to access this page."),403
@app.errorhandler(404)
def missing(e): return render_template("message.html",message="The requested record was not found."),404

with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0",port=5000,debug=False)
