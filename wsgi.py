from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from app import app, create_tables
from gateway import gateway
app.config.update(SESSION_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_NAME="hr_demo", MAX_CONTENT_LENGTH=4*1024*1024)
create_tables()
application = gateway(app)
