"""Local Postman sandbox. All data expires when this process stops."""
import tempfile
from pathlib import Path
import config
from flask import Flask
from waitress import serve
temp=tempfile.TemporaryDirectory()
def isolated():
    app=Flask(__name__,static_folder=None,template_folder=None,instance_path=temp.name)
    import secrets
    app.config.update(SECRET_KEY=secrets.token_hex(32),SQLALCHEMY_DATABASE_URI='sqlite:///postman.db',
        ADMIN_EMAIL='lab@example.invalid',UPLOAD_FOLDER=temp.name,SESSION_COOKIE_NAME='vkr_lab',MAX_CONTENT_LENGTH=25*1024*1024)
    config.db.init_app(app)
    return app
config.create_app=isolated
from routes import app,db
assert app.instance_path==temp.name
with app.app_context():
    db.create_all()
try:
    serve(app,host="127.0.0.1",port=5782)
finally:
    with app.app_context(): db.engine.dispose()
    temp.cleanup()
