"""JSON projections for individual resources."""

from flask import g, jsonify
from config import db
from models import (
    User,
    HR,
    Candidate,
    Test,
    TestQuestion,
    TestAssignment,
    TestResult,
    Report,
    OfficeMap,
    MapAccess,
    Employee,
)
from sqlalchemy.orm import joinedload, selectinload, defer


def identity(u):
    return dict(id=u.id, role=u.role, email=u.mail, name=u.name, surname=u.surname, phone=u.phone)


def recruiter():
    return HR.query.filter_by(user_id=g.user.id).first_or_404()


def overview():
    counts = dict(
        db.session.query(User.role, db.func.count(User.id))
        .filter(User.role != "admin")
        .group_by(User.role)
        .all()
    )
    stats = dict(
        total_users=sum(counts.values()),
        candidates=counts.get("candidate", 0),
        employees=counts.get("employee", 0),
        hr_managers=counts.get("hr", 0),
    )
    from flask import request
    if request.args.get("counts")=="1":
        return jsonify(stats=stats)
    recent = (
        TestResult.query.options(
            joinedload(TestResult.user),
            joinedload(TestResult.test),
            defer(TestResult.answers),
            defer(TestResult.detailed_results),
        )
        .join(User, User.id==TestResult.user_id).filter(User.role=="candidate")
        .order_by(TestResult.id.desc())
        .limit(5)
        .all()
    )
    return jsonify(
        stats=stats,
        results=[
            dict(
                id=r.id,
                name=r.user.name, phone=r.user.phone,
                surname=r.user.surname,
                test=r.test.name,
                score=r.score,
                max_score=r.max_score,
            )
            for r in recent
            if r.user and r.test
        ],
    )


def users():
    from flask import request,abort
    role=request.args.get("role")
    q=User.query.filter(User.role != "admin")
    if role:
        if role not in ("candidate","employee","hr"):abort(400)
        q=q.filter_by(role=role)
    rows=q.order_by(User.id).all()
    results={}
    if role=="candidate":
        for r in TestResult.query.join(User, User.id==TestResult.user_id).filter(User.role=="candidate").options(joinedload(TestResult.test),defer(TestResult.answers),defer(TestResult.detailed_results)).order_by(TestResult.id.desc()):
            if r.test:results.setdefault(r.user_id,[]).append(dict(id=r.id,title=r.test.name,score=r.score,total=r.max_score))
    return jsonify(
        users=[
            dict(**identity(u), has_password=bool(u.password), **({"results":results.get(u.id,[])} if role=="candidate" else {}))
            for u in rows
        ]
    )


def teams():
    rows = HR.query.options(
        joinedload(HR.user),
        selectinload(HR.candidates)
        .defer(Candidate.resume_file)
        .joinedload(Candidate.user),
    ).all()
    groups = {
        h.id: dict(
            hr_info=dict(
                id=h.id, name=h.user.name, surname=h.user.surname, phone=h.user.phone
            ),
            candidates=[
                dict(
                    id=c.id,
                    name=c.user.name,
                    surname=c.user.surname,
                    phone=c.user.phone,
                    mail=c.user.mail,
                    status=c.status,
                )
                for c in h.candidates
            ],
        )
        for h in rows
    }
    return jsonify(teams=list(groups.values()))


def history():
    rows = (
        db.session.query(
            User.id.label("user_id"),
            User.name,
            User.phone,
            User.surname,
            Candidate.id.label("candidate_id"),
            Candidate.resume_filename,
            Candidate.application_date,
            Candidate.hr_id.label("owner"),
            TestAssignment.id.label("assignment_id"),
            TestAssignment.completed,
            Test.name.label("test_name"),
            TestResult.score,
            TestResult.max_score,
        )
        .join(Candidate, User.id == Candidate.user_id)
        .outerjoin(TestAssignment, Candidate.id == TestAssignment.candidate_id)
        .outerjoin(Test, Test.id == TestAssignment.test_id)
        .outerjoin(TestResult, TestResult.assignment_id == TestAssignment.id)
        .all()
    )
    return jsonify(items=[dict(r._mapping) for r in rows], current_hr_id=recruiter().id)


def pool():
    return (
        Candidate.query.filter_by(hr_id=recruiter().id)
        .options(defer(Candidate.resume_file), joinedload(Candidate.user))
        .order_by(Candidate.id)
        .all()
    )


def candidates():
    rows = pool()
    return jsonify(
        candidates=[
            dict(
                id=c.id,
                user=identity(c.user),
                phone=c.user.phone,
                vacancy=c.status,
                resume=c.resume_filename,
            )
            for c in rows
        ]
    )


def tests():
    h = recruiter()
    rows = (
        Test.query.filter_by(hr_id=h.id)
        .options(selectinload(Test.questions).load_only(TestQuestion.id))
        .order_by(Test.id.desc())
        .all()
    )
    choices = (
        db.session.query(Candidate.id, User.surname, User.name, User.phone)
        .join(User, User.id == Candidate.user_id)
        .filter(Candidate.hr_id == h.id)
        .order_by(Candidate.id)
        .all()
    )
    return jsonify(
        tests=[
            dict(
                id=t.id,
                name=t.name,
                description=t.description,
                questions=len(t.questions),
            )
            for t in rows
        ],
        candidates=[dict(c._mapping) for c in choices],
    )


def test_details(t, keys):
    questions = []
    for q in sorted(t.questions, key=lambda q: q.order_num):
        entry = dict(
            id=q.id,
            type=q.question_type,
            text=q.question_text,
            points=q.points,
            options=q.options,
        )
        if keys:
            entry["correct_answer"] = q.correct_answer
        questions.append(entry)
    return dict(id=t.id, name=t.name, description=t.description, questions=questions)


def assignments():
    return TestAssignment.query.options(
        joinedload(TestAssignment.candidate)
        .defer(Candidate.resume_file)
        .joinedload(Candidate.user),
        joinedload(TestAssignment.test),
        joinedload(TestAssignment.results)
        .defer(TestResult.answers)
        .defer(TestResult.detailed_results),
    )


def summary(a):
    r = a.results
    return dict(
        id=a.id,
        test_id=a.test_id,
        name=a.test.name,
        candidate_id=a.candidate_id,
        completed=a.completed,
        result_id=r.id if r else None,
        completed_at=r.completed_at.isoformat() if r and r.completed_at else None,
        score=r.score if r else None,
        max_score=r.max_score if r else None,
    )


def results():
    query = assignments()
    if g.user.role != "admin":
        query = query.filter_by(assigned_by=recruiter().id)
    rows = [
        a
        for a in query.order_by(TestAssignment.id.desc()).all()
        if a.candidate and a.test
    ]
    return jsonify(
        assignments=[
            dict(
                **summary(a),
                phone=a.candidate.user.phone, candidate=a.candidate.user.surname + " " + a.candidate.user.name,
            )
            for a in rows
        ]
    )


def resumes():
    rows = pool()
    t = (
        Test.query.filter_by(hr_id=recruiter().id, name="Резюме")
        .order_by(Test.id.desc())
        .first()
    )
    items = assignments().filter_by(test_id=t.id).all() if t else []
    return jsonify(
        test_id=t.id if t else None,
        assignments=[summary(a) for a in items],
        candidates=[
            dict(id=c.id, name=c.user.name, surname=c.user.surname, phone=c.user.phone, vacancy=c.status)
            for c in rows
        ],
    )


def report_list():
    rows = (
        Report.query.filter_by(hr_id=recruiter().id)
        .options(defer(Report.binary_data), defer(Report.text))
        .order_by(Report.id.desc())
        .all()
    )
    return jsonify(
        reports=[
            dict(
                id=r.id,
                name=r.name,
                is_binary=r.is_binary,
                created_at=r.created_at.isoformat(),
            )
            for r in rows
        ]
    )


def office():
    query = OfficeMap.query
    if g.user.role in ("admin", "hr"):
        query = query.filter_by(hr_id=recruiter().id)
    else:
        query = query.join(MapAccess).filter(MapAccess.user_id == g.user.id)
    rows = query.options(defer(OfficeMap.image_data)).all()
    return jsonify(
        maps=[
            dict(id=m.id, name=m.name, created_at=m.created_at.isoformat())
            for m in rows
        ]
    )


def candidate():
    return (
        Candidate.query.options(defer(Candidate.resume_file))
        .filter_by(user_id=g.user.id)
        .first_or_404()
    )


def profile():
    c = candidate()
    return jsonify(
        user=identity(g.user), id=c.id, resume=c.resume_filename, vacancy=c.status
    )


def contact():
    h = candidate().hr
    return jsonify(
        recruiter=dict(
            name=h.user.surname + " " + h.user.name,
            email=h.user.mail,
            phone=h.user.phone,
        )
        if h
        else None
    )


def mine():
    rows = (
        assignments()
        .filter_by(candidate_id=candidate().id)
        .order_by(TestAssignment.id.desc())
        .all()
    )
    return jsonify(assignments=[summary(a) for a in rows])


def employee():
    e = Employee.query.filter_by(user_id=g.user.id).first_or_404()
    return jsonify(user=identity(g.user), position=e.position, skills=e.additional_info)
