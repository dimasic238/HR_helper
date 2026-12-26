from flask import request, session, abort, jsonify
from config import db
from models import User, HR, Candidate, Test, TestQuestion, TestAssignment, TestResult
from .scoring import grade, valid_test


def create_test():
    if "user_id" not in session or session.get("user_role") not in ("hr", "admin"):
        abort(403)
    num_questions = (
        request.get_json().get("num_questions")
        if request.is_json
        else request.form.get("num_questions", type=int)
    )
    if type(num_questions) is not int or not 1 <= num_questions <= 50:
        abort(400)
    test = Test(
        hr_id=HR.query.filter_by(user_id=session["user_id"]).first().id,
        name="Новый тест",
        description="",
    )
    db.session.add(test)
    db.session.flush()
    for i in range(1, num_questions + 1):
        db.session.add(
            TestQuestion(
                test_id=test.id,
                question_text=f"Вопрос {i}",
                question_type="text",
                points=1,
                order_num=i,
            )
        )
    db.session.commit()
    return jsonify(test_id=test.id)


def hr_test_result(result_id):
    if "user_id" not in session or session.get("user_role") not in ("hr", "admin"):
        abort(403)
    result = TestResult.query.get_or_404(result_id)
    test = Test.query.get_or_404(result.test_id)
    if session.get("user_role") != "admin" and test.hr.user_id != session["user_id"]:
        abort(403)
    if result.detailed_results is None:
        result.detailed_results = []
        db.session.commit()
    try:
        new_scores = request.get_json()
        if not new_scores or set(new_scores) - {str(q.id) for q in test.questions}:
            return (jsonify(error="Проверьте номера вопросов"), 400)
        total_score = 0
        detailed_results = []
        for question in test.questions:
            question_score = (
                new_scores.get(str(question.id), result.get_question_score(question.id))
                if isinstance(new_scores, dict)
                else None
            )
            if (
                type(question_score) is not int
                or not 0 <= question_score <= question.points
            ):
                return (jsonify(error="Проверьте баллы за каждый вопрос"), 400)
            total_score += min(question_score, question.points)
            detailed_results.append(
                {
                    "question_id": question.id,
                    "score": question_score,
                    "max_score": question.points,
                }
            )
        result.score = total_score
        result.detailed_results = detailed_results
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def edit_test(resource_id=None):
    if "user_id" not in session or session.get("user_role") not in ("hr", "admin"):
        abort(403)
    hr_record = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr_record:
        abort(403)
    try:
        test_data = request.get_json()
        if resource_id is not None:
            test_data = dict(test_data, test_id=resource_id)
        if (
            not isinstance(test_data, dict)
            or not str(test_data.get("test_id", "")).isdecimal()
            or len(str(test_data.get("test_id", ""))) > 10
        ):
            return (jsonify(error="Не указан тест"), 400)
        test = db.session.get(Test, test_data["test_id"])
        if not test or test.hr_id != hr_record.id:
            return (
                jsonify({"error": "Тест не найден или нет прав на редактирование"}),
                403,
            )
        if has_history(test.id):
            test = Test(hr_id=hr_record.id, name="Новая версия")
            db.session.add(test)
            db.session.flush()
        if not valid_test(test_data):
            return (
                jsonify(error="Проверьте название, вопросы, баллы и варианты ответов"),
                400,
            )
        test.name = test_data["test_name"].strip()
        test.description = test_data.get("test_description", "")
        TestQuestion.query.filter_by(test_id=test.id).delete()
        for i, question in enumerate(test_data["questions"], start=1):
            new_question = TestQuestion(
                test_id=test.id,
                question_text=question["text"],
                question_type=question["type"],
                options=question.get("options"),
                correct_answer=question.get("correct_answer"),
                points=question.get("points", 1),
                order_num=i,
            )
            db.session.add(new_question)
        db.session.commit()
        return jsonify({"success": True, "test_id": test.id})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def assign_test():
    if "user_id" not in session or session.get("user_role") not in ("hr", "admin"):
        return (jsonify({"error": "Unauthorized"}), 401)
    data = request.get_json()
    if not isinstance(data, dict) or not all(
        (
            str(data.get(k, "")).isdecimal() and len(str(data[k])) < 10
            for k in ("candidate_id", "test_id")
        )
    ):
        return (jsonify(error="Выберите тест и кандидата"), 400)
    hr_record = HR.query.filter_by(user_id=session["user_id"]).first_or_404()
    candidate = Candidate.query.filter_by(
        id=data["candidate_id"], hr_id=hr_record.id
    ).first()
    if not candidate:
        return (jsonify({"error": "Кандидат не найден"}), 404)
    if not Test.query.filter_by(id=data["test_id"], hr_id=hr_record.id).first():
        abort(403)
    if TestAssignment.query.filter_by(
        candidate_id=candidate.id, test_id=data["test_id"], completed=False
    ).first():
        return (jsonify(error="У кандидата уже есть незавершённое назначение"), 409)
    assignment = TestAssignment(
        test_id=data["test_id"],
        candidate_id=data["candidate_id"],
        assigned_by=hr_record.id,
    )
    db.session.add(assignment)
    db.session.commit()
    return jsonify(success=True, assignment_id=assignment.id)


def take_test(assignment_id):
    if "user_id" not in session or session.get("user_role") != "candidate":
        return (jsonify({"error": "Unauthorized"}), 401)
    user = db.session.get(User, session["user_id"])
    if not user:
        abort(403)
    assignment = TestAssignment.query.get_or_404(assignment_id)
    if assignment.candidate.user_id != user.id:
        abort(403)
    if assignment.completed:
        return (jsonify(error="Ответы уже сохранены"), 409)
    test = Test.query.get_or_404(assignment.test_id)
    try:
        answers = request.get_json()
        if not answers:
            return (jsonify({"error": "No answers provided"}), 400)
        try:
            score, max_score, detailed_results = grade(test.questions, answers)
        except ValueError as exc:
            return (jsonify(error=str(exc)), 400)
        changed = TestAssignment.query.filter_by(
            id=assignment.id, completed=False
        ).update({"completed": True})
        if not changed:
            db.session.rollback()
            return (jsonify(error="Ответы уже сохранены"), 409)
        result = TestResult(
            assignment_id=assignment.id,
            test_id=test.id,
            user_id=session["user_id"],
            answers=answers,
            score=score,
            max_score=max_score,
            detailed_results=detailed_results,
        )
        assignment.completed = True
        db.session.add(result)
        db.session.commit()
        return jsonify({"success": True, "result_id": result.id})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def delete_test(test_id):
    if "user_id" not in session or session.get("user_role") not in ("hr", "admin"):
        return (jsonify({"error": "Unauthorized"}), 401)
    try:
        test = Test.query.get_or_404(test_id)
        if test.hr.user_id != session["user_id"]:
            return (jsonify(error="Нет доступа"), 403)
        if has_history(test.id):
            return (jsonify(error="Нельзя удалить назначенный тест"), 409)
        db.session.delete(test)
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def has_history(test_id):
    return bool(
        TestAssignment.query.filter_by(test_id=test_id).first()
        or TestResult.query.filter_by(test_id=test_id).first()
    )
