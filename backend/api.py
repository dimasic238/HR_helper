from base64 import b64encode
from flask import Blueprint, request, jsonify, session, current_app, g, abort
from werkzeug.exceptions import HTTPException
from config import db
from models import (
    User,
    Candidate,
    Test,
    TestAssignment,
    TestResult,
    Report,
    OfficeMap,
    MapAccess,
)
from . import audit, assessments, maps, people, admin, auth, reports, notes, sections
from uuid import uuid4

api = Blueprint("api", __name__, url_prefix="/api/v1")
catalog = []


def route(method, path, fn, old, roles="hr", status=200):
    endpoint = (
        method.lower()
        + "_"
        + path.strip("/")
        .replace("/", "_")
        .replace("<int:", "by_")
        .replace("<", "by_")
        .replace(">", "")
    )
    catalog.append((method, path, old, roles, endpoint, status))

    def dispatch(**params):
        if roles != "public" and roles != "user" and (g.user.role not in roles.split()):
            abort(403)
        if (
            request.method in ("POST", "PUT", "PATCH")
            and request.is_json
            and (not isinstance(request.get_json(), dict))
        ):
            abort(400)
        if any(
            (isinstance(v, int) and v > 9223372036854775807 for v in params.values())
        ):
            abort(400)
        if path in ("/maps", "/maps/<int:map_id>") and method in ("POST", "PUT"):
            data = request.get_json()
            if (
                not isinstance(data.get("name"), str)
                or not 1 <= len(data["name"].strip()) <= 255
                or (not isinstance(data.get("image_data"), str))
                or (not data["image_data"].startswith("data:image/"))
            ):
                return failure(400, "Проверьте название и изображение карты")
        result = current_app.make_response(fn(**params))
        if result.status_code == 200 and result.is_json:
            result.status_code = status
        return result

    api.add_url_rule(path, endpoint, dispatch, methods=[method])


def failure(status, message=None):
    labels = {
        400: "Неверные параметры запроса",
        401: "Войдите в систему",
        403: "Нет доступа",
        404: "Запись не найдена",
        405: "Метод не поддерживается",
        409: "Конфликт данных",
        413: "Файл слишком большой",
        415: "Неверный тип данных",
        422: "Проверьте поля формы",
        500: "Ошибка сервера",
    }
    code = {
        400: "INVALID_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        409: "CONFLICT",
        413: "TOO_LARGE",
        415: "UNSUPPORTED_MEDIA",
        422: "VALIDATION_ERROR",
    }.get(status, "SERVER_ERROR")
    return current_app.make_response(
        (
            jsonify(
                success=False,
                error=message or labels.get(status, "Ошибка сервера"),
                code=code,
                request_id=g.request_id,
            ),
            status,
        )
    )


@api.before_app_request
def identify():
    g.request_id = uuid4().hex
    audit.init()
    if request.blueprint != "api" or request.method == "OPTIONS":
        return
    if request.headers.get("Sec-Fetch-Site") == "cross-site" and request.method not in (
        "GET",
        "HEAD",
    ):
        abort(403)
    g.user = (
        db.session.get(User, session["user_id"]) if session.get("user_id") else None
    )
    if not g.user or g.user.role != session.get("user_role") or not audit.valid(g.user):
        session.clear()
        g.user = None
        if request.path not in (
            "/api/v1/auth/login",
            "/api/v1/auth/register",
            "/api/v1/health",
        ):
            return failure(401)


@api.app_errorhandler(HTTPException)
def http_error(exc):
    return failure(exc.code)


@api.errorhandler(Exception)
def unexpected(exc):
    db.session.rollback()
    if isinstance(exc, HTTPException):
        return failure(exc.code)
    current_app.logger.exception("API %s %s", request.endpoint, g.request_id)
    return failure(500)


@api.after_app_request
def normalize(r):
    if request.method == "OPTIONS":
        r = (
            current_app.make_response(
                jsonify(
                    success=True,
                    request_id=g.request_id,
                    methods=sorted(request.url_rule.methods),
                )
            )
            if request.url_rule
            else failure(404)
        )
    elif 300 <= r.status_code < 400:
        r = failure(500)
    elif r.status_code >= 400:
        db.session.rollback()
        data = r.get_json(silent=True) or {}
        if r.status_code >= 500:
            current_app.logger.error("Failed %s %s", request.endpoint, g.request_id)
        if not data.get("code"):
            r = failure(
                r.status_code, data.get("error") if r.status_code < 500 else None
            )
    elif r.is_json:
        data = r.get_json()
        if not isinstance(data, dict):
            data = {"items": data}
        data.update(success=True, request_id=g.request_id)
        r.set_data(current_app.json.dumps(data))
    else:
        r = failure(500)
    r.headers["X-Request-ID"] = g.request_id
    r.headers["Cache-Control"] = "no-store"
    audit.record(r)
    return r


def login():
    data = request.get_json()
    if not all(
        (
            isinstance(data.get(k), str) and data[k].strip()
            for k in ("email", "password")
        )
    ):
        return failure(400, "Введите логин или почту и пароль")
    from werkzeug.security import check_password_hash

    identifier = data["email"].strip()
    if identifier == "admin":
        user = User.query.filter_by(role="admin", mail=current_app.config["ADMIN_EMAIL"]).first()
    else:
        user = User.query.filter_by(mail=identifier).first()
    g.actor = user.mail if user else None
    if (
        not user
        or not user.password
        or (not check_password_hash(user.password, data["password"]))
    ):
        return failure(401, "Неверный email или пароль")
    auth.start_session(user)
    return jsonify(user=sections.identity(user))


def logout():
    audit.end_current()
    db.session.commit()
    session.clear()
    return jsonify()


register = auth.register
draft = assessments.create_test


def resume(candidate_id):
    return (
        people.download_resume(candidate_id)
        if g.user.role == "candidate"
        else people.download_candidate_resume(candidate_id)
    )


def user_password(user_id):
    u = User.query.get_or_404(user_id)
    if request.method == "GET":
        return jsonify(has_password=bool(u.password))
    return admin.admin_change_password(user_id)


def hire(candidate_id):
    c = Candidate.query.get_or_404(candidate_id)
    payload = request.get_json()
    if not payload.get("position") or not all(
        (
            str(payload.get(k)) in {str(n) for n in range(1, 11)}
            for k in (
                "creativity",
                "tech_skills",
                "communication",
                "time_management",
                "teamwork",
            )
        )
    ):
        abort(400)
    return people.hire_candidate(c.user_id)


def reject(candidate_id):
    return people.reject_candidate(Candidate.query.get_or_404(candidate_id).user_id)


def get_map(map_id):
    m = OfficeMap.query.get_or_404(map_id)
    if m.hr.user_id != g.user.id and (
        not MapAccess.query.filter_by(map_id=map_id, user_id=g.user.id).first()
    ):
        abort(403)
    return jsonify(map=dict(id=m.id, name=m.name, image_data=m.image_data))


def get_report(report_id):
    r = Report.query.options(db.defer(Report.binary_data)).get_or_404(report_id)
    if r.hr.user_id != g.user.id:
        abort(403)
    return jsonify(
        report=dict(
            id=r.id,
            name=r.name,
            document_base64=b64encode((r.text or "").encode()).decode(),
            is_binary=r.is_binary,
            file_type=r.file_type,
            created_at=r.created_at.isoformat(),
        )
    )


def test_details(test_id):
    t = Test.query.get_or_404(test_id)
    if t.hr.user_id != g.user.id:
        abort(403)
    return jsonify(
        test=sections.test_details(t, True), new_version=assessments.has_history(t.id)
    )


def assignment(assignment_id):
    a = TestAssignment.query.get_or_404(assignment_id)
    if a.candidate.user_id != g.user.id:
        abort(403)
    return jsonify(
        id=a.id, completed=a.completed, test=sections.test_details(a.test, False)
    )


def result(result_id):
    r = TestResult.query.get_or_404(result_id)
    if (
        g.user.role != "admin"
        and r.user_id != g.user.id
        and (r.test.hr.user_id != g.user.id)
    ):
        abort(403)
    return jsonify(
        result=dict(
            id=r.id,
            candidate=sections.identity(r.user) if r.user else None,
            completed_at=r.completed_at.isoformat(),
            test=sections.test_details(r.test, g.user.role != "candidate"),
            score=r.score,
            max_score=r.max_score,
            answers=r.answers,
            details=r.detailed_results,
            test_id=r.test_id,
        )
    )


def update_test(test_id):
    return assessments.edit_test(test_id)


TEAM = "hr admin"
route("GET", "/health", lambda: jsonify(status="ok"), "/health", "public")
route("POST", "/auth/login", login, "POST /login", "public")
route("POST", "/auth/logout", logout, "GET /logout", "user")
route("POST", "/auth/register", register, "POST /register", "public", 201)
route(
    "GET", "/auth/me", lambda: jsonify(user=sections.identity(g.user)), "сессия", "user"
)
route("GET", "/dashboard", sections.overview, "/admin", "admin")
route("GET", "/admin/users", sections.users, "/admin → пользователи", "admin")
route("GET", "/admin/teams", sections.teams, "/admin → HR и кандидаты", "admin")
route("GET", "/admin/assessments", sections.history, "/admin → тесты и резюме", "admin")
route("GET", "/admin/export", admin.admin_get_all_data, "/admin/get_all_data", "admin")
route(
    "GET",
    "/admin/users/<int:user_id>/password",
    user_password,
    "POST /admin/check_password",
    "admin",
)
route(
    "PUT",
    "/admin/users/<int:user_id>/password",
    user_password,
    "POST /admin/change_password",
    "admin",
)
route(
    "DELETE",
    "/admin/users/<int:user_id>",
    admin.admin_delete_user,
    "POST /admin/delete_user/<user_id>",
    "admin",
)
route("GET", "/admin/recruiters", admin.search_hr, "/admin/search_hr?term=", "admin")
route(
    "PATCH",
    "/admin/candidates/<int:candidate_id>/recruiter",
    admin.reassign_candidate,
    "POST /admin/reassign_candidate",
    "admin",
)
route("GET", "/candidates", sections.candidates, "/hr#candidates", TEAM)
route("GET", "/candidates/resumes", sections.resumes, "/hr#resumes", TEAM)
route("GET", "/candidates/options", reports.get_hr_candidates, "/api/hr_candidates")
route("POST", "/candidates/<int:candidate_id>/hire", hire, "/hire_candidate/<user_id>")
route(
    "POST",
    "/candidates/<int:candidate_id>/reject",
    reject,
    "/reject_candidate/<user_id>",
)
route(
    "GET",
    "/candidates/<int:candidate_id>/resume",
    resume,
    "/download_resume и /download_candidate_resume",
    "candidate hr admin",
)
route(
    "PUT",
    "/candidates/<int:candidate_id>/resume",
    people.upload_resume,
    "/candidates/<id>/upload_resume",
    "candidate",
)
route(
    "GET", "/comparisons", people.compare_candidates_data, "/hr/compare_candidates_data"
)
route("POST", "/comparisons", people.compare_candidates, "POST /hr/compare_candidates")
route("GET", "/employees", people.get_employees, "/get_employees")
route("GET", "/employee/profile", sections.employee, "/employee", "employee")
route("GET", "/candidate/profile", sections.profile, "/candidate#resume", "candidate")
route(
    "GET", "/candidate/recruiter", sections.contact, "/candidate#contacts", "candidate"
)
route("GET", "/candidate/assignments", sections.mine, "/candidate#tests", "candidate")
route("GET", "/tests", sections.tests, "/hr#tests", TEAM)
route("POST", "/tests/drafts", draft, "POST /create_test", TEAM, 201)
route("GET", "/tests/<int:test_id>", test_details, "GET /edit_test?test_id=", TEAM)
route("PUT", "/tests/<int:test_id>", update_test, "POST /edit_test", TEAM)
route(
    "DELETE",
    "/tests/<int:test_id>",
    assessments.delete_test,
    "/hr/delete_test/<id>",
    TEAM,
)
route("POST", "/assignments", assessments.assign_test, "/assign_test", TEAM, 201)
route(
    "GET",
    "/assignments/<int:assignment_id>",
    assignment,
    "GET /take_test/<id>",
    "candidate",
)
route(
    "POST",
    "/assignments/<int:assignment_id>/answers",
    assessments.take_test,
    "POST /take_test/<id>",
    "candidate",
    201,
)
route("GET", "/results", sections.results, "/hr#results", TEAM)
route(
    "GET",
    "/results/<int:result_id>",
    result,
    "/test_result и /hr/test_results",
    "candidate hr admin",
)
route(
    "PATCH",
    "/results/<int:result_id>",
    assessments.hr_test_result,
    "POST /hr/test_results и /hr/edit_test_result",
    TEAM,
)
route("GET", "/maps", sections.office, "/maps и /get_maps", "user")
route("POST", "/maps", maps.create_map, "POST /create_map", TEAM, 201)
route("POST", "/maps/uploads", maps.upload_map, "/upload_map", TEAM, 201)
route("GET", "/maps/<int:map_id>", get_map, "/view_map и /edit_map", "user")
route("PUT", "/maps/<int:map_id>", maps.update_map, "/update_map/<id>", TEAM)
route("DELETE", "/maps/<int:map_id>", maps.delete_map, "/delete_map/<id>")
route("GET", "/maps/<int:map_id>/access", maps.map_access, "GET /map_access/<id>")
route("GET", "/maps/<int:map_id>/members", maps.get_map_access, "/get_map_access/<id>")
route("PUT", "/maps/<int:map_id>/access", maps.map_access, "POST /map_access/<id>")
route("GET", "/reports", sections.report_list, "/hr#reports")
route("POST", "/reports", reports.save_report, "/api/save_report", "hr", 201)
route("POST", "/reports/uploads", reports.upload_report, "/upload_report", "hr", 201)
route("GET", "/reports/<int:report_id>", get_report, "/reports/<id>")
route(
    "DELETE", "/reports/<int:report_id>", reports.delete_report, "/delete_report/<id>"
)
route(
    "GET",
    "/reports/<int:report_id>/file",
    reports.download_report,
    "/reports/<id>/download",
)
route(
    "GET",
    "/reports/<int:report_id>/export/<format>",
    reports.export_report,
    "/reports/<id>/export/<format>",
)
route("GET", "/notes/current", notes.get_hr_note, "/hr/get_note")
route("PUT", "/notes/current", notes.save_hr_note, "/hr/save_note")
route("DELETE", "/notes/current", notes.delete_hr_note, "/hr/delete_note")
route("GET", "/notes", notes.hr_notes, "GET /hr/notes")
route("POST", "/notes", notes.hr_notes, "POST /hr/notes", "hr", 201)
route("PUT", "/notes/<int:note_id>", notes.hr_note, "PUT /hr/notes/<id>")
route("DELETE", "/notes/<int:note_id>", notes.hr_note, "DELETE /hr/notes/<id>")
route(
    "GET",
    "/comparisons/options",
    people.compare_candidates,
    "GET /hr/compare_candidates",
)

route("GET", "/admin/audit/accounts", audit.accounts, "—", "admin")

route("GET", "/admin/audit/sessions", audit.sessions, "—", "admin")

route("GET", "/admin/audit/events", audit.events, "—", "admin")

route("GET", "/admin/audit/stats", audit.stats, "—", "admin")

route("DELETE", "/admin/audit/sessions/<int:session_id>", audit.terminate, "—", "admin")

route("PATCH", "/admin/audit/accounts/<int:user_id>", audit.block, "—", "admin")
