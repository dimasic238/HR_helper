from . import audit
from .files import attachment
from flask import request, session, abort, jsonify
from config import db
from models import (
    User,
    HR,
    Candidate,
    Test,
    TestQuestion,
    TestAssignment,
    TestResult,
    Employee,
)
from werkzeug.utils import secure_filename
from datetime import datetime, timezone


def hire_candidate(candidate_id):
    if "user_id" not in session or session.get("user_role") != "hr":
        return (jsonify({"error": "Unauthorized"}), 401)
    try:
        evaluation_data = request.get_json()
        candidate = (
            Candidate.query.filter_by(user_id=candidate_id)
            .join(HR)
            .filter(HR.user_id == session["user_id"])
            .first()
        )
        if not candidate:
            return (jsonify({"error": "Candidate not found"}), 404)
        user = User.query.get(candidate_id)
        if not user or user.role != "candidate":
            return (jsonify({"error": "User not found or not a candidate"}), 404)
        evaluation_text = f"Должность: {evaluation_data['position']}\nКреативность: {evaluation_data['creativity']}/10\nТехнические навыки: {evaluation_data['tech_skills']}/10\nКоммуникация: {evaluation_data['communication']}/10\nТайм-менеджмент: {evaluation_data['time_management']}/10\nРабота в команде: {evaluation_data['teamwork']}/10"
        audit.invalidate(user.id)
        user.role = "employee"
        new_employee = Employee(
            user_id=user.id,
            position=evaluation_data["position"],
            additional_info=evaluation_text,
            hire_date=datetime.now(timezone.utc),
        )
        db.session.add(new_employee)
        db.session.delete(candidate)
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        print(f"Error hiring candidate: {str(e)}")
        return (jsonify({"error": str(e)}), 500)


def reject_candidate(candidate_id):
    if "user_id" not in session or session.get("user_role") != "hr":
        return (jsonify({"error": "Unauthorized"}), 401)
    try:
        candidate = (
            Candidate.query.filter_by(user_id=candidate_id)
            .join(HR)
            .filter(HR.user_id == session["user_id"])
            .first()
        )
        if not candidate:
            return (jsonify({"error": "Candidate not found"}), 404)
        user = User.query.get(candidate_id)
        if user and user.role == "candidate":
            audit.forget(user.id)
            db.session.delete(user)
        db.session.delete(candidate)
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def download_candidate_resume(candidate_id):
    if "user_id" not in session or session.get("user_role") not in ("admin", "hr"):
        abort(403)
    candidate = Candidate.query.get_or_404(candidate_id)
    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr or candidate.hr_id != hr.id:
        abort(403)
    if not candidate.resume_file:
        abort(404, description="Резюме не найдено")
    return attachment(
        candidate.resume_file, candidate.resume_content_type, candidate.resume_filename
    )


def get_employees():
    if "user_id" not in session or session.get("user_role") != "hr":
        return (jsonify({"error": "Unauthorized"}), 403)
    employees = (
        db.session.query(Employee, User).join(User, Employee.user_id == User.id).all()
    )
    return jsonify(
        {
            "employees": [
                {
                    "id": user.id,
                    "name": f"{user.surname} {user.name}",
                    "position": employee.position, "phone": user.phone,
                }
                for employee, user in employees
            ]
        }
    )


def upload_resume(candidate_id):
    if "user_id" not in session or session.get("user_role") != "candidate":
        return (jsonify({"error": "Unauthorized"}), 401)
    candidate = Candidate.query.get_or_404(candidate_id)
    if candidate.user_id != session["user_id"]:
        return (jsonify({"error": "Forbidden"}), 403)
    if "resume" not in request.files:
        return (jsonify({"error": "No file uploaded"}), 400)
    file = request.files["resume"]
    if file.filename == "":
        return (jsonify({"error": "No selected file"}), 400)
    try:
        candidate.resume_file = file.read()
        candidate.resume_filename = secure_filename(file.filename)
        candidate.resume_content_type = file.mimetype
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def download_resume(candidate_id):
    if "user_id" not in session or session.get("user_role") != "candidate":
        abort(403)
    candidate = Candidate.query.get_or_404(candidate_id)
    if candidate.user_id != session["user_id"]:
        abort(403)
    if not candidate.resume_file:
        abort(404)
    return attachment(
        candidate.resume_file, candidate.resume_content_type, candidate.resume_filename
    )


def compare_candidates_data():
    if "user_id" not in session or session.get("user_role") != "hr":
        return (jsonify({"error": "Unauthorized"}), 401)
    candidate_ids = request.args.get("candidate_ids", "").split(",")
    if (
        not 2 <= len(set(candidate_ids)) <= 10
        or len(candidate_ids) > 10
        or (not all((i.isdecimal() for i in candidate_ids)))
    ):
        return (jsonify({"error": "Необходимо выбрать минимум 2 кандидата"}), 400)
    try:
        hr = HR.query.filter_by(user_id=session["user_id"]).first()
        resume_test = (
            Test.query.filter_by(hr_id=hr.id, name="Резюме")
            .order_by(Test.id.desc())
            .first()
        )
        if not resume_test:
            return (jsonify({"error": 'Тест "Резюме" не найден'}), 404)
        candidates_data = []
        questions_data = []
        questions = (
            TestQuestion.query.filter_by(test_id=resume_test.id)
            .order_by(TestQuestion.order_num)
            .all()
        )
        for question in questions:
            questions_data.append(
                {
                    "id": question.id,
                    "text": question.question_text,
                    "type": question.question_type,
                    "correct_answer": question.correct_answer,
                    "points": question.points,
                }
            )
        for candidate_id in candidate_ids:
            result = TestResult.query.filter_by(
                test_id=resume_test.id, user_id=candidate_id
            ).first()
            if not result:
                continue
            candidate = (
                Candidate.query.filter_by(user_id=candidate_id)
                .join(HR)
                .filter(HR.user_id == session["user_id"])
                .first()
            )
            if not candidate:
                continue
            user = candidate.user
            candidates_data.append(
                {
                    "id": candidate_id,
                    "name": f"{user.surname} {user.name}",
                    "vacancy": candidate.status,
                    "answers": result.answers,
                    "question_scores": {
                        dr["question_id"]: dr["score"] for dr in result.detailed_results
                    },
                }
            )
        return jsonify({"questions": questions_data, "candidates": candidates_data})
    except Exception as e:
        return (jsonify({"error": str(e)}), 500)


def compare_candidates():
    if "user_id" not in session or session.get("user_role") != "hr":
        abort(403)
    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr:
        abort(403)
    resume_test = (
        Test.query.filter_by(hr_id=hr.id, name="Резюме")
        .order_by(Test.id.desc())
        .first()
    )
    if not resume_test:
        abort(403)
    if request.method == "POST":
        selected_answers = request.get_json().get("selected_answers", [])
        allowed = {str(c.user_id) for c in Candidate.query.filter_by(hr_id=hr.id).all()}
        if (
            not isinstance(selected_answers, list)
            or not selected_answers
            or (
                not all(
                    (
                        isinstance(a, dict)
                        and str(a.get("candidate_id")) in allowed
                        and (type(a.get("points")) is int)
                        and (0 <= a["points"] <= 1000)
                        for a in selected_answers
                    )
                )
            )
        ):
            return (jsonify(error="Проверьте выбранные ответы"), 400)
        candidate_scores = {}
        for answer in selected_answers:
            candidate_id = answer["candidate_id"]
            points = answer["points"]
            candidate_scores[candidate_id] = (
                candidate_scores.get(candidate_id, 0) + points
            )
        max_score = max(candidate_scores.values()) if candidate_scores else 0
        best_candidates = [
            cand_id for cand_id, score in candidate_scores.items() if score == max_score
        ]
        return jsonify({"best_candidates": best_candidates, "scores": candidate_scores})
    candidates = (
        Candidate.query.filter_by(hr_id=hr.id)
        .options(
            db.joinedload(Candidate.user),
            db.joinedload(Candidate.test_assignments).joinedload(
                TestAssignment.results
            ),
        )
        .all()
    )
    candidates_with_resume = []
    for candidate in candidates:
        assignment = next(
            (
                a
                for a in candidate.test_assignments
                if a.test_id == resume_test.id and a.completed and a.results
            ),
            None,
        )
        if assignment:
            candidates_with_resume.append(
                {
                    "id": candidate.id,
                    "user_id": candidate.user_id,
                    "name": f"{candidate.user.surname} {candidate.user.name}",
                    "vacancy": candidate.status,
                    "results": assignment.results,
                }
            )
    return jsonify(
        candidates=[
            dict(
                id=c["id"],
                user_id=c["user_id"],
                name=c["name"],
                vacancy=c["vacancy"],
                score=c["results"].score,
            )
            for c in candidates_with_resume
        ]
    )
