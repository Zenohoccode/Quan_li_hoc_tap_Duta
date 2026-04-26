from flask import Flask, render_template, request, redirect, session
import sqlite3, datetime, random

app = Flask(__name__)
app.secret_key = "secret123"
import os
import sys

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)
def get_db():
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(BASE_DIR, "database.db")
    return sqlite3.connect(path)
def get_user_name(user_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT fullname FROM users WHERE id=?", (user_id,))
    name = c.fetchone()
    conn.close()
    return name[0] if name else "Unknown"
def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        password TEXT,
        role TEXT,
        fullname TEXT,
        birthday TEXT,
        gender TEXT
    )''')
    c.execute('''
CREATE TABLE IF NOT EXISTS grades (
    student_id INTEGER,
    subject TEXT,
    semester INTEGER,   -- 1 hoặc 2
    tx1 REAL,
    tx2 REAL,
    tx3 REAL,
    tx4 REAL,
    mid REAL,
    final REAL
)
''')
    c.execute('''CREATE TABLE IF NOT EXISTS classes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        teacher_id INTEGER
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS class_students (
        class_id INTEGER,
        student_id INTEGER
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS tests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        class_id INTEGER,
        title TEXT,
        time_limit INTEGER,
        created_at TEXT
    )''')
    c.execute('''
CREATE TABLE IF NOT EXISTS answers (
    student_id INTEGER,
    test_id INTEGER,
    question_id INTEGER,
    answer TEXT,
    score REAL DEFAULT 0
)
''')
    c.execute('''CREATE TABLE IF NOT EXISTS questions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        test_id INTEGER,
        question TEXT,
        A TEXT,
        B TEXT,
        C TEXT,
        D TEXT,
        correct TEXT,
        type TEXT,
        score REAL DEFAULT 1
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS results (
        student_id INTEGER,
        test_id INTEGER,
        score INTEGER
    )''')

    conn.commit()
    conn.close()

init_db()
@app.context_processor
def inject_user():
    if "user_id" in session:
        return {
            "user_id": session["user_id"],
            "role": session["role"],
            "fullname": get_user_name(session["user_id"])
        }
    return {}

# ================= LOGIN =================
@app.route("/", methods=["GET","POST"])
def login():
    if request.method == "POST":
        u = request.form["username"]
        p = request.form["password"]

        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=? AND password=?", (u,p))
        user = c.fetchone()
        conn.close()

        if user:
            session["user_id"] = user[0]
            session["role"] = user[3]
            return redirect("/dashboard")

        return render_template("login.html", error="Sai tài khoản!")

    return render_template("login.html")

# ================= REGISTER =================
@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        d = request.form

        conn = get_db()
        c = conn.cursor()

        c.execute("SELECT * FROM users WHERE username=?", (d["username"],))
        if c.fetchone():
            return render_template("register.html", error="Trùng username!")

        c.execute("INSERT INTO users VALUES (NULL,?,?,?,?,?,?)",
        (d["username"], d["password"], d["role"],
         d["fullname"], d["birthday"], d["gender"]))

        conn.commit()
        conn.close()
        return redirect("/")

    return render_template("register.html")

# ================= DASHBOARD =================
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect("/")

    conn = get_db()
    c = conn.cursor()

    if session["role"] == "teacher":

        c.execute("SELECT * FROM classes WHERE teacher_id=?", (session["user_id"],))
        classes = c.fetchall()

        c.execute("""
        SELECT tests.*, classes.name
        FROM tests JOIN classes
        ON tests.class_id = classes.id
        WHERE classes.teacher_id=?
        """,(session["user_id"],))
        all_tests = c.fetchall()

        students = {}
        for cl in classes:
            c.execute("""
            SELECT users.id, users.fullname
            FROM users JOIN class_students
            ON users.id=class_students.student_id
            WHERE class_students.class_id=?""",(cl[0],))
            students[cl[0]] = c.fetchall()

        conn.close()

        return render_template("dashboard.html",
            role="teacher",
            classes=classes,
            students=students,
            all_tests=all_tests,
            user_id=session["user_id"])

    else:
        c.execute("""
        SELECT classes.*, users.fullname
        FROM classes
        JOIN class_students ON classes.id=class_students.class_id
        JOIN users ON classes.teacher_id=users.id
        WHERE class_students.student_id=?""",(session["user_id"],))
        my_classes = c.fetchall()

        conn.close()

        return render_template("dashboard.html",
            role="student",
            my_classes=my_classes,
            user_id=session["user_id"])

# ================= CREATE CLASS =================
@app.route("/create_class", methods=["POST"])
def create_class():
    conn = get_db()
    c = conn.cursor()

    classname = request.form.get("classname")

    if not classname:
        conn.close()
        return "❌ Nhập tên lớp!"

    c.execute("INSERT INTO classes VALUES (NULL,?,?)",
              (classname, session["user_id"]))

    conn.commit()
    conn.close()

    return redirect("/dashboard")

# ================= ADD STUDENT =================
@app.route("/add_student", methods=["POST"])
def add_student():
    conn = get_db()
    c = conn.cursor()

    sid = request.form["student_id"]

    c.execute("SELECT role FROM users WHERE id=?", (sid,))
    user = c.fetchone()

    if not user or user[0] != "student":
        conn.close()
        return "❌ Chỉ thêm học sinh!"

    c.execute("INSERT INTO class_students VALUES (?,?)",
              (request.form["class_id"], sid))

    conn.commit()
    conn.close()

    return redirect("/dashboard")

# ================= CREATE TEST =================
@app.route("/create_test/<int:class_id>", methods=["GET","POST"])
def create_test(class_id):

    if request.method == "POST":
        conn = get_db()
        c = conn.cursor()

        c.execute("INSERT INTO tests VALUES (NULL,?,?,?,?)",
        (class_id,
         request.form["title"],
         request.form["time"],
         datetime.datetime.now().strftime("%d/%m/%Y")))

        test_id = c.lastrowid

        qs = request.form.getlist("q[]")
        A = request.form.getlist("A[]")
        B = request.form.getlist("B[]")
        C = request.form.getlist("C[]")
        D = request.form.getlist("D[]")
        correct = request.form.getlist("correct[]")
        types = request.form.getlist("type[]")
        scores = request.form.getlist("score[]")

        for i in range(len(qs)):
            c.execute("""
            INSERT INTO questions 
            VALUES (NULL,?,?,?,?,?,?,?,?,?)
            """, (
                test_id,
                qs[i],
                A[i] if i < len(A) else "",
                B[i] if i < len(B) else "",
                C[i] if i < len(C) else "",
                D[i] if i < len(D) else "",
                correct[i],
                types[i],
                float(scores[i]) if i < len(scores) else 1
            ))

        conn.commit()
        conn.close()

        return redirect("/dashboard")

    return render_template("create_test.html")

# ================= CLASS VIEW =================
@app.route("/class/<int:class_id>")
def view_class(class_id):
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM classes WHERE id=?", (class_id,))
    cls = c.fetchone()

    c.execute("SELECT * FROM tests WHERE class_id=?", (class_id,))
    tests = c.fetchall()

    conn.close()

    return render_template("class.html", cls=cls, tests=tests)
#=======================LAB========================
@app.route("/lab")
def lab():
    labs = [
        {
            "name": "Axit - Bazơ",
            "link": "https://phet.colorado.edu/sims/html/acid-base-solutions/latest/acid-base-solutions_vi.html"
        },
        {
            "name": "Mạch điện",
            "link": "https://phet.colorado.edu/sims/html/circuit-construction-kit-dc/latest/circuit-construction-kit-dc_vi.html"
        },
        {
            "name": "Chuyển động",
            "link": "https://phet.colorado.edu/sims/html/moving-man/latest/moving-man_vi.html"
        }
    ]
    return render_template("lab.html", labs=labs)

# ================= DO TEST =================
@app.route("/do_test/<int:test_id>", methods=["GET","POST"])
def do_test(test_id):

    if "user_id" not in session:
        return redirect("/")

    conn = get_db()
    c = conn.cursor()

    # ===== CHECK ĐÃ LÀM =====
    c.execute("""
    SELECT * FROM results 
    WHERE student_id=? AND test_id=?
    """, (session["user_id"], test_id))

    done = c.fetchone()

    # ===== NẾU ĐÃ LÀM → LOAD KẾT QUẢ =====
    if done:
        c.execute("""
        SELECT 
            questions.question,
            questions.correct,
            questions.type,
            questions.A,
            questions.B,
            questions.C,
            questions.D,
            answers.answer,
            answers.score
        FROM answers
        JOIN questions ON questions.id = answers.question_id
        WHERE answers.student_id=? AND answers.test_id=?
        """, (session["user_id"], test_id))

        data = c.fetchall()

        results_detail = []

        for d in data:
            q_text = d[0]
            correct = d[1]
            q_type = d[2]
            options = [d[3], d[4], d[5], d[6]]
            your = d[7]
            essay_score = d[8] or 0

            if q_type == "essay":
                is_correct = None
            else:
                is_correct = (your == correct)

            results_detail.append({
                "question": q_text,
                "your": your,
                "correct": correct,
                "is_correct": is_correct,
                "type": q_type,
                "options": options,
                "essay_score": essay_score
            })

        conn.close()

        return render_template("result.html",
                               score=done[2],
                               results_detail=results_detail)

    # ===== LẤY TEST =====
    c.execute("SELECT * FROM tests WHERE id=?", (test_id,))
    test = c.fetchone()

    if not test:
        conn.close()
        return "❌ Không tìm thấy bài!"

    # ===== LẤY CÂU HỎI =====
    c.execute("SELECT * FROM questions WHERE test_id=?", (test_id,))
    qs = c.fetchall()

    if not qs:
        conn.close()
        return "❌ Bài chưa có câu hỏi!"

    # ===== BUILD CÂU HỎI =====
    new_qs = []
    for q in qs:

        q_type = q[8]

        if q_type == "mcq":
            options = [q[3], q[4], q[5], q[6]]
        elif q_type == "tf":
            options = ["Đúng", "Sai"]
        else:
            options = []

        new_qs.append({
            "id": q[0],
            "question": q[2],
            "options": options,
            "correct": q[7],
            "type": q_type,
            "score": q[9]
        })

    # ===== NỘP BÀI =====
    if request.method == "POST":

        score = 0
        results_detail = []

        for q in new_qs:
            ans = request.form.get(str(q["id"]), "")
            correct = q["correct"]

            if q["type"] == "essay":
                is_correct = None
            else:
                is_correct = (ans == correct)

            q_score = q["score"]

            c.execute("INSERT INTO answers VALUES (?,?,?,?,?)",
                      (session["user_id"], test_id, q["id"], ans, 0))

            if q["type"] != "essay" and is_correct:
                score += q_score

            results_detail.append({
                "question": q["question"],
                "your": ans,
                "correct": correct,
                "is_correct": is_correct,
                "type": q["type"],
                "options": q["options"],
                "essay_score": 0
            })

        c.execute("INSERT INTO results VALUES (?,?,?)",
                  (session["user_id"], test_id, score))

        conn.commit()
        conn.close()

        return render_template("result.html",
                               score=score,
                               results_detail=results_detail)

    # ===== HIỂN THỊ ĐỀ =====
    return render_template("do_test.html", qs=new_qs, time=test[3])


# ================= PROGRESS =================
@app.route("/progress")
def progress():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
    SELECT tests.title, results.score
    FROM results
    JOIN tests ON tests.id = results.test_id
    WHERE results.student_id=?
    """, (session["user_id"],))

    data = c.fetchall()
    conn.close()

    labels = [i[0] for i in data]
    scores = [i[1] for i in data]

    return render_template("progress.html",
                           labels=labels,
                           scores=scores)

# ================= RANKING =================
@app.route("/ranking/<int:class_id>")
def ranking(class_id):
    conn = get_db()
    c = conn.cursor()

    c.execute("""
    SELECT users.fullname, SUM(results.score)
    FROM results
    JOIN users ON users.id = results.student_id
    JOIN tests ON tests.id = results.test_id
    WHERE tests.class_id=?
    GROUP BY users.id
    ORDER BY SUM(results.score) DESC
    """, (class_id,))

    data = c.fetchall()

    conn.close()
    return render_template("ranking.html", data=data)

# ================= STATS =================
@app.route("/stats/<int:test_id>")
def stats(test_id):
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM results WHERE test_id=?", (test_id,))
    done = c.fetchone()[0]

    c.execute("SELECT AVG(score) FROM results WHERE test_id=?", (test_id,))
    avg = c.fetchone()[0]

    conn.close()
    return render_template("stats.html", done=done, avg=avg)
# ================= LIST HS ===============
@app.route("/grade_list/<int:test_id>")
def grade_list(test_id):
    conn = get_db()
    c = conn.cursor()

    c.execute("""
    SELECT DISTINCT users.id, users.fullname
    FROM results
    JOIN users ON users.id = results.student_id
    WHERE results.test_id=?
    """, (test_id,))

    students = c.fetchall()

    conn.close()

    # 🔥 BẮT BUỘC PHẢI CÓ RETURN
    return render_template("grade_list.html", students=students, test_id=test_id)
# ================ CHẤM BÀI ===============
@app.route("/grade/<int:test_id>/<int:student_id>", methods=["GET","POST"])
def grade(test_id, student_id):

    conn = get_db()
    c = conn.cursor()

    # ================= POST =================
    if request.method == "POST":

        scores = request.form.getlist("score[]")
        q_ids = request.form.getlist("qid[]")

        total = 0

        for i in range(len(q_ids)):

            qid = q_ids[i]
            sc = float(scores[i]) if scores[i] else 0

            # lấy loại câu + điểm tối đa
            c.execute("""
            SELECT type, score FROM questions WHERE id=?
            """, (qid,))
            q = c.fetchone()

            if not q:
                continue

            q_type, max_score = q

            # ❌ CHỈ CHẤM TỰ LUẬN
            if q_type != "essay":
                continue

            # ❌ KHÔNG CHO QUÁ ĐIỂM
            if sc > max_score:
                sc = max_score

            # update điểm
            c.execute("""
            UPDATE answers
            SET score=?
            WHERE student_id=? AND test_id=? AND question_id=?
            """, (sc, student_id, test_id, qid))

        # ================= TÍNH LẠI TỔNG =================
        c.execute("""
        SELECT SUM(score) FROM answers
        WHERE student_id=? AND test_id=?
        """, (student_id, test_id))

        total = c.fetchone()[0] or 0

        c.execute("""
        UPDATE results SET score=?
        WHERE student_id=? AND test_id=?
        """, (total, student_id, test_id))

        conn.commit()
        conn.close()

        return redirect("/dashboard")

    # ================= GET =================
    c.execute("""
    SELECT 
        questions.id,
        questions.question,
        questions.type,
        questions.score,
        answers.answer,
        answers.score
    FROM answers
    JOIN questions ON questions.id = answers.question_id
    WHERE answers.student_id=? AND answers.test_id=?
    """, (student_id, test_id))

    data = c.fetchall()
    conn.close()

    return render_template("grade.html", data=data)
# =================  LAB ===============
@app.route("/lab")
def lab():
    labs = [
        {
            "name": "Axit - Bazơ",
            "link": "https://phet.colorado.edu/sims/html/acid-base-solutions/latest/acid-base-solutions_vi.html"
        },
        {
            "name": "Mạch điện",
            "link": "https://phet.colorado.edu/sims/html/circuit-construction-kit-dc/latest/circuit-construction-kit-dc_vi.html"
        },
        {
            "name": "Chuyển động",
            "link": "https://phet.colorado.edu/sims/html/moving-man/latest/moving-man_vi.html"
        }
    ]
    return render_template("lab.html", labs=labs)
# ================= GV NHẬP ĐIỂM ==========
@app.route("/gradebook/<int:student_id>/<int:semester>", methods=["GET","POST"])
def gradebook(student_id, semester):
    conn = get_db()
    c = conn.cursor()

    subjects = [
        "Toán", "Ngữ văn", "KHTN", "Lịch sử & Địa lí",
        "Tiếng Anh", "Công Nghệ", "Tin học", "GDCD"
    ]

    # 🔥 hàm ép kiểu
    def to_float(x):
        try:
            return float(x)
        except:
            return None

    msg = None

    if request.method == "POST":
        for sub in subjects:
            tx1 = to_float(request.form.get(f"{sub}_tx1"))
            tx2 = to_float(request.form.get(f"{sub}_tx2"))
            tx3 = to_float(request.form.get(f"{sub}_tx3"))
            tx4 = to_float(request.form.get(f"{sub}_tx4"))
            mid = to_float(request.form.get(f"{sub}_mid"))
            final = to_float(request.form.get(f"{sub}_final"))

            # check đã có chưa
            c.execute("""
            SELECT * FROM grades 
            WHERE student_id=? AND subject=? AND semester=?
            """, (student_id, sub, semester))

            if c.fetchone():
                c.execute("""
                UPDATE grades 
                SET tx1=?,tx2=?,tx3=?,tx4=?,mid=?,final=?
                WHERE student_id=? AND subject=? AND semester=?
                """,(tx1,tx2,tx3,tx4,mid,final,student_id,sub,semester))
            else:
                c.execute("""
                INSERT INTO grades VALUES (?,?,?,?,?,?,?,?,?)
                """,(student_id,sub,semester,tx1,tx2,tx3,tx4,mid,final))

        conn.commit()
        msg = "✅ Đã lưu điểm!"

    # 🔥 LUÔN LOAD LẠI DATA (CẢ GET + POST)
    # 🔥 LUÔN LOAD LẠI DATA
    c.execute("""
    SELECT * FROM grades 
    WHERE student_id=? AND semester=?
    """, (student_id, semester))

    data = c.fetchall()

    # 🔥 CHUYỂN DATA → DICT
    grade_map = {}
    for d in data:
        grade_map[d[1]] = {
            "tx1": d[3],
            "tx2": d[4],
            "tx3": d[5],
            "tx4": d[6],
            "mid": d[7],
            "final": d[8]
    }

    conn.close()

    return render_template("gradebook.html",
                       subjects=subjects,
                       grade_map=grade_map,  # 🔥 dùng cái này
                       semester=semester,
                       student_id=student_id,
                       msg=msg)
# ================= HS XEM ĐIỂM ==========
@app.route("/my_grades")
def my_grades():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
    SELECT * FROM grades 
    WHERE student_id=?
    """, (session["user_id"],))

    data = c.fetchall()
    conn.close()

    return render_template("my_grades.html", data=data)
# ================= LOGOUT =================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


import os

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

