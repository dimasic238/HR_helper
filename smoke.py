import config
from flask import Flask
def temporary():
    a=Flask(__name__)
    a.config.update(SECRET_KEY='test',SQLALCHEMY_DATABASE_URI='sqlite://',UPLOAD_FOLDER='static/uploads',ADMIN_EMAIL='admin@example.com')
    config.db.init_app(a)
    a.testing=True
    return a
config.create_app=temporary
from routes import app,db
with app.app_context(): db.create_all()
def check(r):
    print(r.request.method,r.request.path,r.status_code)
    assert r.is_json and r.json["success"] and r.status_code in (200,201),r.data
    return r.json

base='/api/v1/'
def signup(role,phone):
    c=app.test_client()
    data=dict(user_type=role,phone=phone,email=role+'@example.com',name='Иван',surname='Петров',password='testing',hr_phone='79999999999',vacancy='QA')
    check(c.post(base+'auth/register',json=data))
    assert check(c.post(base+'auth/login',json=data))['user']['role']==role
    return c
h=signup('hr','79999999999')
c=signup('candidate','79999999998')
for u in ['candidates','maps','reports']:check(h.get(base+u))
check(h.post(base+'tests/drafts',json=dict(num_questions=1)))
check(h.post(base+'assignments',json=dict(test_id=1,candidate_id=1)))
check(c.get(base+'assignments/1'))
check(c.post(base+'assignments/1/answers',json={'1':'Да'}))
check(c.get(base+'candidate/assignments'))
check(h.get(base+'results/1'))
check(h.get(base+'results'))
check(c.get(base+'results/1'))
check(h.post(base+'candidates/1/hire',json=dict(position='QA',creativity=8,tech_skills=7,communication=8,time_management=9,teamwork=8)))
check(c.post(base+'auth/login',json=dict(email='candidate@example.com',password='testing')))
check(c.get(base+'employee/profile'))
