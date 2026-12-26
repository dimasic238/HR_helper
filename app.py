from pathlib import Path
import secrets
from werkzeug.security import generate_password_hash
from routes import app
from models import db, User, HR

def create_tables():
    with app.app_context():
        db.create_all()
        email = app.config['ADMIN_EMAIL']
        if not User.query.filter_by(mail=email).first():
            password = secrets.token_urlsafe(12)
            Path(app.instance_path, 'admin.txt').write_text(email+'\n'+password+'\n')
            admin_user = User(role='admin', surname='Администратор', name='Системы',
                mail=email, phone='+10000000000', password=generate_password_hash(password))
            db.session.add(admin_user)
            db.session.flush()
            from backend import audit
            audit.account(admin_user.id).registered = audit.now()
            db.session.commit()

        admin = User.query.filter_by(mail=email).one()
        if not admin.hr_profile:
            db.session.add(HR(user_id=admin.id, department='Администрация'))
            db.session.commit()

if __name__ == '__main__':
    from waitress import serve
    create_tables()
    serve(app, host='127.0.0.1', port=5781)
