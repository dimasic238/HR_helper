"""API only. No UI or file routes."""

from config import create_app, db
from backend.api import api

app = create_app()
app.register_blueprint(api)
