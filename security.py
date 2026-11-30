"""Authentication, RBAC, MFA and audit. No secrets in logs or static assets."""

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from datetime import UTC
from pathlib import Path

import click
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet
from flask import (
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash as legacy_check

PASSWORDS = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
STAFF_ROLES = ("superadmin", "admin", "agent")
PERMISSIONS = {
    "tickets.manage": "Traiter les demandes et répondre aux clients",
    "users.manage": "Suspendre et réactiver les comptes clients",
    "services.manage": "Modifier les services et les prix indicatifs",
    "content.manage": "Modifier les contenus et coordonnées",
    "audit.view": "Consulter les journaux et alertes de sécurité",
}
ROLE_LABELS = {
    "superadmin": "SUPER ADMIN",
    "admin": "ADMIN",
    "agent": "AGENT",
    "client": "CLIENT",
}
_database = None


def db():
    return _database()


def cipher():
    key = current_app.config.get("MFA_ENCRYPTION_KEY")
    if not key:
        # Local development only. Production requires an independent environment key.
        key = base64.urlsafe_b64encode(
            hashlib.sha256(("mfa:" + current_app.secret_key).encode()).digest()
        )
    return Fernet(key)


def encrypt_secret(value):
    return cipher().encrypt(value.encode()).decode()


def decrypt_secret(value):
    return cipher().decrypt(value.encode()).decode()


def hash_password(value):
    return PASSWORDS.hash(value)


def verify_password(stored, value):
    try:
        if stored.startswith("$argon2id$"):
            return PASSWORDS.verify(stored, value)
        return legacy_check(stored, value)
    except (VerifyMismatchError, VerificationError, InvalidHashError, ValueError):
        return False


def strong_password(value):
    # Long passphrases are accepted; reject known trivial or repeated values.
    if (
        not 12 <= len(value) <= 200
        or len(set(value)) < 6
        or value.lower().strip()
        in {"password123456", "administrateur", "admin123456789", "calybambait123"}
    ):
        raise ValueError(
            "Choisissez une phrase de passe unique de 12 à 200 caractères, non répétitive."
        )
    return value


def form_id():
    value = request.form.get("id", type=int)
    if value is None or not 1 <= value <= 9223372036854775807:
        abort(400, "Identifiant invalide.")
    return value


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def can(permission):
    if not g.get("user"):
        return False
    user = g.user
    if not user["active"]:
        return False
    if user["role"] == "superadmin":
        return True
    if user["role"] == "agent":
        return permission == "tickets.manage"
    if user["role"] == "admin":
        try:
            return permission in json.loads(user["permissions"])
        except (ValueError, TypeError):
            return False
    return False


def require_permission(permission):
    if not can(permission):
        audit("access.denied", severity="warning", target=permission)
        db().commit()
        abort(403)


def fingerprint_ip():
    # Honor only the direct peer. A trusted reverse proxy must be configured explicitly.
    return hmac.new(
        current_app.secret_key.encode(),
        (request.remote_addr or "unknown").encode(),
        hashlib.sha256,
    ).hexdigest()


def audit(event, *, user_id=None, target="", severity="info", detail=""):
    actor = (
        user_id if user_id is not None else (g.user["id"] if g.get("user") else None)
    )
    ip = fingerprint_ip() if request else ""
    agent = digest(request.headers.get("User-Agent", "")) if request else ""
    db().execute(
        "INSERT INTO audit_events(actor_id,event,target,severity,detail,ip_hash,agent_hash) VALUES(?,?,?,?,?,?,?)",
        (actor, event, str(target)[:160], severity, detail[:400], ip, agent),
    )


def migrate(connection):
    """Explicit, idempotent migration; preserves IDs and foreign keys."""
    connection.commit()
    schema = connection.execute(
        "SELECT sql FROM sqlite_master WHERE name='users'"
    ).fetchone()["sql"]
    if "superadmin" not in schema:
        connection.execute("PRAGMA foreign_keys=OFF")
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("""CREATE TABLE users_rbac(
                id INTEGER PRIMARY KEY,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('client','agent','admin','superadmin')),active INTEGER NOT NULL DEFAULT 1,
                permissions TEXT NOT NULL DEFAULT '[]',auth_version INTEGER NOT NULL DEFAULT 1,
                totp_secret TEXT,totp_pending TEXT,totp_last_step INTEGER NOT NULL DEFAULT -1,recovery_hashes TEXT NOT NULL DEFAULT '[]')""")
            connection.execute(
                "INSERT INTO users_rbac(id,name,email,password,role,active) SELECT id,name,email,password,role,active FROM users"
            )
            connection.execute(
                "UPDATE users_rbac SET permissions=? WHERE role=?",
                (json.dumps(list(PERMISSIONS)), "admin"),
            )
            connection.execute("DROP TABLE users")
            connection.execute("ALTER TABLE users_rbac RENAME TO users")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.execute("PRAGMA foreign_keys=ON")
    connection.executescript("""
    CREATE TABLE IF NOT EXISTS auth_sessions(token_hash TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),auth_version INTEGER NOT NULL,created INTEGER NOT NULL,last_seen INTEGER NOT NULL,reauth_until INTEGER NOT NULL DEFAULT 0);
    CREATE INDEX IF NOT EXISTS idx_auth_user ON auth_sessions(user_id);
    CREATE TABLE IF NOT EXISTS audit_events(id INTEGER PRIMARY KEY,actor_id INTEGER,event TEXT NOT NULL,target TEXT NOT NULL,severity TEXT NOT NULL,detail TEXT NOT NULL,ip_hash TEXT NOT NULL,agent_hash TEXT NOT NULL,created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE INDEX IF NOT EXISTS idx_audit_actor ON audit_events(actor_id,id);
    CREATE TRIGGER IF NOT EXISTS preserve_last_superadmin_update BEFORE UPDATE OF role,active ON users
    WHEN OLD.role='superadmin' AND OLD.active=1 AND (NEW.role!='superadmin' OR NEW.active!=1)
     AND (SELECT COUNT(*) FROM users WHERE role='superadmin' AND active=1)<=1
    BEGIN SELECT RAISE(ABORT,'last_superadmin'); END;
    CREATE TRIGGER IF NOT EXISTS preserve_last_superadmin_delete BEFORE DELETE ON users
    WHEN OLD.role='superadmin' AND OLD.active=1 AND (SELECT COUNT(*) FROM users WHERE role='superadmin' AND active=1)<=1
    BEGIN SELECT RAISE(ABORT,'last_superadmin'); END;
    """)
    connection.commit()
    if connection.execute("PRAGMA foreign_key_check").fetchall():
        raise RuntimeError("Migration: références invalides.")


def load_identity():
    g.user = None
    g.auth_session = None
    token = session.get("auth_token")
    if not token:
        return
    row = (
        db()
        .execute(
            "SELECT s.*,u.active,u.role,u.auth_version AS current_version FROM auth_sessions s JOIN users u ON u.id=s.user_id WHERE token_hash=?",
            (digest(token),),
        )
        .fetchone()
    )
    now = int(time.time())
    if row:
        idle = 1800 if row["role"] in STAFF_ROLES else 3600
        valid = (
            row["active"]
            and row["auth_version"] == row["current_version"]
            and now - row["last_seen"] < idle
            and now - row["created"] < 28800
        )
    else:
        valid = False
    if not valid:
        if row:
            db().execute(
                "DELETE FROM auth_sessions WHERE token_hash=?", (digest(token),)
            )
            audit("session.expired", user_id=row["user_id"])
            db().commit()
        session.clear()
        flash("Votre session a expiré. Veuillez vous reconnecter.")
        return
    g.user = (
        db().execute("SELECT * FROM users WHERE id=?", (row["user_id"],)).fetchone()
    )
    g.auth_session = row
    db().execute(
        "UPDATE auth_sessions SET last_seen=? WHERE token_hash=?", (now, digest(token))
    )
    db().commit()


def establish(user, mfa=False):
    fresh = (
        db()
        .execute("SELECT * FROM users WHERE id=? AND active=1", (user["id"],))
        .fetchone()
    )
    if not fresh or fresh["auth_version"] != user["auth_version"]:
        abort(403)
    user = fresh
    if user["role"] in STAFF_ROLES and (not mfa or not user["totp_secret"]):
        abort(403)
    destination = session.get("return_to")
    if (
        not destination
        or not destination.startswith(("/espace", "/admin"))
        or destination.startswith("//")
    ):
        destination = None
    if session.get("auth_token"):
        db().execute(
            "DELETE FROM auth_sessions WHERE token_hash=?",
            (digest(session["auth_token"]),),
        )
    session.clear()
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    db().execute(
        "DELETE FROM auth_sessions WHERE created<? OR last_seen<?",
        (now - 28800, now - 3600),
    )
    db().execute(
        "INSERT INTO auth_sessions VALUES(?,?,?,?,?,?)",
        (
            digest(token),
            user["id"],
            user["auth_version"],
            now,
            now,
            now + 300 if mfa else 0,
        ),
    )
    # A new peer/browser combination is signalled in the protected security journal.
    previous = (
        db()
        .execute(
            "SELECT 1 FROM audit_events WHERE actor_id=? AND event='login.success' AND ip_hash=? AND agent_hash=?",
            (
                user["id"],
                fingerprint_ip(),
                digest(request.headers.get("User-Agent", "")),
            ),
        )
        .fetchone()
    )
    if not previous and user["role"] in STAFF_ROLES:
        audit(
            "login.new_device",
            user_id=user["id"],
            severity="warning",
            detail="Première connexion depuis cette combinaison réseau/navigateur.",
        )
    audit("login.success", user_id=user["id"])
    db().commit()
    session["auth_token"] = token
    session["uid"] = user["id"]
    session["csrf"] = secrets.token_hex(32)
    session.permanent = True
    return redirect(
        destination or url_for("admin" if user["role"] in STAFF_ROLES else "dashboard")
    )


def revoke(user_id):
    db().execute("UPDATE users SET auth_version=auth_version+1 WHERE id=?", (user_id,))
    db().execute("DELETE FROM auth_sessions WHERE user_id=?", (user_id,))


def check_bucket(key, limit, period=900):
    """Atomic SQLite counter prevents concurrent requests bypassing the limit."""
    now = int(time.time())
    db().execute("DELETE FROM attempts WHERE expires<=?", (now,))
    db().execute(
        """INSERT INTO attempts(key,count,expires) VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=CASE WHEN attempts.expires<=? THEN 1 ELSE attempts.count+1 END,expires=CASE WHEN attempts.expires<=? THEN excluded.expires ELSE attempts.expires END""",
        (key, now + period, now, now),
    )
    count = (
        db()
        .execute("SELECT count FROM attempts WHERE key=?", (key,))
        .fetchone()["count"]
    )
    db().commit()
    if count > limit:
        audit("auth.rate_limited", target=key.split(":")[0], severity="warning")
        db().commit()
        abort(429, "Trop de tentatives. Réessayez dans quinze minutes.")


def email_bucket(email):
    return (
        "password:"
        + hmac.new(
            current_app.secret_key.encode(), email.encode(), hashlib.sha256
        ).hexdigest()
    )


def password_login(email, password):
    check_bucket("login-ip:" + fingerprint_ip(), 30)
    check_bucket(email_bucket(email), 5)
    user = db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    valid = verify_password(
        user["password"] if user else current_app.config["DUMMY_HASH"], password
    )
    if not user or not user["active"] or not valid:
        audit("login.failed", user_id=user["id"] if user else None, severity="warning")
        db().commit()
        return None
    if not user["password"].startswith("$argon2id$") or PASSWORDS.check_needs_rehash(
        user["password"]
    ):
        db().execute(
            "UPDATE users SET password=? WHERE id=?",
            (hash_password(password), user["id"]),
        )
    db().execute("DELETE FROM attempts WHERE key=?", (email_bucket(email),))
    db().commit()
    if user["role"] in STAFF_ROLES:
        destination = session.get("return_to")
        if session.get("auth_token"):
            db().execute(
                "DELETE FROM auth_sessions WHERE token_hash=?",
                (digest(session["auth_token"]),),
            )
            db().commit()
        session.clear()
        session["pending_uid"] = user["id"]
        session["pending_at"] = int(time.time())
        session["pending_version"] = user["auth_version"]
        session["csrf"] = secrets.token_hex(32)
        if destination:
            session["return_to"] = destination
        return redirect(url_for("mfa_verify" if user["totp_secret"] else "mfa_enroll"))
    return establish(user)


def pending_user():
    uid = session.get("pending_uid")
    if not uid or int(time.time()) - session.get("pending_at", 0) > 300:
        session.clear()
        return None
    user = (
        db().execute("SELECT * FROM users WHERE id=? AND active=1", (uid,)).fetchone()
    )
    if (
        not user
        or user["auth_version"] != session.get("pending_version")
        or user["role"] not in STAFF_ROLES
    ):
        return None
    return user


def otp_step(secret, code):
    if not code or len(code) != 6 or not code.isascii() or not code.isdigit():
        return None
    otp = pyotp.TOTP(secret)
    counter = int(time.time()) // 30
    for step in (counter, counter - 1, counter + 1):
        if hmac.compare_digest(otp.at(step * 30), code):
            return step
    return None


def verify_factor(user, code, recovery=True):
    if not user["totp_secret"]:
        return False
    step = otp_step(decrypt_secret(user["totp_secret"]), code)
    if step is not None:
        cursor = db().execute(
            "UPDATE users SET totp_last_step=? WHERE id=? AND totp_last_step<?",
            (step, user["id"], step),
        )
        return cursor.rowcount == 1
    if recovery:
        code_hash = digest(code.replace("-", "").strip().lower())
        hashes = json.loads(user["recovery_hashes"])
        if code_hash in hashes:
            hashes.remove(code_hash)
            # Optimistic condition ensures a recovery code is consumed only once.
            cursor = db().execute(
                "UPDATE users SET recovery_hashes=? WHERE id=? AND recovery_hashes=?",
                (json.dumps(hashes), user["id"], user["recovery_hashes"]),
            )
            if cursor.rowcount:
                audit("mfa.recovery_used", user_id=user["id"], severity="warning")
                return True
    return False


def recent_required():
    if not g.auth_session or g.auth_session["reauth_until"] < int(time.time()):
        flash(
            "Confirmez votre identité, puis renvoyez votre modification. Aucune modification n’a encore été appliquée."
        )
        return redirect(url_for("reauthenticate"))
    return None


def register_security(app, database):
    global _database
    _database = database
    from datetime import datetime

    app.jinja_env.filters["utcdate"] = lambda value: datetime.fromtimestamp(
        value, UTC
    ).strftime("%d/%m/%Y à %H:%M UTC")
    app.jinja_env.globals.update(
        can=can, role_labels=ROLE_LABELS, staff_roles=STAFF_ROLES
    )

    @app.route("/connexion/verification", methods=["GET", "POST"])
    def mfa_verify():
        user = pending_user()
        if not user:
            return redirect(url_for("login"))
        if not user["totp_secret"]:
            return redirect(url_for("mfa_enroll"))
        if request.method == "POST":
            check_bucket("mfa:" + str(user["id"]), 5)
            if verify_factor(user, request.form.get("code", "").strip()):
                db().commit()
                return establish(user, mfa=True)
            audit("mfa.failed", user_id=user["id"], severity="warning")
            db().commit()
            flash("Code incorrect, expiré ou déjà utilisé.")
        return render_template("mfa.html", enroll=False)

    @app.route("/connexion/configurer-2fa", methods=["GET", "POST"])
    def mfa_enroll():
        user = pending_user()
        if not user:
            return redirect(url_for("login"))
        if user["totp_secret"]:
            return redirect(url_for("mfa_verify"))
        if not user["totp_pending"]:
            secret = pyotp.random_base32()
            db().execute(
                "UPDATE users SET totp_pending=? WHERE id=? AND totp_pending IS NULL",
                (encrypt_secret(secret), user["id"]),
            )
            db().commit()
            secret = decrypt_secret(
                db()
                .execute("SELECT totp_pending FROM users WHERE id=?", (user["id"],))
                .fetchone()["totp_pending"]
            )
        else:
            secret = decrypt_secret(user["totp_pending"])
        if request.method == "POST":
            check_bucket("mfa:" + str(user["id"]), 5)
            step = otp_step(secret, request.form.get("code", "").strip())
            if step is not None:
                codes = [secrets.token_hex(16) for _ in range(8)]
                updated = db().execute(
                    "UPDATE users SET totp_secret=?,totp_pending=NULL,totp_last_step=?,recovery_hashes=? WHERE id=? AND totp_secret IS NULL",
                    (
                        encrypt_secret(secret),
                        step,
                        json.dumps([digest(c) for c in codes]),
                        user["id"],
                    ),
                )
                if updated.rowcount != 1:
                    abort(409)
                audit("mfa.enrolled", user_id=user["id"])
                db().commit()
                # Codes appear once in this response, never in a cookie or log.
                establish(user, mfa=True)
                return render_template("recovery.html", codes=codes)
            audit("mfa.enrollment_failed", user_id=user["id"], severity="warning")
            db().commit()
            flash("Code incorrect ou expiré.")
        return render_template("mfa.html", enroll=True, secret=secret)

    @app.route("/admin/verification", methods=["GET", "POST"])
    def reauthenticate():
        if not g.user:
            return redirect(url_for("login"))
        if g.user["role"] not in STAFF_ROLES:
            abort(403)
        if request.method == "POST":
            check_bucket("reauth:" + str(g.user["id"]), 5)
            if verify_password(
                g.user["password"], request.form.get("password", "")
            ) and verify_factor(
                g.user, request.form.get("code", "").strip(), recovery=False
            ):
                db().execute(
                    "UPDATE auth_sessions SET reauth_until=? WHERE token_hash=?",
                    (int(time.time()) + 300, digest(session["auth_token"])),
                )
                audit("auth.reauthenticated")
                db().commit()
                flash(
                    "Identité confirmée pour cinq minutes. Vous pouvez reprendre votre modification."
                )
                return redirect(url_for("admin"))
            audit("auth.reauth_failed", severity="warning")
            db().commit()
            flash(
                "Mot de passe ou code incorrect. Utilisez un nouveau code non encore utilisé."
            )
        return render_template("reauth.html")

    @app.route("/admin/equipe", methods=["GET", "POST"])
    def staff_management():
        if not g.user:
            return redirect(url_for("login"))
        if g.user["role"] != "superadmin":
            abort(403)
        if request.method == "POST":
            confirmation = recent_required()
            if confirmation:
                return confirmation
            action = request.form.get("action")
            if action == "create":
                name = request.form.get("name", "").strip()
                email = request.form.get("email", "").strip().lower()
                role = request.form.get("role")
                import re

                if (
                    not 1 <= len(name) <= 80
                    or len(email) > 254
                    or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)
                    or role not in STAFF_ROLES
                ):
                    abort(400)
                try:
                    password = strong_password(request.form.get("password", ""))
                except ValueError as e:
                    abort(400, str(e))
                permissions = sorted(set(request.form.getlist("permissions")))
                if not set(permissions) <= set(PERMISSIONS):
                    abort(400)
                try:
                    uid = (
                        db()
                        .execute(
                            "INSERT INTO users(name,email,password,role,permissions) VALUES(?,?,?,?,?)",
                            (
                                name,
                                email,
                                hash_password(password),
                                role,
                                json.dumps(permissions),
                            ),
                        )
                        .lastrowid
                    )
                except sqlite3.IntegrityError:
                    abort(
                        400, "Impossible de créer ce compte. Vérifiez les informations."
                    )
                audit("staff.created", target=uid, detail=role)
            elif action in ("update", "revoke"):
                uid = form_id()
                if uid == g.user["id"]:
                    abort(
                        400,
                        "Vous ne pouvez pas modifier votre propre rôle ou suspendre votre propre compte ici.",
                    )
                # Serialize role changes so the last-super-admin check is race-safe.
                db().execute("BEGIN IMMEDIATE")
                target = (
                    db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
                )
                if not target or target["role"] not in STAFF_ROLES:
                    abort(404)
                if action == "update":
                    role = request.form.get("role")
                    active = 1 if request.form.get("active") == "1" else 0
                    permissions = sorted(set(request.form.getlist("permissions")))
                    if role not in STAFF_ROLES or not set(permissions) <= set(
                        PERMISSIONS
                    ):
                        abort(400)
                    try:
                        db().execute(
                            "UPDATE users SET role=?,active=?,permissions=? WHERE id=?",
                            (role, active, json.dumps(permissions), uid),
                        )
                    except sqlite3.IntegrityError:
                        abort(400, "Le dernier SUPER ADMIN actif doit être conservé.")
                    audit(
                        "staff.updated",
                        target=uid,
                        detail=role + (" actif" if active else " suspendu"),
                    )
                else:
                    audit("sessions.revoked", target=uid)
                revoke(uid)
            else:
                abort(400)
            db().commit()
            flash("Modification enregistrée et sessions concernées révoquées.")
            return redirect(url_for("staff_management"))
        return render_template(
            "staff.html",
            users=db()
            .execute(
                "SELECT id,name,email,role,active,permissions FROM users WHERE role IN (?,?,?)",
                STAFF_ROLES,
            )
            .fetchall(),
            permissions=PERMISSIONS,
        )

    @app.get("/admin/activite")
    def activity():
        if not g.user:
            return redirect(url_for("login"))
        require_permission("audit.view")
        page = min(1000000, max(1, request.args.get("page", 1, type=int)))
        events = (
            db()
            .execute(
                "SELECT a.*,u.name FROM audit_events a LEFT JOIN users u ON u.id=a.actor_id ORDER BY a.id DESC LIMIT 50 OFFSET ?",
                ((page - 1) * 50,),
            )
            .fetchall()
        )
        alerts = (
            db()
            .execute(
                "SELECT COUNT(*) FROM audit_events WHERE severity='warning' AND created>=datetime('now','-1 day')"
            )
            .fetchone()[0]
        )
        return render_template("activity.html", events=events, page=page, alerts=alerts)

    @app.route("/admin/securite", methods=["GET", "POST"])
    def security_settings():
        if not g.user:
            return redirect(url_for("login"))
        if g.user["role"] not in STAFF_ROLES:
            abort(403)
        if request.method == "POST":
            confirmation = recent_required()
            if confirmation:
                return confirmation
            action = request.form.get("action")
            if action == "password":
                check_bucket("password-change:" + str(g.user["id"]), 5)
                if not verify_password(
                    g.user["password"], request.form.get("current_password", "")
                ):
                    audit("password.change_failed", severity="warning")
                    db().commit()
                    abort(400, "Mot de passe actuel incorrect.")
                try:
                    new_password = strong_password(request.form.get("new_password", ""))
                except ValueError as error:
                    abort(400, str(error))
                if verify_password(g.user["password"], new_password):
                    abort(400, "Choisissez une phrase de passe différente.")
                db().execute(
                    "UPDATE users SET password=? WHERE id=?",
                    (hash_password(new_password), g.user["id"]),
                )
                revoke(g.user["id"])
                audit("password.changed")
                db().commit()
                session.clear()
                flash(
                    "Mot de passe modifié. Toutes vos sessions sont déconnectées. Reconnectez-vous avec votre 2FA."
                )
                return redirect(url_for("login"))
            if action != "revoke_others":
                abort(400)
            db().execute(
                "DELETE FROM auth_sessions WHERE user_id=? AND token_hash!=?",
                (g.user["id"], digest(session["auth_token"])),
            )
            audit("sessions.others_revoked")
            db().commit()
            flash("Les autres sessions sont déconnectées.")
            return redirect(url_for("security_settings"))
        sessions = (
            db()
            .execute(
                "SELECT created,last_seen,token_hash FROM auth_sessions WHERE user_id=? AND created>? AND last_seen>? ORDER BY created DESC",
                (g.user["id"], int(time.time()) - 28800, int(time.time()) - 1800),
            )
            .fetchall()
        )
        return render_template(
            "security.html",
            sessions=sessions,
            current_hash=digest(session["auth_token"]),
        )

    @app.cli.command("bootstrap-superadmin")
    @click.option("--email", prompt=True)
    @click.option("--name", prompt=True)
    def bootstrap(email, name):
        if os.environ.get("ALLOW_SUPERADMIN_BOOTSTRAP") != "1":
            raise click.ClickException(
                "Initialisation désactivée. Autorisez explicitement cette commande dans votre terminal local avec ALLOW_SUPERADMIN_BOOTSTRAP=1."
            )
        import re

        if (
            not 1 <= len(name.strip()) <= 80
            or len(email) > 254
            or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)
        ):
            raise click.ClickException("Nom ou adresse e-mail invalide.")
        password = click.prompt(
            "Phrase de passe personnelle (12 caractères minimum)",
            hide_input=True,
            confirmation_prompt=True,
        )
        try:
            strong_password(password)
        except ValueError as e:
            raise click.ClickException(str(e))
        db().execute("BEGIN IMMEDIATE")
        if db().execute("SELECT 1 FROM users WHERE role='superadmin'").fetchone():
            raise click.ClickException(
                "Initialisation déjà effectuée. Utilisez un SUPER ADMIN existant pour gérer l’équipe."
            )
        try:
            uid = (
                db()
                .execute(
                    "INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                    (
                        name.strip(),
                        email.strip().lower(),
                        hash_password(password),
                        "superadmin",
                    ),
                )
                .lastrowid
            )
        except sqlite3.IntegrityError:
            raise click.ClickException(
                "Adresse déjà utilisée. Aucune élévation automatique de privilège n’est autorisée."
            )
        # CLI audit contains no credentials, password, MFA secret or email.
        db().execute(
            "INSERT INTO audit_events(actor_id,event,target,severity,detail,ip_hash,agent_hash) VALUES(?,'superadmin.bootstrapped',?,'info','','','')",
            (uid, str(uid)),
        )
        db().commit()
        click.echo(
            "SUPER ADMIN créé. Connectez-vous puis configurez obligatoirement votre application 2FA."
        )

    @app.cli.command("backup-db")
    @click.option(
        "--directory", required=True, type=click.Path(file_okay=False, path_type=Path)
    )
    @click.option("--keep", default=7, type=click.IntRange(1, 365))
    def backup(directory, keep):
        import tempfile

        key = os.environ.get("BACKUP_ENCRYPTION_KEY")
        if not key:
            raise click.ClickException(
                "Configurer BACKUP_ENCRYPTION_KEY dans l’environnement (clé Fernet dédiée)."
            )
        try:
            box = Fernet(key.encode())
        except ValueError:
            raise click.ClickException("Clé de sauvegarde invalide.")
        if (
            directory.resolve().is_relative_to(Path(app.static_folder).resolve())
            or directory.resolve() == Path(app.config["DATABASE"]).parent.resolve()
        ):
            raise click.ClickException(
                "Choisissez un dossier privé séparé, hors des fichiers publics et de la base active."
            )
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        dest = directory / (
            "caly-"
            + time.strftime("%Y%m%d-%H%M%S")
            + "-"
            + secrets.token_hex(3)
            + ".sqlite3.enc"
        )
        with tempfile.TemporaryDirectory() as work:
            snapshot = Path(work) / "snapshot.sqlite3"
            output = sqlite3.connect(snapshot)
            try:
                db().backup(output)
                if output.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise click.ClickException(
                        "La sauvegarde n’a pas passé le contrôle d’intégrité."
                    )
            finally:
                output.close()
            payload = box.encrypt(snapshot.read_bytes())
        fd = os.open(dest, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as file:
            file.write(payload)
        for old in sorted(
            directory.glob("caly-*.sqlite3.enc"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )[keep:]:
            old.unlink()
        click.echo(
            "Sauvegarde chiffrée terminée. Conservez les clés séparément et vérifiez une restauration sur un environnement isolé."
        )

    @app.cli.command("verify-backup")
    @click.option(
        "--file",
        required=True,
        type=click.Path(exists=True, dir_okay=False, path_type=Path),
    )
    def verify_backup(file):
        import tempfile

        from cryptography.fernet import InvalidToken

        key = os.environ.get("BACKUP_ENCRYPTION_KEY")
        if not key:
            raise click.ClickException("Configurer BACKUP_ENCRYPTION_KEY.")
        try:
            payload = Fernet(key.encode()).decrypt(file.read_bytes())
        except (InvalidToken, ValueError):
            raise click.ClickException("Sauvegarde illisible avec cette clé.")
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "verify.sqlite3"
            path.write_bytes(payload)
            connection = sqlite3.connect(path)
            try:
                if (
                    connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                    or connection.execute("PRAGMA foreign_key_check").fetchall()
                ):
                    raise click.ClickException("Contrôle d’intégrité refusé.")
                if not connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='users'"
                ).fetchone():
                    raise click.ClickException("Schéma inattendu.")
            finally:
                connection.close()
        click.echo(
            "Sauvegarde déchiffrée et intégrité vérifiée, sans modifier la base active."
        )
