from pathlib import Path
import secrets
from flask import Flask
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def create_app():
    app = Flask(__name__, static_folder=None, template_folder=None)
    folder = Path(app.instance_path)
    folder.mkdir(exist_ok=True)
    key = folder / "secret"
    if not key.exists():
        key.write_text(secrets.token_hex(32))
    uploads = folder / "uploads"
    uploads.mkdir(exist_ok=True)
    app.config.update(
        SECRET_KEY=key.read_text(),
        SQLALCHEMY_DATABASE_URI="sqlite:///hr.db",
        UPLOAD_FOLDER=str(uploads),
        ADMIN_EMAIL="admin@example.com",
        MAX_CONTENT_LENGTH=25 * 1024 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    db.init_app(app)
    return app
