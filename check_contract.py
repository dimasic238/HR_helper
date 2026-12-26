"""Run as a standalone process. A temporary SQLite database is created in memory."""

from io import BytesIO
from flask import Flask
import config
from werkzeug.security import generate_password_hash


def temp():
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY="test-only",
        TESTING=True,
        SQLALCHEMY_DATABASE_URI="sqlite://",
        ADMIN_EMAIL="admin@example.com",
        UPLOAD_FOLDER="static/uploads",
    )
    config.db.init_app(app)
    return app


config.create_app = temp
from routes import app
from models import User, HR, db
from backend.api import catalog

with app.app_context():
    assert db.engine.url.database in ("", None, ":memory:")
    db.create_all()
    db.session.add(
        User(
            id=1,
            name="Админ",
            surname="Тест",
            mail="admin@example.com",
            role="admin",
            phone="79000000000",
            password=generate_password_hash("Testing1"),
        )
    )
    db.session.add(HR(id=1, user_id=1))
    db.session.commit()

covered = set()


def call(client, method, path, body=None, expected=None, form=None, fragment=False):
    route = "/api/v1/" + path
    headers = {"X-View": "fragment"} if fragment else {}
    r = client.open(route, method=method, json=body, data=form, headers=headers)
    assert r.headers.get("X-Request-ID"), (method, path, r.status_code)
    if expected:
        assert (
            r.status_code == expected
            and r.is_json
            and r.json.get("code")
            and not r.json["success"]
        ), (method, path, r.status_code, r.data[:120])
        return
    assert 200 <= r.status_code < 300, (method, path, r.status_code, r.data[:150])
    endpoint = app.url_map.bind("localhost").match(route.split("?")[0], method=method)[
        0
    ]
    covered.add(endpoint)
    assert r.is_json,(method,path,r.mimetype)
    d=r.json
    assert "html" not in d and "redirect_url" not in d
    assert d['success'] and d['request_id']==r.headers['X-Request-ID']
    if 'file' in d:
        from base64 import b64decode
        assert d['file']['mime'] and d['file']['name']
        return b64decode(d['file']['base64'],validate=True)
    return d


def auth(email):
    c = app.test_client()
    call(c, "POST", "auth/login", dict(email=email, password="Testing1"))
    return c


guest = app.test_client()
call(guest, "GET", "health")
call(guest, "GET", "dashboard", expected=401)
call(guest, "GET", "auth/login", expected=405)
call(guest, "GET", "missing", expected=404)
call(guest, "POST", "auth/login", {}, 400)
call(
    guest, "POST", "auth/login", dict(email="admin@example.com", password="wrong"), 401
)
for i in range(1, 7):
    data = dict(
        user_type="hr" if i == 1 else "candidate",
        name="Тест",
        surname=str(i),
        phone="7900000000" + str(i),
        email=f"u{i}@example.com",
        password="Testing1",
        vacancy="QA",
        hr_phone="79000000001",
    )
    call(guest, "POST", "auth/register", data)
call(guest, "POST", "auth/register", data, 422)
a = auth("admin@example.com")
h = auth("u1@example.com")
b = auth("u2@example.com")
c = auth("u3@example.com")
call(h, "GET", "admin/users", expected=403)
for path in [
    "auth/me",
    "dashboard",
    "admin/users",
    "admin/teams",
    "admin/assessments",
    "admin/export",
    "admin/recruiters?term=790",
    "admin/users/7/password",
]:
    call(a, "GET", path)
old_session=auth("u6@example.com")
call(a, "PUT", "admin/users/7/password", dict(new_password="Changed1"))
call(old_session,"GET","auth/me",expected=401)
call(a, "DELETE", "admin/users/7")
call(a, "PATCH", "admin/candidates/1/recruiter", dict(new_hr_id=2))
call(
    b, "PUT", "candidates/1/resume", form={"resume": (BytesIO(b"%PDF-1.6"), "demo.pdf")}
)
call(h, "GET", "candidates/1/resume")
call(c, "GET", "candidates/1/resume", expected=403)
for path in ["candidate/profile", "candidate/recruiter", "candidate/assignments"]:
    call(b, "GET", path)
for path in [
    "candidates",
    "candidates/resumes",
    "candidates/options",
    "employees",
    "tests",
    "results",
    "reports",
    "maps",
    "notes",
]:
    call(h, "GET", path)


def draft():
    return call(h, "POST", "tests/drafts", dict(num_questions=1))["test_id"]


tid = draft()
data = dict(
    test_name="Резюме",
    questions=[
        dict(
            type="single",
            text="Выберите вариант",
            points=2,
            options=["Да", "Нет"],
            correct_answer=["Да"],
        )
    ],
)
call(h,"POST","tests",dict(**data,test_id=tid),405)
call(h, "PUT", f"tests/{tid}", data)
call(h, "DELETE", f"tests/{draft()}")
q = str(call(h, "GET", f"tests/{tid}", fragment=True)["test"]["questions"][0]["id"])
for client, i in [(b, 1), (c, 2)]:
    payload = dict(test_id=tid, candidate_id=i)
    aid = call(h, "POST", "assignments", payload)["assignment_id"]
    call(h, "POST", "assignments", payload, 409)
    d = call(client, "GET", f"assignments/{aid}", fragment=True)
    assert "correct_answer" not in d["test"]["questions"][0]
    rid = call(client, "POST", f"assignments/{aid}/answers", {q: "Да"})["result_id"]
    call(client, "POST", f"assignments/{aid}/answers", {q: "Да"}, 409)
    call(h, "PATCH", f"results/{rid}", {q: 3}, 400)
    call(h, "PATCH", f"results/{rid}", {q: 1})
    assert call(client, "GET", f"results/{rid}", fragment=True)["result"]["score"] == 1
call(b, "GET", "results/2", expected=403)
call(h, "GET", "comparisons/options", fragment=True)
call(h, "GET", "comparisons?candidate_ids=3,4")
call(
    h, "POST", "comparisons", dict(selected_answers=[dict(candidate_id="3", points=1)])
)
for path in ["admin/users", "admin/teams", "admin/assessments"]:
    call(a, "GET", path, fragment=True)
for path in ["tests", "candidates", "candidates/resumes", "results"]:
    call(h, "GET", path, fragment=True)
note = dict(title="Тест", content="Содержание")
call(h, "PUT", "notes/current", note)
call(h, "GET", "notes/current")
call(h, "DELETE", "notes/current")
nid = call(h, "POST", "notes", note)["note"]["id"]
call(h, "PUT", f"notes/{nid}", note)
call(h, "DELETE", f"notes/{nid}")
report_id = call(h, "POST", "reports", note)["report_id"]
call(
    h, "POST", "reports/uploads", form={"report": (BytesIO(b"%PDF-1.6"), "example.pdf")}
)
call(h, "GET", "reports", fragment=True)
call(h, "GET", f"reports/{report_id}")
call(h, "GET", f"reports/{report_id}/file")
assert call(h, "GET", f"reports/{report_id}/export/pdf").startswith(b"%PDF")
assert call(h, "GET", f"reports/{report_id}/export/word").startswith(b"PK")
call(h, "DELETE", f"reports/{report_id}")
call(
    h,
    "POST",
    "candidates/3/hire",
    dict(
        position="QA",
        creativity=5,
        tech_skills=6,
        communication=7,
        time_management=8,
        teamwork=9,
    ),
)
call(h, "POST", "candidates/4/reject", {})
e = auth("u4@example.com")
call(e, "GET", "employee/profile")
m = dict(name="Карта", image_data="data:image/png;base64,AA==")
mid = call(h, "POST", "maps", m)["map_id"]
call(
    h,
    "POST",
    "maps/uploads",
    form={"name": "Офис", "image": (BytesIO(b"demo"), "upload.png")},
)
call(h, "PUT", f"maps/{mid}", m)
call(h, "GET", f"maps/{mid}/access")
call(h, "PUT", f"maps/{mid}/access", dict(users=[5]))
call(h, "GET", f"maps/{mid}/members")
call(e, "GET", f"maps/{mid}")
call(b, "GET", f"maps/{mid}", expected=403)
call(h, "DELETE", f"maps/{mid}")
audit = "admin/audit/"
call(h,"GET",audit+"sessions",expected=403)
call(guest,"GET",audit+"accounts",expected=401)
rows=call(a,"GET",audit+"accounts")["users"]
assert any(u["last_login"] and u["registered"] for u in rows)
assert all("password" not in u for u in rows)
assert all("results" not in u for u in call(a,"GET","admin/users?role=employee")["users"])
assert any(u["results"] for u in call(a,"GET","admin/users?role=candidate")["users"])
sessions=call(a,"GET",audit+"sessions")["sessions"]
assert all("token" not in s for s in sessions)
sid=next(s["id"] for s in sessions if s["email"]=="u1@example.com")
call(a,"DELETE",audit+"sessions/"+str(sid))
call(h,"GET","auth/me",expected=401)
h=auth("u1@example.com")
call(a,"PATCH",audit+"accounts/1",dict(blocked=True),403)
call(a,"PATCH",audit+"accounts/2",dict(blocked=True))
call(h,"GET","auth/me",expected=401)
call(h,"POST","auth/login",dict(email="u1@example.com",password="Testing1"),403)
call(a,"PATCH",audit+"accounts/2",dict(blocked=False))
call(h,"GET","auth/me",expected=401)
h=auth("u1@example.com")
events=call(a,"GET",audit+"events?kind=login")["events"]
assert {200,401,403} <= {e["status"] for e in events}
assert "Testing1" not in str(events)
personal=call(a,"GET",audit+"events?kind=login&user_id=2")["events"]
assert personal and all(e["actor"]=="u1@example.com" for e in personal)
assert any(r["errors"] for r in call(a,"GET",audit+"stats")["routes"])
call(a, "POST", "auth/logout", {})
call(a, "GET", "auth/me", expected=401)
missing = [
    (m, p) for m, p, _, _, endpoint, _ in catalog if "api." + endpoint not in covered
]
assert not missing, missing
print(f"Verified {len(covered)} API operations on temporary SQLite")
