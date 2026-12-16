import html
import os
import sqlite3
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse


HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", 8000))
DATABASE = Path(__file__).with_name("students.db")
SUBJECTS = ("Python", "Maths", "Science", "English", "Computer")


@contextmanager
def connect_database():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database():
    with connect_database() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                roll_no TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                marks TEXT NOT NULL,
                total REAL NOT NULL,
                average REAL NOT NULL,
                grade TEXT NOT NULL,
                status TEXT NOT NULL
            )
            """
        )


def calculate_performance(marks):
    total = sum(marks)
    average = total / len(marks)

    if average >= 90:
        grade = "A+"
    elif average >= 80:
        grade = "A"
    elif average >= 70:
        grade = "B"
    elif average >= 60:
        grade = "C"
    elif average >= 50:
        grade = "D"
    else:
        grade = "F"

    status = "PASS" if all(mark >= 35 for mark in marks) else "FAIL"
    return total, average, grade, status


def escape(value):
    return html.escape(str(value), quote=True)


def render_page(records, query="", message="", error=""):
    rows = []
    for student in records:
        marks = [float(mark) for mark in student["marks"].split(",")]
        subject_cells = "".join(
            f"<td>{mark:g}</td>" for mark in marks
        )
        result_class = "pass" if student["status"] == "PASS" else "fail"
        rows.append(
            f"""
            <tr>
                <td class="roll">{escape(student["roll_no"])}</td>
                <td class="student-name">{escape(student["name"])}</td>
                {subject_cells}
                <td>{student["total"]:g}</td>
                <td>{student["average"]:.1f}</td>
                <td><span class="grade">{escape(student["grade"])}</span></td>
                <td><span class="result {result_class}">{escape(student["status"])}</span></td>
                <td>
                    <form method="post" class="delete-form">
                        <input type="hidden" name="action" value="delete">
                        <input type="hidden" name="roll_no" value="{escape(student["roll_no"])}">
                        <button class="delete-button" type="submit" aria-label="Delete {escape(student["name"])}">Delete</button>
                    </form>
                </td>
            </tr>
            """
        )

    if rows:
        table_content = "\n".join(rows)
    elif query:
        table_content = f'<tr><td class="empty" colspan="12">No student found for roll number “{escape(query)}”.</td></tr>'
    else:
        table_content = '<tr><td class="empty" colspan="12">No records yet. Add a student to get started.</td></tr>'

    notice = ""
    if message:
        notice = f'<p class="notice success" role="status">{escape(message)}</p>'
    elif error:
        notice = f'<p class="notice error" role="alert">{escape(error)}</p>'

    return f"""<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description" content="Manage student marks and academic performance.">
    <title>Student Performance | Academic Admin</title>
    <style>
        :root {{
            color-scheme: light;
            font-family: Inter, "Segoe UI", Arial, sans-serif;
            color: #17233c;
            background: #f3f6fb;
        }}
        * {{ box-sizing: border-box; }}
        body {{ margin: 0; min-width: 320px; }}
        .topbar {{
            display: flex; align-items: center; justify-content: space-between;
            padding: 18px max(24px, calc((100% - 1320px) / 2));
            color: white; background: #182743;
        }}
        .brand {{ display: flex; align-items: center; gap: 12px; }}
        .brand-mark {{
            display: grid; place-items: center; width: 40px; height: 40px;
            border-radius: 12px; color: #17233c; background: #a7f3d0;
            font-size: 19px; font-weight: 800;
        }}
        .brand strong {{ display: block; font-size: 15px; letter-spacing: .03em; }}
        .brand small {{ display: block; margin-top: 3px; color: #b6c4da; }}
        .backend-status {{ color: #a7f3d0; font-size: 13px; }}
        .backend-status::before {{
            content: ""; display: inline-block; width: 8px; height: 8px;
            margin-right: 8px; border-radius: 50%; background: currentColor;
        }}
        main {{ width: min(1320px, calc(100% - 40px)); margin: 38px auto 64px; }}
        .intro {{ display: flex; align-items: end; justify-content: space-between; gap: 24px; margin-bottom: 26px; }}
        .eyebrow {{ color: #60718d; font-size: 11px; font-weight: 800; letter-spacing: .14em; }}
        h1 {{ margin: 8px 0; font-size: clamp(26px, 4vw, 36px); letter-spacing: -.04em; }}
        .intro p {{ margin: 0; color: #71809a; }}
        .api-link {{ color: #2867c7; font-size: 13px; text-decoration: none; }}
        .api-link:hover {{ text-decoration: underline; }}
        .notice {{ margin: 0 0 20px; padding: 12px 15px; border-radius: 9px; font-size: 14px; }}
        .success {{ color: #12653d; background: #e7f8ef; }}
        .error {{ color: #a52727; background: #fff0ef; }}
        .layout {{ display: grid; grid-template-columns: minmax(270px, 340px) minmax(0, 1fr); gap: 20px; align-items: start; }}
        .panel {{ border: 1px solid #e4e9f1; border-radius: 14px; background: white; box-shadow: 0 8px 26px #1c31500a; }}
        .panel-heading {{ padding: 21px 22px 16px; border-bottom: 1px solid #edf0f5; }}
        .panel-heading h2 {{ margin: 0; font-size: 17px; }}
        .panel-heading p {{ margin: 6px 0 0; color: #78869c; font-size: 13px; }}
        .add-form {{ display: grid; gap: 14px; padding: 20px 22px 22px; }}
        label {{ display: grid; gap: 7px; color: #475671; font-size: 12px; font-weight: 700; }}
        input {{
            width: 100%; min-height: 40px; padding: 9px 11px;
            border: 1px solid #dce3ed; border-radius: 7px; color: #17233c;
            background: #fff; font: inherit; font-size: 13px;
        }}
        input:focus {{ outline: 3px solid #2c70d522; border-color: #2c70d5; }}
        .marks-title {{ margin: 1px 0 -4px; color: #475671; font-size: 12px; font-weight: 700; }}
        .marks-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 11px; }}
        .primary-button {{
            min-height: 43px; border: 0; border-radius: 8px; color: white;
            background: #2867c7; font: inherit; font-size: 13px; font-weight: 700; cursor: pointer;
        }}
        .primary-button:hover {{ background: #1e56aa; }}
        .records {{ min-width: 0; overflow: hidden; }}
        .records-head {{ display: flex; align-items: center; justify-content: space-between; gap: 16px; }}
        .count {{ color: #78869c; font-size: 12px; }}
        .search-form {{ display: flex; gap: 8px; padding: 16px 20px; border-bottom: 1px solid #edf0f5; }}
        .search-form input {{ max-width: 250px; }}
        .search-button, .clear-button {{
            display: inline-grid; place-items: center; min-height: 40px; padding: 0 14px;
            border: 1px solid #dce3ed; border-radius: 7px; color: #34445f;
            background: #fff; font: inherit; font-size: 12px; font-weight: 700;
            text-decoration: none; cursor: pointer;
        }}
        .search-button:hover, .clear-button:hover {{ background: #f3f6fb; }}
        .table-wrap {{ overflow-x: auto; }}
        table {{ width: 100%; border-collapse: collapse; white-space: nowrap; text-align: left; }}
        th {{ padding: 12px 13px; color: #73819a; background: #f8fafd; font-size: 10px; letter-spacing: .08em; }}
        td {{ padding: 13px; border-top: 1px solid #edf0f5; color: #4a5871; font-size: 12px; }}
        .roll {{ color: #2867c7; font-weight: 700; }}
        .student-name {{ color: #1c2a43; font-weight: 650; }}
        .grade, .result {{ display: inline-block; padding: 5px 8px; border-radius: 20px; font-size: 10px; font-weight: 800; }}
        .grade {{ color: #435d8a; background: #edf2fb; }}
        .pass {{ color: #147247; background: #e6f7ee; }}
        .fail {{ color: #a23a36; background: #fff0ef; }}
        .delete-form {{ margin: 0; }}
        .delete-button {{ border: 0; color: #a23a36; background: transparent; font: inherit; font-size: 11px; font-weight: 700; cursor: pointer; }}
        .delete-button:hover {{ text-decoration: underline; }}
        .empty {{ padding: 42px 18px; color: #8491a6; text-align: center; }}
        footer {{ margin-top: 22px; color: #8491a6; font-size: 12px; text-align: center; }}
        @media (max-width: 850px) {{
            .layout {{ grid-template-columns: 1fr; }}
            .add-form {{ grid-template-columns: 1fr 1fr; }}
            .marks-title, .marks-grid, .add-form .primary-button {{ grid-column: 1 / -1; }}
        }}
        @media (max-width: 560px) {{
            main {{ width: min(100% - 24px, 1320px); margin-top: 26px; }}
            .topbar {{ padding: 14px 16px; }}
            .backend-status {{ font-size: 0; }}
            .backend-status::before {{ width: 10px; height: 10px; margin: 0; }}
            .intro {{ align-items: start; }}
            .api-link {{ display: none; }}
            .add-form {{ grid-template-columns: 1fr; padding: 18px; }}
            .marks-title, .marks-grid, .add-form .primary-button {{ grid-column: auto; }}
            .records-head {{ align-items: start; flex-direction: column; }}
            .panel-heading {{ padding: 18px; }}
            .search-form {{ padding: 14px; }}
        }}
    </style>
</head>
<body>
    <header class="topbar">
        <div class="brand">
            <span class="brand-mark" aria-hidden="true">A</span>
            <div><strong>ACADEMIC ADMIN</strong><small>Student records backend</small></div>
        </div>
        <span class="backend-status">Backend connected</span>
    </header>
    <main>
        <section class="intro">
            <div>
                <span class="eyebrow">STUDENT MANAGEMENT</span>
                <h1>Performance dashboard</h1>
                <p>Add marks, review results, and manage student records.</p>
            </div>
            <a class="api-link" href="/health">Backend health ↗</a>
        </section>
        {notice}
        <div class="layout">
            <section class="panel">
                <div class="panel-heading">
                    <h2>Add student</h2>
                    <p>Enter marks out of 100 for each subject.</p>
                </div>
                <form method="post" class="add-form">
                    <input type="hidden" name="action" value="add">
                    <label>Roll number
                        <input name="roll_no" required maxlength="40" autocomplete="off" placeholder="e.g. 2026-001">
                    </label>
                    <label>Student name
                        <input name="name" required maxlength="100" autocomplete="name" placeholder="Full name">
                    </label>
                    <p class="marks-title">Subject marks</p>
                    <div class="marks-grid">
                        {''.join(f'<label>{escape(subject)}<input name="mark" type="number" min="0" max="100" step="any" required></label>' for subject in SUBJECTS)}
                    </div>
                    <button class="primary-button" type="submit">Save student record</button>
                </form>
            </section>
            <section class="panel records">
                <div class="panel-heading records-head">
                    <div><h2>Student records</h2><p>Search by roll number or review the full list.</p></div>
                    <span class="count">{len(records)} record{"s" if len(records) != 1 else ""}</span>
                </div>
                <form method="get" class="search-form" role="search">
                    <input name="q" value="{escape(query)}" aria-label="Search by roll number" placeholder="Enter roll number">
                    <button class="search-button" type="submit">Search</button>
                    <a class="clear-button" href="/">Clear</a>
                </form>
                <div class="table-wrap">
                    <table>
                        <thead><tr>
                            <th>ROLL NO.</th><th>STUDENT</th>
                            {''.join(f'<th>{escape(subject.upper())}</th>' for subject in SUBJECTS)}
                            <th>TOTAL</th><th>AVERAGE</th><th>GRADE</th><th>RESULT</th><th></th>
                        </tr></thead>
                        <tbody>{table_content}</tbody>
                    </table>
                </div>
            </section>
        </div>
        <footer>Student records are stored locally in the SQLite database beside this application.</footer>
    </main>
</body>
</html>"""


class StudentHandler(BaseHTTPRequestHandler):
    def send_html(self, content, status=200):
        body = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def redirect(self, message):
        self.send_response(303)
        self.send_header("Location", "/?" + urlencode({"message": message}))
        self.end_headers()

    def show_form_error(self, message, status):
        with connect_database() as connection:
            records = connection.execute(
                "SELECT * FROM students ORDER BY name, roll_no"
            ).fetchall()
        self.send_html(render_page(records, error=message), status)

    def do_GET(self):
        parsed_url = urlparse(self.path)
        if parsed_url.path == "/health":
            body = b'{"status":"ok","service":"student-performance"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed_url.path != "/":
            self.send_error(404, "Page not found")
            return

        params = parse_qs(parsed_url.query)
        query = params.get("q", [""])[0].strip()
        with connect_database() as connection:
            if query:
                records = connection.execute(
                    "SELECT * FROM students WHERE roll_no = ? ORDER BY name",
                    (query,),
                ).fetchall()
            else:
                records = connection.execute(
                    "SELECT * FROM students ORDER BY name, roll_no"
                ).fetchall()

        message = params.get("message", [""])[0]
        self.send_html(render_page(records, query=query, message=message))

    def do_POST(self):
        if urlparse(self.path).path != "/":
            self.send_error(404, "Page not found")
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(400, "Invalid request length")
            return
        if content_length <= 0 or content_length > 16384:
            self.send_error(400, "Invalid request size")
            return

        form_data = self.rfile.read(content_length).decode("utf-8", errors="replace")
        form = parse_qs(form_data, keep_blank_values=True)
        action = form.get("action", [""])[0]

        if action == "add":
            roll_no = form.get("roll_no", [""])[0].strip()
            name = form.get("name", [""])[0].strip()
            raw_marks = form.get("mark", [])
            if not roll_no or len(roll_no) > 40 or not name or len(name) > 100:
                self.show_form_error("Enter a roll number (up to 40 characters) and a name (up to 100 characters).", 400)
                return
            if len(raw_marks) != len(SUBJECTS):
                self.show_form_error("Enter a mark for every subject.", 400)
                return
            try:
                marks = [float(value) for value in raw_marks]
            except ValueError:
                self.show_form_error("Marks must be valid numbers between 0 and 100.", 400)
                return
            if any(mark < 0 or mark > 100 for mark in marks):
                self.show_form_error("Marks must be between 0 and 100.", 400)
                return

            total, average, grade, status = calculate_performance(marks)
            try:
                with connect_database() as connection:
                    connection.execute(
                        """
                        INSERT INTO students (roll_no, name, marks, total, average, grade, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (roll_no, name, ",".join(map(str, marks)), total, average, grade, status),
                    )
            except sqlite3.IntegrityError:
                self.show_form_error("That roll number already exists.", 409)
                return
            self.redirect("Student record saved.")
            return

        if action == "delete":
            roll_no = form.get("roll_no", [""])[0]
            with connect_database() as connection:
                cursor = connection.execute(
                    "DELETE FROM students WHERE roll_no = ?",
                    (roll_no,),
                )
            self.redirect("Student record deleted." if cursor.rowcount else "Student record was not found.")
            return

        self.send_error(400, "Invalid action")


def main():
    initialize_database()
    server = ThreadingHTTPServer((HOST, PORT), StudentHandler)
    print(f"Student Performance dashboard running at http://{HOST}:{PORT}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
