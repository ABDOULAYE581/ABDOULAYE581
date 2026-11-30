"""CALY IT MALI portal. Run init-db, bootstrap-superadmin, then serve with a WSGI server."""

import os
import re
import secrets
import sqlite3
from datetime import timedelta
from functools import wraps
from pathlib import Path

import click
from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

import security

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("CALY_DATA_DIR", ROOT / "instance"))
DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
secret = os.environ.get("SECRET_KEY")
if not secret:
    key = DATA / "secret.key"
    if not key.exists():
        fd = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_hex(32))
    secret = key.read_text()
app = Flask(__name__, static_folder="assets", static_url_path="/assets")
app.config.update(
    SECRET_KEY=secret,
    DATABASE=str(DATA / "caly.sqlite3"),
    MAX_CONTENT_LENGTH=100_000,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    SESSION_COOKIE_NAME="caly_session",
    MFA_ENCRYPTION_KEY=os.environ.get("MFA_ENCRYPTION_KEY"),
)
# Explicit HTTPS iframe-preview mode: CHIPS keeps the session scoped to the
# embedding site even when ordinary third-party cookies are blocked. Normal
# deployments retain SameSite=Lax; this mode never removes CSRF validation.
if os.environ.get("CALY_EMBEDDED_PREVIEW") == "1":
    app.config.update(
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_SAMESITE="None",
        SESSION_COOKIE_PARTITIONED=True,
        EMBEDDED_PREVIEW=True,
        SESSION_COOKIE_NAME="__Host-call_preview_session",
    )

if os.environ.get("CALY_ENV") == "production" and (
    not os.environ.get("SECRET_KEY")
    or len(os.environ["SECRET_KEY"]) < 32
    or os.environ.get("COOKIE_SECURE") != "1"
    or not os.environ.get("MFA_ENCRYPTION_KEY")
):
    raise RuntimeError(
        "Production: configurer SECRET_KEY, MFA_ENCRYPTION_KEY et COOKIE_SECURE=1."
    )

STATUSES = ("Nouvelle", "En cours", "En attente du client", "Terminée", "Annulée")


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"], timeout=15)
        if app.config["DATABASE"] != ":memory:":
            os.chmod(app.config["DATABASE"], 0o600)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


@app.teardown_appcontext
def close_db(error):
    connection = g.pop("db", None)
    if connection:
        connection.close()


def init_db():
    db().executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('client','admin')), active INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), subject TEXT NOT NULL, service TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Nouvelle', created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, ticket_id INTEGER NOT NULL REFERENCES tickets(id), user_id INTEGER NOT NULL REFERENCES users(id), body TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS services(id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL, price TEXT NOT NULL DEFAULT '');
    CREATE TABLE IF NOT EXISTS attempts(key TEXT PRIMARY KEY, count INTEGER NOT NULL, expires INTEGER NOT NULL);
    """)
    source = (ROOT / "index.html").read_text()
    for card in re.findall(r'<article class="svc".*?</article>', source, re.DOTALL):
        sid = re.search(r'id="([^"]+)"', card)[1]
        title = re.search(r"<h3>(.*?)</h3>", card)[1]
        desc = re.search(r'<p class="svc-tag">.*?</p>\s*<p>(.*?)</p>', card, re.DOTALL)[
            1
        ]
        db().execute(
            "INSERT OR IGNORE INTO services VALUES(?,?,?,?)", (sid, title, desc, "")
        )
    for key, value in [
        ("headline", "Des solutions simples pour vos besoins numériques."),
        (
            "intro",
            "Un problème de téléphone, un site à créer ou une page à développer ? Trouvez le bon service et échangez directement avec CALY IT MALI.",
        ),
        ("phone", "+22377617957"),
    ]:
        db().execute("INSERT OR IGNORE INTO settings VALUES(?,?)", (key, value))
    db().executescript("""CREATE INDEX IF NOT EXISTS idx_tickets_user ON tickets(user_id,id);
    CREATE INDEX IF NOT EXISTS idx_messages_ticket ON messages(ticket_id,id);""")
    db().commit()
    security.migrate(db())


@app.before_request
def protect():
    g.user = None
    if request.endpoint in {"static", "home", "site_data"}:
        return
    security.load_identity()
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(32)
    if request.method == "POST" and not secrets.compare_digest(
        request.form.get("csrf", ""), session["csrf"]
    ):
        g.csrf_expired = True
        g.form_recovery_url = (
            request.path
            if request.url_rule and "GET" in request.url_rule.methods
            else url_for("login")
        )
        abort(400, "Formulaire expiré. Rechargez la page.")


@app.after_request
def headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'"
    )
    if app.config.get("EMBEDDED_PREVIEW"):
        response.headers.pop("X-Frame-Options", None)
        response.headers["Content-Security-Policy"] += (
            "; frame-ancestors 'self' https://arena.ai https://*.arena.ai"
            " https://arena.site https://*.arena.site"
        )
    if request.path.startswith(
        ("/espace", "/admin", "/connexion", "/inscription", "/api/site")
    ):
        response.headers["Cache-Control"] = "no-store"
    if os.environ.get("CALY_ENV") == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.path.startswith(("/connexion", "/admin")):
        response.headers["Cache-Control"] = "no-store"
    return response


def protected(admin=False):
    def deco(fn):
        @wraps(fn)
        def inner(*a, **kw):
            if not g.user:
                if request.method == "GET":
                    session["return_to"] = request.path
                return redirect(url_for("login"))
            if admin and g.user["role"] not in security.STAFF_ROLES:
                security.audit("access.denied", severity="warning", target="admin")
                db().commit()
                abort(403)
            return fn(*a, **kw)

        return inner

    return deco


FIELD_LABELS = {
    "name": "Votre nom",
    "email": "Adresse e-mail",
    "password": "Mot de passe",
    "subject": "Objet de la demande",
    "body": "Votre message",
    "service": "Service",
    "phone": "Téléphone",
    "headline": "Titre principal",
    "intro": "Présentation",
    "title": "Titre du service",
    "description": "Description",
    "price": "Prix indicatif",
}


def field(name, maximum=500, minimum=1):
    raw = request.form.get(name, "")
    value = raw if name == "password" else raw.strip()
    if not minimum <= len(value) <= maximum:
        abort(
            400,
            f"{FIELD_LABELS.get(name, 'Ce champ')} : saisissez entre {minimum} et {maximum} caractères.",
        )
    return value


def rate_limit(key, limit):
    security.check_bucket(key, limit)


@app.route("/")
def home():
    return send_from_directory(ROOT, "index.html")


@app.get("/api/site")
def site_data():
    return jsonify(
        settings={
            r["key"]: r["value"]
            for r in db().execute(
                "SELECT * FROM settings WHERE key IN ('headline','intro','phone')"
            )
        },
        services=[dict(r) for r in db().execute("SELECT * FROM services")],
    )


@app.route("/inscription", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        rate_limit("register:" + str(request.remote_addr), 10)
        name = field("name", 80)
        email = field("email", 254).lower()
        password = field("password", 200, 12)
        try:
            security.strong_password(password)
        except ValueError as error:
            abort(400, str(error))
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            abort(400, "Adresse e-mail invalide.")
        try:
            db().execute(
                "INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                (name, email, security.hash_password(password), "client"),
            )
            security.audit("client.registered", target="client")
            db().commit()
        except sqlite3.IntegrityError:
            flash(
                "Impossible de créer ce compte. Essayez une autre adresse ou connectez-vous."
            )
            return render_template("auth.html", register=True)
        flash("Votre compte est créé. Connectez-vous.")
        return redirect(url_for("login"))
    return render_template("auth.html", register=True)


@app.route("/connexion", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = field("email", 254).lower()
        password = field("password", 200)
        result = security.password_login(email, password)
        if result is not None:
            return result
        flash("Adresse e-mail ou mot de passe incorrect.")
    return render_template("auth.html", register=False)


@app.post("/deconnexion")
def logout():
    if session.get("auth_token"):
        db().execute(
            "DELETE FROM auth_sessions WHERE token_hash=?",
            (security.digest(session["auth_token"]),),
        )
        security.audit("logout")
        db().commit()
    session.clear()
    return redirect(url_for("home"))


@app.route("/espace", methods=["GET", "POST"])
@protected()
def dashboard():
    if request.method == "POST":
        subject = field("subject", 150)
        service = field("service", 80)
        body = field("body", 4000)
        if not db().execute("SELECT 1 FROM services WHERE id=?", (service,)).fetchone():
            abort(400)
        ticket = (
            db()
            .execute(
                "INSERT INTO tickets(user_id,subject,service) VALUES(?,?,?)",
                (g.user["id"], subject, service),
            )
            .lastrowid
        )
        db().execute(
            "INSERT INTO messages(ticket_id,user_id,body) VALUES(?,?,?)",
            (ticket, g.user["id"], body),
        )
        db().commit()
        security.audit("ticket.created", target=ticket)
        db().commit()
        flash("Demande envoyée. Vous pouvez suivre les réponses ici.")
        return redirect(url_for("ticket", tid=ticket))
    tickets = (
        db()
        .execute(
            "SELECT * FROM tickets WHERE user_id=? ORDER BY id DESC", (g.user["id"],)
        )
        .fetchall()
    )
    return render_template(
        "dashboard.html",
        tickets=tickets,
        services=db().execute("SELECT * FROM services").fetchall(),
    )


@app.route("/espace/demandes/<int:tid>", methods=["GET", "POST"])
@protected()
def ticket(tid):
    if not 1 <= tid <= 9223372036854775807:
        abort(404)
    item = (
        db()
        .execute(
            "SELECT t.*,u.name FROM tickets t JOIN users u ON u.id=t.user_id WHERE t.id=?",
            (tid,),
        )
        .fetchone()
    )
    if not item:
        abort(404)
    if not security.can("tickets.manage") and item["user_id"] != g.user["id"]:
        abort(403)
    if request.method == "POST":
        if request.form.get("action") == "status":
            security.require_permission("tickets.manage")
            status = field("status", 50)
            if status not in STATUSES:
                abort(400)
            db().execute("UPDATE tickets SET status=? WHERE id=?", (status, tid))
            security.audit("ticket.status_changed", target=tid, detail=status)
        else:
            db().execute(
                "INSERT INTO messages(ticket_id,user_id,body) VALUES(?,?,?)",
                (tid, g.user["id"], field("body", 4000)),
            )
        security.audit("ticket.message_or_status", target=tid)
        db().commit()
        return redirect(url_for("ticket", tid=tid))
    messages = (
        db()
        .execute(
            "SELECT m.*,u.name,u.role FROM messages m JOIN users u ON u.id=m.user_id WHERE ticket_id=? ORDER BY m.id",
            (tid,),
        )
        .fetchall()
    )
    return render_template(
        "ticket.html", ticket=item, messages=messages, statuses=STATUSES
    )


@app.route("/admin", methods=["GET", "POST"])
@protected(admin=True)
def admin():
    if request.method == "POST":
        action = field("action", 30)
        permission = {
            "settings": "content.manage",
            "service": "services.manage",
            "user": "users.manage",
        }.get(action)
        if not permission:
            abort(400)
        security.require_permission(permission)
        confirmation = security.recent_required()
        if confirmation:
            return confirmation
        if action == "settings":
            phone = field("phone", 20)
            if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone):
                abort(
                    400, "Téléphone au format international requis, ex. +22377617957."
                )
            for key, value in [
                ("phone", phone),
                ("headline", field("headline", 180)),
                ("intro", field("intro", 600)),
            ]:
                db().execute("UPDATE settings SET value=? WHERE key=?", (value, key))
        elif action == "service":
            sid = field("id", 80)
            if not db().execute("SELECT 1 FROM services WHERE id=?", (sid,)).fetchone():
                abort(404)
            db().execute(
                "UPDATE services SET title=?,description=?,price=? WHERE id=?",
                (
                    field("title", 180),
                    field("description", 1200),
                    field("price", 100, 0),
                    sid,
                ),
            )
        elif action == "user":
            uid = security.form_id()
            if (
                not db()
                .execute("SELECT 1 FROM users WHERE id=? AND role=?", (uid, "client"))
                .fetchone()
            ):
                abort(404)
            db().execute(
                "UPDATE users SET active=1-active WHERE id=? AND role=?",
                (uid, "client"),
            )
        else:
            abort(400)
        security.audit(
            "admin." + action + "_updated",
            target=uid if action == "user" else sid if action == "service" else "site",
        )
        if action == "user":
            security.revoke(uid)
        db().commit()
        flash("Modifications enregistrées.")
        return redirect(url_for("admin"))
    return render_template(
        "admin.html",
        alerts=db()
        .execute(
            "SELECT COUNT(*) FROM audit_events WHERE severity='warning' AND created>=datetime('now','-1 day')"
        )
        .fetchone()[0]
        if security.can("audit.view")
        else 0,
        tickets=db()
        .execute(
            "SELECT t.*,u.name FROM tickets t JOIN users u ON u.id=t.user_id ORDER BY t.id DESC"
        )
        .fetchall()
        if security.can("tickets.manage")
        else [],
        users=db()
        .execute(
            'SELECT id,name,email,active FROM users WHERE role="client" ORDER BY id DESC'
        )
        .fetchall()
        if security.can("users.manage")
        else [],
        services=db().execute("SELECT * FROM services").fetchall()
        if security.can("services.manage")
        else [],
        settings={r["key"]: r["value"] for r in db().execute("SELECT * FROM settings")},
    )


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(429)
@app.errorhandler(413)
@app.errorhandler(409)
@app.errorhandler(500)
def error(e):
    if e.code == 403:
        db().rollback()
        security.audit(
            "access.denied", target=request.endpoint or "unknown", severity="warning"
        )
        db().commit()
    response = app.make_response((render_template("error.html", error=e), e.code))
    if e.code == 429:
        response.headers["Retry-After"] = "900"
    return response


@app.get("/confidentialite")
def privacy():
    return render_template("privacy.html")


@app.cli.command("init-db")
def init_command():
    init_db()
    click.echo("Base initialisée.")


security.register_security(app, db)
app.config["DUMMY_HASH"] = security.hash_password(secrets.token_urlsafe(32))
with app.app_context():
    security.cipher()  # Fail early on an invalid encryption key.
