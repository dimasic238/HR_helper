"""Run standalone with Playwright and Edge. Never connects to the live database."""

from pathlib import Path
from flask import Flask
import config, tempfile
import threading, logging
from werkzeug.serving import make_server
from gateway import gateway
from playwright.sync_api import sync_playwright

tmp = tempfile.TemporaryDirectory()


def isolated():
    app = Flask(__name__, instance_path=tmp.name)
    app.config.update(
        SECRET_KEY="test-only",
        SQLALCHEMY_DATABASE_URI="sqlite:///ui.db",
        ADMIN_EMAIL="admin@example.com",
        UPLOAD_FOLDER=tmp.name,
    )
    config.db.init_app(app)
    return app


config.create_app = isolated
from app import app, create_tables
from models import User, db

assert app.instance_path == tmp.name
create_tables()
with app.app_context():
    if not User.query.filter_by(role="candidate").first():
        c = app.test_client()
        for i, name in enumerate(["Анна", "Илья"]):
            c.post(
                "/api/v1/auth/register",
                json=dict(
                    name=name,
                    surname=["Орлова", "Соколов"][i],
                    email=f"demo{i}@example.com",
                    phone=f"7999000000{i}",
                    user_type="candidate",
                    hr_phone="+10000000000",
                    password="testing",
                    vacancy="QA",
                ),
            )
logging.getLogger("werkzeug").setLevel(logging.ERROR)
server = make_server("127.0.0.1", 0, gateway(app), threaded=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = "http://127.0.0.1:" + str(server.server_port)
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    p = b.new_page(viewport=dict(width=1366, height=850))
    p.set_default_timeout(4500)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on(
        "response",
        lambda r: (
            print(r.status, r.url[:85])
            if r.status >= 400 or "api/v1" in r.url
            else None
        ),
    )
    p.on("dialog", lambda d: (print(d.message[:110]), d.accept()))

    def login(user, pw):
        p.goto(url + "/")
        p.fill("#email", user)
        p.fill("#password", pw)
        p.click("button[type=submit]")
        p.wait_for_url(lambda u: u.endswith(("/candidate", "/admin", "/hr")))

    def shot():
        p.set_viewport_size(dict(width=390, height=844))
        assert p.evaluate("document.documentElement.scrollWidth") <= 390
        p.set_viewport_size(dict(width=1366, height=850))

    admin = Path(tmp.name, "admin.txt").read_text().splitlines()
    p.goto(url+"/register")
    p.locator(".registration-back").click()
    p.wait_for_url(url+"/login")
    p.fill("#email","unknown@example.com")
    p.fill("#password","wrong-login")
    p.locator(".pw-toggle").click()
    assert p.locator("#password").get_attribute("type")=="text"
    p.locator(".pw-toggle").click()
    p.get_by_test_id("login-submit").click()
    assert p.get_by_test_id("api-error").inner_text()=="Неверный email или пароль"
    login(*admin)
    p.wait_for_selector("[data-ready=overview]")
    p.evaluate("window.originalRail=document.querySelector('.rail')")
    for key in [
        "people",
        "teams",
        "history",
        "candidates",
        "resumes",
        "tests",
        "results",
        "maps",
        "overview",
    ]:
        p.get_by_test_id("nav-" + key).click()
        p.wait_for_selector('[data-ready="' + key + '"][aria-busy=false]')
        assert p.evaluate("window.originalRail===document.querySelector('.rail')")
    shot()
    p.locator('main a[href="/create_test"]').first.click()
    assert p.locator("#num_questions").bounding_box()["width"]>600
    p.fill("#num_questions", "1")
    p.click("button[type=submit]")
    tid = p.locator("#testId").input_value()
    p.fill("#testName", "Основы тестирования ПО")
    p.fill(".question-text", "Что означает 404?")
    p.select_option(".question-type", "single")
    p.fill(".question-options", "Не найдено\nОшибка")
    p.select_option(".correct-answer", label="Не найдено")
    p.click("button[type=submit]")
    p.wait_for_url("**/admin#tests")
    for i in [0, 1]:
        if i:
            p.get_by_test_id("nav-tests").click()
        p.select_option("#candidate_" + tid, value=str(i + 1))
        p.get_by_test_id("assign-"+tid).click()
        p.wait_for_selector("[data-ready=results]")
    for i in [0, 1]:
        p.goto(url + "/logout"); p.wait_for_url(url+"/")
        login(f"demo{i}@example.com", "testing")
        p.locator('a[href*="take_test"]').first.click()
        p.locator("input[type=radio]").nth(i).check()
        p.click("button[type=submit]")
        p.wait_for_url("**/test_result/*")
        print(p.locator("h2").first.inner_text())
    p.goto(url + "/logout"); p.wait_for_url(url+"/")
    login(*admin)
    shot()
    for role in ["all","hr","employee","candidate"]:
        p.get_by_test_id("filter-"+role).click()
        p.wait_for_selector("#content .box:not([hidden])")
        if role!="candidate": assert not p.locator(".score-link").count()
    p.locator(".score-link").first.click()
    p.wait_for_selector(".score-input")
    with p.expect_response(lambda r: r.request.method == "PATCH") as response:
        p.click("#resultsForm button[type=submit]")
    assert response.value.status == 200
    p.wait_for_url(url+"/admin")
    assert p.get_by_test_id("api-error").inner_text()=="Изменения сохранены"
    p.get_by_test_id("nav-audit").click()
    for tab in ["login","sessions","events","stats","errors","accounts"]:
        p.locator(f'[data-mode="{tab}"]').click()
        p.wait_for_selector('[data-section=audit] .box')
    shot()
    p.get_by_test_id("nav-people").click()
    p.get_by_text("Сменить пароль",exact=True).first.click()
    p.locator(".pw-toggle").first.click()
    assert p.locator("#new-password").get_attribute("type")=="text"
    p.get_by_text("Отмена",exact=True).first.click()
    p.get_by_test_id("nav-tests").click()
    p.locator('main a[href="/create_map"]').click()
    p.fill("#map-name", "Главный офис")
    p.click(".save-map")
    p.wait_for_url("**/maps")
    p.locator('a[href*="edit_map"]').last.click()
    p.fill("#map-name", "Офис №2")
    p.click(".save-map")
    p.wait_for_url("**/maps")
    p.wait_for_selector(".map-card")
    print("map saved", "Офис №2" in p.inner_text("body"))
    p.get_by_test_id("logout").click()
    p.wait_for_url(url + "/")
    p.goto(url + "/register")
    p.check("input[value=hr]")
    for field, value in [
        ("surname", "Тест"),
        ("name", "HR"),
        ("email", "newhr@example.com"),
        ("phone", "79001112233"),
        ("password", "Testing1"),
    ]:
        p.fill("#" + field, value)
    p.click("button[type=submit]")
    p.wait_for_url(url + "/")
    login("newhr@example.com", "Testing1")
    for key in ["candidates", "tests", "results", "reports", "notes"]:
        p.get_by_test_id("nav-" + key).click()
        p.wait_for_selector('[data-ready="' + key + '"][aria-busy=false]')
    p.click("#addNoteBtn")
    p.fill("#noteTitleInput", "Проверка")
    p.fill("#noteContentInput", "Текст")
    p.click("#noteForm button[type=submit]")
    p.wait_for_selector("#notesContainer article")
    assert not errors, errors
    b.close()
server.shutdown()
server.server_close()
with app.app_context():
    db.engine.dispose()
tmp.cleanup()
print("Browser workflow OK")

