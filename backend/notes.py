from flask import request, session, jsonify
from config import db
from models import HR, HRNote


def save_hr_note():
    if "user_id" not in session or session.get("user_role") != "hr":
        return jsonify({"error": "Unauthorized"}), 401

    hr_record = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr_record:
        return jsonify({"error": "HR record not found"}), 404

    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400

    try:
        hr_record.note_title = data.get("title", "")
        hr_record.note_content = data.get("content", "")
        db.session.commit()

        return jsonify(
            {
                "success": True,
                "note": {
                    "title": hr_record.note_title,
                    "content": hr_record.note_content,
                },
            }
        )
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


def delete_hr_note():
    if "user_id" not in session or session.get("user_role") != "hr":
        return jsonify({"error": "Unauthorized"}), 401

    hr_record = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr_record:
        return jsonify({"error": "HR record not found"}), 404

    try:
        hr_record.note_title = None
        hr_record.note_content = None
        db.session.commit()

        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


def get_hr_note():
    if "user_id" not in session or session.get("user_role") != "hr":
        return jsonify({"error": "Unauthorized"}), 401

    hr_record = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr_record:
        return jsonify({"error": "HR record not found"}), 404

    if hr_record.note_title or hr_record.note_content:
        return jsonify(
            {"note": {"title": hr_record.note_title, "content": hr_record.note_content}}
        )
    else:
        return jsonify({"note": None})


def hr_notes():
    if "user_id" not in session or session.get("user_role") != "hr":
        return jsonify({"error": "Unauthorized"}), 401

    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr:
        return jsonify({"error": "HR not found"}), 404

    if request.method == "GET":
        notes = [
            {
                "id": note.id,
                "title": note.title,
                "content": note.content,
                "created_at": note.created_at.isoformat(),
            }
            for note in hr.notes
        ]
        return jsonify({"notes": notes})

    elif request.method == "POST":
        data = request.get_json()
        if not data or not data.get("title") or not data.get("content"):
            return jsonify({"error": "Title and content are required"}), 400

        try:
            new_note = HRNote(hr_id=hr.id, title=data["title"], content=data["content"])
            db.session.add(new_note)
            db.session.commit()

            return jsonify(
                {
                    "success": True,
                    "note": {
                        "id": new_note.id,
                        "title": new_note.title,
                        "content": new_note.content,
                        "created_at": new_note.created_at.isoformat(),
                    },
                }
            )
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500


def hr_note(note_id):
    if "user_id" not in session or session.get("user_role") != "hr":
        return jsonify({"error": "Unauthorized"}), 401

    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr:
        return jsonify({"error": "HR not found"}), 404

    note = HRNote.query.filter_by(id=note_id, hr_id=hr.id).first()
    if not note:
        return jsonify({"error": "Note not found"}), 404

    if request.method == "PUT":
        data = request.get_json()
        if not data or not data.get("title") or not data.get("content"):
            return jsonify({"error": "Title and content are required"}), 400

        try:
            note.title = data["title"]
            note.content = data["content"]
            db.session.commit()
            return jsonify(
                {
                    "success": True,
                    "note": {
                        "id": note.id,
                        "title": note.title,
                        "content": note.content,
                    },
                }
            )
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500

    elif request.method == "DELETE":
        try:
            db.session.delete(note)
            db.session.commit()
            return jsonify({"success": True})
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 500
