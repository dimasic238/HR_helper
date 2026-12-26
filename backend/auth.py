from flask import jsonify
from flask import request, session, abort
from config import db
from . import audit
from flask import g
from models import User, HR, Candidate
from werkzeug.security import generate_password_hash
from utils import is_valid_email, is_valid_phone, save_uploaded_file
from flask import current_app as app


def register():
    form = request.get_json() if request.is_json else request.form
    if not all((isinstance(v, str) for v in form.values())):
        abort(400)
    user_type = form.get("user_type")
    surname = form.get("surname")
    name = form.get("name")
    patronymic = form.get("patronymic", "")
    email = form.get("email")
    phone = form.get("phone")
    password = form.get("password", "")
    photo = request.files.get("photo")
    vacancy = form.get("vacancy", "")
    errors = []
    if user_type not in ("candidate", "hr"):
        abort(400)
    if not all([surname, name, email, phone, password]):
        errors.append("Все обязательные поля должны быть заполнены")
    if not is_valid_email(email or ""):
        errors.append("Некорректный формат email")
    if not is_valid_phone(phone or ""):
        errors.append("Некорректный номер телефона")
    if len(password) < 6:
        errors.append("Пароль должен содержать минимум 6 символов")
    if User.query.filter_by(mail=email).first():
        errors.append("Пользователь с таким email уже существует")
    if errors:
        return (jsonify(error=" ".join(errors)), 422)
    photo_filename = save_uploaded_file(photo, app.config["UPLOAD_FOLDER"])
    try:
        new_user = User(
            role=user_type,
            surname=surname,
            name=name,
            patronymic=patronymic,
            mail=email,
            phone=phone,
            password=generate_password_hash(password),
            image=photo_filename,
        )
        db.session.add(new_user)
        db.session.flush()
        if user_type == "hr":
            new_hr = HR(user_id=new_user.id, department="Default Department")
            db.session.add(new_hr)
        elif user_type == "candidate":
            hr_phone = form.get("hr_phone")
            hr_user = User.query.filter(
                User.phone == hr_phone, User.role.in_(["hr", "admin"])
            ).first()
            if not hr_user:
                db.session.rollback()
                return (jsonify(error="HR с таким телефоном не найден"), 422)
            hr_record = HR.query.filter_by(user_id=hr_user.id).first()
            if not hr_record:
                hr_record = HR(user_id=hr_user.id, department="Default Department")
                db.session.add(hr_record)
                db.session.flush()
            candidate = Candidate(
                user_id=new_user.id, hr_id=hr_record.id, status=vacancy
            )
            db.session.add(candidate)
        audit.account(new_user.id).registered=audit.now()
        g.actor=new_user.mail
        db.session.commit()
        return jsonify(user_id=new_user.id)
    except Exception:
        db.session.rollback()
        raise


def start_session(user):
    audit.begin(user)
    session.update(
        user_id=user.id,
        user_role=user.role,
        user_name=f"{user.surname} {user.name}",
        user_fullname=f"{user.surname} {user.name}",
    )
