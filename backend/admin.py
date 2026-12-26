from . import audit
from flask import request, session, jsonify
from config import db
from models import (
    User,
    HR,
    Candidate,
    TestAssignment,
    TestResult,
    Employee,
    OfficeMap,
    Report,
)
from werkzeug.security import generate_password_hash
from sqlalchemy import or_


def admin_change_password(user_id=None):
    if "user_id" not in session or session.get("user_role") != "admin":
        return (jsonify({"error": "Unauthorized"}), 401)
    data = request.get_json()
    user_id = user_id or data.get("user_id")
    new_password = data.get("new_password")
    if not user_id or not new_password:
        return (jsonify({"error": "Missing user_id or new_password"}), 400)
    if not isinstance(new_password, str) or len(new_password) < 6:
        return (jsonify({"error": "Password must be at least 6 characters"}), 400)
    try:
        user = User.query.get(user_id)
        if not user:
            return (jsonify({"error": "User not found"}), 404)
        audit.invalidate(user.id)
        user.password = generate_password_hash(new_password)
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def admin_delete_user(user_id):
    if "user_id" not in session or session.get("user_role") != "admin":
        return (jsonify({"error": "Unauthorized"}), 401)
    try:
        user = User.query.get(user_id)
        if not user:
            return (jsonify({"error": "User not found"}), 404)
        if user.role == "admin":
            return (jsonify({"error": "Cannot delete admin user"}), 403)
        if user.role == "hr":
            hr = HR.query.filter_by(user_id=user.id).first()
            if hr:
                TestAssignment.query.filter_by(assigned_by=hr.id).delete()
                OfficeMap.query.filter_by(hr_id=hr.id).delete()
                Report.query.filter_by(hr_id=hr.id).delete()
                db.session.delete(hr)
        elif user.role == "candidate":
            candidate = Candidate.query.filter_by(user_id=user.id).first()
            if candidate:
                assignments = TestAssignment.query.filter_by(
                    candidate_id=candidate.id
                ).all()
                for assignment in assignments:
                    TestResult.query.filter_by(assignment_id=assignment.id).delete()
                    db.session.delete(assignment)
                db.session.delete(candidate)
        elif user.role == "employee":
            employee = Employee.query.filter_by(user_id=user.id).first()
            if employee:
                db.session.delete(employee)
        audit.forget(user.id)
        db.session.delete(user)
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def search_hr():
    if "user_id" not in session or session.get("user_role") != "admin":
        return (jsonify({"error": "Unauthorized"}), 401)
    search_term = request.args.get("term", "")
    try:
        hr_list = (
            db.session.query(HR.id, User.surname, User.name, User.phone)
            .join(User, HR.user_id == User.id)
            .filter(
                or_(
                    User.phone.ilike(f"%{search_term}%"),
                    User.surname.ilike(f"%{search_term}%"),
                    User.name.ilike(f"%{search_term}%"),
                )
            )
            .limit(10)
            .all()
        )
        results = [
            {"id": hr.id, "name": f"{hr.surname} {hr.name}", "phone": hr.phone}
            for hr in hr_list
        ]
        return jsonify(results)
    except Exception as e:
        return (jsonify({"error": str(e)}), 500)


def reassign_candidate(candidate_id=None):
    if "user_id" not in session or session.get("user_role") != "admin":
        return (jsonify({"error": "Unauthorized"}), 401)
    data = request.get_json()
    candidate_id = candidate_id or data.get("candidate_id")
    new_hr_id = data.get("new_hr_id")
    if not candidate_id or not str(new_hr_id).isdecimal() or len(str(new_hr_id)) > 10:
        return (jsonify({"error": "Missing candidate_id or new_hr_id"}), 400)
    try:
        candidate = Candidate.query.get(candidate_id)
        if not candidate:
            return (jsonify({"error": "Candidate not found"}), 404)
        new_hr = HR.query.get(new_hr_id)
        if not new_hr:
            return (jsonify({"error": "HR not found"}), 404)
        candidate.hr_id = new_hr.id
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def admin_get_all_data():
    if "user_id" not in session or session.get("user_role") != "admin":
        return (jsonify({"error": "Unauthorized"}), 401)
    try:
        users = User.query.all()
        users_data = [
            {
                "id": u.id,
                "name": f"{u.surname} {u.name}",
                "role": u.role,
                "email": u.mail,
                "phone": u.phone,
            }
            for u in users
        ]
        hr_list = HR.query.options(
            db.joinedload(HR.user),
            db.joinedload(HR.candidates).joinedload(Candidate.user),
        ).all()
        hr_candidates_data = []
        for hr in hr_list:
            for candidate in hr.candidates:
                hr_candidates_data.append(
                    {
                        "hr_id": hr.user.id,
                        "hr_name": f"{hr.user.surname} {hr.user.name}",
                        "hr_phone": hr.user.phone,
                        "candidate_id": candidate.user.id,
                        "candidate_name": f"{candidate.user.surname} {candidate.user.name}",
                        "status": candidate.status,
                    }
                )
        candidates = Candidate.query.options(
            db.joinedload(Candidate.user),
            db.joinedload(Candidate.test_assignments).joinedload(TestAssignment.test),
            db.joinedload(Candidate.test_assignments).joinedload(
                TestAssignment.results
            ),
        ).all()
        tests_resumes_data = []
        for candidate in candidates:
            tests_info = []
            for assignment in candidate.test_assignments:
                tests_info.append(
                    {
                        "test_name": assignment.test.name,
                        "status": "Пройден" if assignment.completed else "Ожидает",
                        "result": f"{assignment.results.score}/{assignment.results.max_score}"
                        if assignment.results
                        else "-",
                    }
                )
            tests_resumes_data.append(
                {
                    "candidate_id": candidate.user.id,
                    "candidate_name": f"{candidate.user.surname} {candidate.user.name}",
                    "tests": tests_info,
                    "resume": bool(candidate.resume_filename),
                    "resume_date": candidate.application_date.strftime("%d.%m.%Y")
                    if candidate.application_date
                    else "-",
                }
            )
        return jsonify(
            {
                "users": users_data,
                "hr_candidates": hr_candidates_data,
                "tests_resumes": tests_resumes_data,
                "stats": {
                    "total_users": len(users_data),
                    "candidates": len(
                        [u for u in users_data if u["role"] == "candidate"]
                    ),
                    "hr_managers": len([u for u in users_data if u["role"] == "hr"]),
                    "employees": len(
                        [u for u in users_data if u["role"] == "employee"]
                    ),
                },
            }
        )
    except Exception as e:
        return (jsonify({"error": str(e)}), 500)
