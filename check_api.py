"""Run directly. Uses a separate in-memory database for every process."""

from pathlib import Path
import config
from flask import Flask


def temporary_app():
    app = Flask(__name__)
    app.config.update(
        TESTING=True,
        SECRET_KEY="test-only",
        SQLALCHEMY_DATABASE_URI="sqlite://",
        ADMIN_EMAIL="admin@example.com",
    )
    config.db.init_app(app)
    return app


config.create_app = temporary_app
from routes import app, db
from models import User, HR, Candidate, TestResult, TestQuestion
from werkzeug.security import generate_password_hash

with app.app_context():
    db.create_all()
    pw = generate_password_hash("test-user")
    for i, role in enumerate(["admin", "candidate", "candidate"], 1):
        db.session.add(
            User(
                id=i,
                mail=f"{i}@example.com",
                name="A",
                surname="B",
                role=role,
                password=pw,
            )
        )
    db.session.add(HR(id=1, user_id=1))
    db.session.add_all([Candidate(id=i, user_id=i + 1, hr_id=1) for i in [1, 2]])
    db.session.commit()


def login(i):
    c = app.test_client()
    assert (
        c.post(
            "/api/v1/auth/login", json=dict(email=f"{i}@example.com", password="test-user")
        ).status_code
        == 200
    )
    return c


base = "/api/v1/"
a, b, c = map(login, [1, 2, 3])
assert app.test_client().post(base + "tests/drafts", json={}).status_code == 401
assert a.post(base + "tests/drafts", json={}).status_code == 400
assert a.post(base+"tests/drafts", json=dict(num_questions=1)).status_code == 201
data = dict(
    test_id=1,
    test_name="Demo",
    questions=[
        dict(text="Pick one", type="single", options=["a", "b"], correct_answer=["a"])
    ],
)
assert a.put(base + "tests/1", json=data).json["success"]
for i in [1, 2]:
    payload = dict(test_id=1, candidate_id=i)
    assert a.post(base + "assignments", json=payload).json["success"]
    assert a.post(base + "assignments", json=payload).status_code == 409
with app.app_context():
    key = str(TestQuestion.query.one().id)
assert c.post(base + "assignments/1/answers", json={key: "a"}).status_code == 403
for i, client, answer in [(1, b, "a"), (2, c, "b")]:
    path = base + f"assignments/{i}/answers"
    assert client.post(path, json={key: answer}).json["success"]
    assert client.post(path, json={key: answer}).status_code == 409
    assert a.get(f"/api/v1/results/{i}").status_code == 200
assert a.put(base + "tests/1", json=data).json["test_id"] != 1
with app.app_context():
    assert [r.score for r in TestResult.query.order_by(TestResult.id)] == [1, 0]
    assert TestQuestion.query.filter_by(test_id=1).one().id == int(key)
m = dict(name="Office", image_data="data:image/png;base64,AA==")
assert b.post(base + "maps", json=m).status_code == 403
assert a.post(base + "maps", json=m).json["success"]
assert a.put(base + "maps/1", json=m).json["success"]
assert a.get("/api/v1/maps/1").status_code == 200
print("API checks passed")
