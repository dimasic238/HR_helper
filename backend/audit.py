"""Server-side session registry and administrator audit views. UTC timestamps."""

from datetime import datetime, timedelta
from time import monotonic
from uuid import uuid4
from flask import abort, g, jsonify, request, session, current_app
from models import User
from config import db


def now():
    return datetime.utcnow()


def iso(t):
    return t.isoformat() + "Z" if t else None


class Account(db.Model):
    __tablename__ = "account_security"
    uid = db.Column(db.Integer, primary_key=True)
    registered = db.Column(db.DateTime)
    last_login = db.Column(db.DateTime)
    blocked = db.Column(db.Boolean, default=False, nullable=False)


class Login(db.Model):
    __tablename__ = "login_sessions"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    __table_args__ = {"sqlite_autoincrement": True}
    token = db.Column(db.String(32), unique=True, default=lambda: uuid4().hex)
    uid = db.Column(db.Integer, index=True)
    started = db.Column(db.DateTime, default=now)
    seen = db.Column(db.DateTime, default=now)
    ended = db.Column(db.DateTime)
    ip = db.Column(db.String(80))
    device = db.Column(db.String(120))


class Event(db.Model):
    __tablename__ = "audit_events"
    id = db.Column(db.Integer, primary_key=True)
    at = db.Column(db.DateTime, default=now, index=True)
    actor = db.Column(db.String(255), index=True)
    method = db.Column(db.String(10))
    route = db.Column(db.String(255), index=True)
    target = db.Column(db.String(120))
    status = db.Column(db.Integer)
    ms = db.Column(db.Integer)
    ip = db.Column(db.String(80))
    device = db.Column(db.String(120))
    trace = db.Column(db.String(32))


def device():
    ua = request.user_agent.string
    browser = next(
        (
            name
            for key, name in [
                ("Edg", "Edge"),
                ("OPR", "Opera"),
                ("YaBrowser", "Яндекс"),
                ("Firefox", "Firefox"),
                ("FxiOS", "Firefox"),
                ("Chrome", "Chrome"),
                ("CriOS", "Chrome"),
                ("Safari", "Safari"),
            ]
            if key in ua
        ),
        "Другой клиент",
    )
    os = next(
        (
            name
            for key, name in [
                ("Android", "Android"),
                ("iPhone", "iOS"),
                ("iPad", "iPadOS"),
                ("Windows", "Windows"),
                ("Mac OS", "macOS"),
                ("Linux", "Linux"),
            ]
            if key in ua
        ),
        "ОС неизвестна",
    )
    return browser + " · " + os


def init():
    g.started = monotonic()
    g.actor = None


def account(uid):
    entry = db.session.get(Account, uid)
    if entry is None:
        entry = Account(uid=uid)
        db.session.add(entry)
    return entry


def begin(user):
    profile = account(user.id)
    if profile.blocked:
        abort(403)
    end_current()
    profile.last_login = now()
    login = Login(uid=user.id, ip=request.remote_addr, device=device())
    db.session.add(login)
    db.session.commit()
    session.clear()
    session["sid"] = login.token


def end_current():
    if session.get("sid"):
        Login.query.filter_by(token=session["sid"], ended=None).update({"ended": now()})


def invalidate(uid):
    Login.query.filter_by(uid=uid, ended=None).update({"ended": now()})


def forget(uid):
    invalidate(uid)
    Account.query.filter_by(uid=uid).delete()


def active():
    return Login.query.filter(
        Login.ended.is_(None),
        Login.started > now() - timedelta(days=7),
        Login.seen > now() - timedelta(hours=12),
    )


def valid(user):
    login = active().filter_by(uid=user.id, token=session.get("sid")).first()
    if not login or login.token is None or account(user.id).blocked:
        return False
    g.actor = user.mail
    if login.seen < now() - timedelta(minutes=1):
        login.seen = now()
        db.session.commit()
    return True


def record(response):
    if not request.path.startswith("/api/") or not hasattr(g, "started"):
        return
    try:
        # Never store bodies, cookies, query strings or arbitrary unmatched paths.
        rule = request.url_rule.rule if request.url_rule else "unknown"
        target = ", ".join(
            f"{k}={v}"
            for k, v in (request.view_args or {}).items()
            if isinstance(v, int)
        )
        event = dict(
            actor=g.actor,
            method=request.method,
            route=rule,
            target=getattr(g, "target", target)[:120],
            status=response.status_code,
            ms=round((monotonic() - g.started) * 1000),
            ip=request.remote_addr,
            device=device(),
            trace=g.request_id,
        )
        # Release any remaining read transaction before opening the audit writer.
        db.session.remove()
        with db.engine.begin() as conn:
            conn.execute(Event.__table__.insert().values(**event))
            if uuid4().int % 100 == 0:
                conn.execute(
                    Event.__table__.delete().where(
                        Event.at < now() - timedelta(days=90)
                    )
                )
                conn.execute(
                    Login.__table__.delete().where(
                        Login.started < now() - timedelta(days=7)
                    )
                )
    except Exception:
        current_app.logger.exception("Audit write failed")


def accounts():
    rows = (
        db.session.query(User, Account)
        .outerjoin(Account, Account.uid == User.id)
        .order_by(User.id)
    )
    return jsonify(
        users=[
            dict(
                id=u.id,
                name=u.name,
                surname=u.surname,
                phone=u.phone,
                email=u.mail,
                role=u.role,
                registered=iso(a.registered) if a else None,
                last_login=iso(a.last_login) if a else None,
                blocked=bool(a and a.blocked),
            )
            for u, a in rows
        ]
    )


def block(user_id):
    user = User.query.get_or_404(user_id)
    value = request.get_json().get("blocked")
    if not isinstance(value, bool):
        abort(400)
    if user.role == "admin":
        abort(403)
    account(user_id).blocked = value
    if value:
        invalidate(user_id)
    g.target = f"user_id={user_id} · " + ("Блокировка" if value else "Разблокировка")
    db.session.commit()
    return jsonify(blocked=value)


def sessions():
    rows = (
        active()
        .join(User, Login.uid == User.id)
        .add_entity(User)
        .order_by(Login.seen.desc())
    )
    return jsonify(
        sessions=[
            dict(
                id=l.id,
                email=u.mail,
                phone=u.phone,
                ip=l.ip,
                device=l.device,
                current=l.token == session.get("sid"),
                started=iso(l.started),
                seen=iso(l.seen),
            )
            for l, u in rows
        ]
    )


def terminate(session_id):
    row = active().filter_by(id=session_id).first_or_404()
    if row.token == session.get("sid"):
        abort(409)
    row.ended = now()
    db.session.commit()
    return jsonify()


def events():
    page = request.args.get("page", 1, type=int)
    if not 1 <= page <= 1000000:
        abort(400)
    q = Event.query.filter(Event.at >= now() - timedelta(days=90))
    if request.args.get("kind") == "login":
        q = q.filter_by(route="/api/v1/auth/login", method="POST")
    elif request.args.get("kind") == "errors":
        q = q.filter(Event.status >= 400)
    if "user_id" in request.args:
        uid = request.args.get("user_id", type=int)
        if not uid or not 0 < uid < 2**63:
            abort(400)
        q = q.filter_by(actor=User.query.get_or_404(uid).mail)
    rows = q.order_by(Event.id.desc()).offset((page - 1) * 50).limit(51).all()
    return jsonify(
        more=len(rows) > 50,
        events=[
            dict(
                at=iso(e.at),
                actor=e.actor,
                method=e.method,
                route=e.route,
                target=e.target,
                status=e.status,
                ip=e.ip,
                device=e.device,
                ms=e.ms,
                trace=e.trace,
            )
            for e in rows[:50]
        ],
    )


def stats():
    f = db.func
    rows = (
        db.session.query(
            Event.method,
            Event.route,
            f.count(),
            f.sum(db.case((Event.status >= 400, 1), else_=0)),
            f.avg(Event.ms),
        )
        .filter(Event.at >= now() - timedelta(days=1))
        .group_by(Event.method, Event.route)
        .order_by(f.count().desc())
    )
    return jsonify(
        routes=[
            dict(method=m, route=r, count=n, errors=e, ms=round(t))
            for m, r, n, e, t in rows
        ]
    )
