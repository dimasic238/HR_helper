from .files import attachment
from flask import request, session, abort, jsonify
from config import db
from models import HR, Candidate, Report


def upload_report():
    if "user_id" not in session or session.get("user_role") != "hr":
        abort(403)
    file = request.files.get("report")
    if not file:
        abort(400, description="No file uploaded")
    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr:
        abort(403)
    file_type = file.mimetype
    allowed_types = [
        "application/pdf",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ]
    if file_type not in allowed_types:
        abort(400, description="Unsupported file type")
    try:
        file_data = file.read()
        report = Report(
            hr_id=hr.id,
            name=request.form.get("name", file.filename),
            is_binary=True,
            file_type=file_type[:255],
            binary_data=file_data,
        )
        db.session.add(report)
        db.session.commit()
        return jsonify(
            {
                "success": True,
                "report": {
                    "id": report.id,
                    "name": report.name,
                    "created_at": report.created_at.isoformat(),
                },
            }
        )
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def delete_report(report_id):
    if "user_id" not in session or session.get("user_role") != "hr":
        abort(403)
    report = Report.query.get_or_404(report_id)
    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr or report.hr_id != hr.id:
        abort(403)
    try:
        db.session.delete(report)
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"success": False, "error": str(e)}), 500)


def download_report(report_id):
    if "user_id" not in session or session.get("user_role") != "hr":
        abort(403)
    report = Report.query.get_or_404(report_id)
    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr or report.hr_id != hr.id:
        abort(403)
    if report.is_binary and report.binary_data:
        ext = "bin"
        if "pdf" in report.file_type:
            ext = "pdf"
        elif "word" in report.file_type or "msword" in report.file_type:
            ext = "docx" if "openxml" in report.file_type else "doc"
        return attachment(
            report.binary_data,
            report.file_type,
            report.name
            if report.name.lower().endswith("." + ext)
            else report.name + "." + ext,
        )
    else:
        return attachment(report.text, "text/plain", report.name + ".txt")


def export_report(report_id, format):
    if "user_id" not in session or session.get("user_role") != "hr":
        abort(403)
    report = Report.query.get_or_404(report_id)
    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr or report.hr_id != hr.id:
        abort(403)
    if format == "pdf":
        from io import BytesIO
        from reportlab.pdfgen import canvas

        buffer = BytesIO()
        p = canvas.Canvas(buffer)
        p.drawString(100, 100, report.name)
        p.drawString(
            100,
            120,
            report.text[:500] if report.text else "Бинарный файл - скачайте оригинал",
        )
        p.showPage()
        p.save()
        buffer.seek(0)
        return attachment(buffer, "application/pdf", report.name + ".pdf")
    elif format == "word":
        from docx import Document
        from io import BytesIO

        document = Document()
        document.add_heading(report.name, 0)
        document.add_paragraph(
            report.text if report.text else "Бинарный файл - скачайте оригинал"
        )
        buffer = BytesIO()
        document.save(buffer)
        buffer.seek(0)
        return attachment(
            buffer,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            report.name + ".docx",
        )
    else:
        abort(400, description="Unsupported format")


def get_hr_candidates():
    if "user_id" not in session or session.get("user_role") != "hr":
        return (jsonify({"error": "Unauthorized"}), 401)
    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr:
        return (jsonify({"error": "HR not found"}), 404)
    candidates = (
        Candidate.query.filter_by(hr_id=hr.id)
        .options(db.joinedload(Candidate.user), db.defer(Candidate.resume_file))
        .all()
    )
    return jsonify(
        [
            {
                "id": cand.id,
                "name": f"{cand.user.surname} {cand.user.name}",
                "email": cand.user.mail,
                "phone": cand.user.phone,
                "status": cand.status,
            }
            for cand in candidates
        ]
    )


def save_report():
    if "user_id" not in session or session.get("user_role") != "hr":
        return (jsonify({"error": "Unauthorized"}), 401)
    data = request.get_json()
    if not all(
        (isinstance(data.get(k), str) and data[k].strip() for k in ("title", "content"))
    ):
        return (jsonify(error="Заполните название и содержание"), 400)
    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    try:
        new_report = Report(hr_id=hr.id, name=data["title"], text=data["content"])
        db.session.add(new_report)
        db.session.commit()
        return jsonify(success=True, report_id=new_report.id)
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)
