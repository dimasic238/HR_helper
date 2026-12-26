from flask import request, session, abort, jsonify
from config import db
from models import User, HR, Employee, OfficeMap, MapAccess
import base64


def create_map():
    if "user_id" not in session or session.get("user_role") not in ("hr", "admin"):
        abort(403)
    data = request.get_json()
    if not data or not data.get("name") or (not data.get("image_data")):
        return (jsonify({"error": "Необходимо указать название и изображение"}), 400)
    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    if not hr:
        return (jsonify({"error": "HR не найден"}), 404)
    try:
        new_map = OfficeMap(
            hr_id=hr.id, name=data["name"], image_data=data["image_data"]
        )
        db.session.add(new_map)
        db.session.commit()
        return jsonify({"success": True, "map_id": new_map.id})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def delete_map(map_id):
    if "user_id" not in session or session.get("user_role") != "hr":
        return (jsonify({"error": "Unauthorized"}), 403)
    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    map_data = OfficeMap.query.options(db.defer(OfficeMap.image_data)).get_or_404(
        map_id
    )
    if not hr or map_data.hr_id != hr.id:
        return (jsonify({"error": "Forbidden"}), 403)
    try:
        MapAccess.query.filter_by(map_id=map_id).delete()
        db.session.delete(map_data)
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def map_access(map_id):
    if "user_id" not in session or session.get("user_role") != "hr":
        return (jsonify({"error": "Unauthorized"}), 403)
    if OfficeMap.query.get_or_404(map_id).hr.user_id != session["user_id"]:
        abort(403)
    if request.method == "GET":
        employees = (
            db.session.query(Employee, User)
            .join(User, Employee.user_id == User.id)
            .all()
        )
        current_access = MapAccess.query.filter_by(map_id=map_id).all()
        current_user_ids = [access.user_id for access in current_access]
        return jsonify(
            {
                "employees": [
                    {
                        "id": user.id,
                        "name": f"{user.surname} {user.name}",
                        "position": employee.position, "phone": user.phone,
                        "has_access": user.id in current_user_ids,
                    }
                    for employee, user in employees
                ]
            }
        )
    if request.method in ("POST", "PUT"):
        try:
            data = request.get_json()
            selected = data.get("users")
            if not isinstance(selected, list) or not all(
                (str(value).isdecimal() for value in selected)
            ):
                return (jsonify(error="Укажите список сотрудников"), 400)
            ids = set(map(int, selected))
            allowed = {
                row.user_id for row in Employee.query.filter(Employee.user_id.in_(ids))
            }
            if ids != allowed:
                return (jsonify(error="Выберите сотрудников из списка"), 400)
            MapAccess.query.filter_by(map_id=map_id).delete()
            for user_id in ids:
                access = MapAccess(map_id=map_id, user_id=user_id)
                db.session.add(access)
            db.session.commit()
            return jsonify({"success": True})
        except Exception as e:
            db.session.rollback()
            return (jsonify({"error": str(e)}), 500)


def get_map_access(map_id):
    if "user_id" not in session or session.get("user_role") != "hr":
        return (jsonify({"error": "Unauthorized"}), 403)
    if OfficeMap.query.get_or_404(map_id).hr.user_id != session["user_id"]:
        abort(403)
    current_access = MapAccess.query.filter_by(map_id=map_id).all()
    return jsonify({"user_ids": [access.user_id for access in current_access]})


def update_map(map_id):
    if "user_id" not in session or session.get("user_role") not in ("hr", "admin"):
        return (jsonify({"error": "Unauthorized"}), 403)
    data = request.get_json()
    if not data or not data.get("name") or (not data.get("image_data")):
        return (jsonify({"error": "Необходимо указать название и изображение"}), 400)
    hr = HR.query.filter_by(user_id=session["user_id"]).first()
    map_data = OfficeMap.query.options(db.defer(OfficeMap.image_data)).get_or_404(
        map_id
    )
    if not hr or map_data.hr_id != hr.id:
        return (jsonify({"error": "Нет прав на редактирование этой карты"}), 403)
    try:
        map_data.name = data["name"]
        map_data.image_data = data["image_data"]
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)


def upload_map():
    if "user_id" not in session or session.get("user_role") not in ("hr", "admin"):
        return (jsonify({"error": "Unauthorized"}), 401)
    if "name" not in request.form or "image" not in request.files:
        return (jsonify({"error": "Missing required fields"}), 400)
    name = request.form["name"]
    image = request.files["image"]
    if not name or not image or image.filename == "":
        return (jsonify({"error": "Invalid data"}), 400)
    try:
        image_data = (
            "data:"
            + image.mimetype
            + ";base64,"
            + base64.b64encode(image.read()).decode("utf-8")
        )
        hr = HR.query.filter_by(user_id=session["user_id"]).first()
        new_map = OfficeMap(hr_id=hr.id, name=name, image_data=image_data)
        db.session.add(new_map)
        db.session.commit()
        return jsonify({"success": True, "map_id": new_map.id})
    except Exception as e:
        db.session.rollback()
        return (jsonify({"error": str(e)}), 500)
