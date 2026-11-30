"""Security regression tests. All identities and keys are isolated test fixtures."""

import json
import os
import re
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import pyotp
import test_portal as portal_tests
from cryptography.fernet import Fernet

import security
from app import app, db, init_db

SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
PASSWORD = "long-test-password"


class SecurityTests(unittest.TestCase):
    csrf = portal_tests.PortalTests.csrf
    post = portal_tests.PortalTests.post
    login = portal_tests.PortalTests.login
    tearDown = portal_tests.PortalTests.tearDown

    def setUp(self):
        portal_tests.PortalTests.setUp(self)
        with app.app_context():
            for email, role in [
                ("super@example.test", "superadmin"),
                ("agent@example.test", "agent"),
                ("limited@example.test", "admin"),
            ]:
                db().execute(
                    "INSERT INTO users(name,email,password,role,totp_secret) VALUES(?,?,?,?,?)",
                    (
                        role,
                        email,
                        security.hash_password(PASSWORD),
                        role,
                        security.encrypt_secret(SECRET),
                    ),
                )
            db().execute(
                "INSERT INTO tickets(user_id,subject,service) VALUES(2,?,?)",
                ("Besoin client", "svc-web-1"),
            )
            db().commit()

    def begin_login(self, email):
        self.client.get("/connexion")
        return self.post("/connexion", email=email, password=PASSWORD)

    def test_password_and_mfa_secrets_not_plaintext(self):
        self.login("admin@example.test")  # legacy scrypt is upgraded on success.
        with app.app_context():
            user = (
                db()
                .execute("SELECT * FROM users WHERE email='admin@example.test'")
                .fetchone()
            )
            self.assertTrue(user["password"].startswith("$argon2id$"))
            self.assertNotEqual(user["totp_secret"], SECRET)
            self.assertEqual(security.decrypt_secret(user["totp_secret"]), SECRET)
        self.assertNotIn(SECRET, self.client.get("/admin").text)
        self.assertNotIn(PASSWORD, self.client.get("/admin/activite").text)

    def test_password_alone_does_not_open_admin(self):
        response = self.begin_login("super@example.test")
        self.assertIn("/connexion/verification", response.location)
        self.assertEqual(self.client.get("/admin").status_code, 302)
        with self.client.session_transaction() as state:
            self.assertNotIn("auth_token", state)

    def test_client_forbidden_from_every_staff_route(self):
        self.login("one@example.test")
        for route in [
            "/admin",
            "/admin/equipe",
            "/admin/securite",
            "/admin/activite",
            "/admin/verification",
        ]:
            self.assertEqual(self.client.get(route).status_code, 403, route)
            if route != "/admin/activite":
                self.assertEqual(
                    self.post(route, action="create", role="superadmin").status_code,
                    403,
                    route,
                )

    def test_agent_can_handle_tickets_but_not_staff_content_or_users(self):
        self.login("agent@example.test")
        self.assertEqual(self.client.get("/admin").status_code, 200)
        self.assertEqual(
            self.post(
                "/espace/demandes/1", action="status", status="En cours"
            ).status_code,
            302,
        )
        for action in ["settings", "service", "user"]:
            self.assertEqual(
                self.post(
                    "/admin", action=action, id="2", role="superadmin"
                ).status_code,
                403,
            )
        self.assertEqual(self.client.get("/admin/equipe").status_code, 403)
        self.assertEqual(self.client.get("/admin/activite").status_code, 403)

    def test_admin_permission_is_checked_server_side(self):
        self.login("limited@example.test")
        self.assertEqual(self.client.get("/admin").status_code, 200)
        self.assertEqual(self.post("/admin", action="user", id="2").status_code, 403)
        self.assertEqual(self.client.get("/espace/demandes/1").status_code, 403)
        self.assertEqual(self.client.get("/admin/equipe").status_code, 403)
        with app.app_context():
            db().execute(
                "UPDATE users SET permissions='[\"tickets.manage\"]' WHERE email='limited@example.test'"
            )
            db().commit()
        self.assertEqual(self.client.get("/espace/demandes/1").status_code, 200)
        self.assertEqual(self.post("/admin", action="settings").status_code, 403)

    def test_totp_replay_is_rejected(self):
        self.login("super@example.test")
        self.post("/deconnexion")
        self.begin_login("super@example.test")
        response = self.post("/connexion/verification", code=pyotp.TOTP(SECRET).now())
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("auth_token", self.session_data())

    def session_data(self):
        with self.client.session_transaction() as state:
            return dict(state)

    def test_recovery_code_single_use(self):
        code = secrets.token_hex(16)
        with app.app_context():
            db().execute(
                "UPDATE users SET recovery_hashes=? WHERE email='super@example.test'",
                (json.dumps([security.digest(code)]),),
            )
            db().commit()
        self.begin_login("super@example.test")
        self.assertEqual(
            self.post("/connexion/verification", code=code).status_code, 302
        )
        self.post("/deconnexion")
        self.begin_login("super@example.test")
        self.assertEqual(
            self.post("/connexion/verification", code=code).status_code, 200
        )
        self.assertNotIn("auth_token", self.session_data())

    def test_mfa_failure_limit(self):
        self.begin_login("super@example.test")
        for i in range(6):
            result = self.post("/connexion/verification", code="not-a-code")
        self.assertEqual(result.status_code, 429)
        self.assertNotIn("auth_token", self.session_data())

    def test_login_failure_lock_expires(self):
        self.client.get("/connexion")
        for i in range(6):
            result = self.post("/connexion", email="one@example.test", password="wrong")
        self.assertEqual(result.status_code, 429)
        self.assertEqual(result.headers["Retry-After"], "900")
        with app.app_context():
            db().execute("UPDATE attempts SET expires=?", (int(time.time()) - 1,))
            db().commit()
        self.assertEqual(
            self.post(
                "/connexion", email="one@example.test", password=PASSWORD
            ).status_code,
            302,
        )

    def test_reauthentication_required_before_sensitive_change(self):
        self.login("super@example.test")
        with app.app_context():
            db().execute("UPDATE auth_sessions SET reauth_until=0")
            db().commit()
        result = self.post(
            "/admin",
            action="settings",
            phone="+22370000000",
            headline="Modification",
            intro="Description",
        )
        self.assertEqual(result.status_code, 302)
        self.assertIn("/admin/verification", result.location)
        self.assertNotEqual(
            self.client.get("/api/site").json["settings"]["phone"], "+22370000000"
        )
        # The OTP consumed for login cannot authorize a second action.
        self.assertEqual(
            self.post(
                "/admin/verification", password=PASSWORD, code=pyotp.TOTP(SECRET).now()
            ).status_code,
            200,
        )

    def test_revoked_cookie_cannot_be_replayed(self):
        self.login("one@example.test")
        cookie = self.client.get_cookie(app.config["SESSION_COOKIE_NAME"]).value
        token = self.session_data()["auth_token"]
        with app.app_context():
            stored = db().execute("SELECT token_hash FROM auth_sessions").fetchone()[0]
            self.assertEqual(stored, security.digest(token))
            self.assertNotEqual(stored, token)
        self.post("/deconnexion")
        self.client.set_cookie(app.config["SESSION_COOKIE_NAME"], cookie)
        self.assertEqual(self.client.get("/espace").status_code, 302)

    def test_session_expires_for_clients_and_pending_mfa(self):
        self.login("one@example.test")
        with app.app_context():
            db().execute(
                "UPDATE auth_sessions SET last_seen=?", (int(time.time()) - 3601,)
            )
            db().commit()
        self.assertEqual(self.client.get("/espace").status_code, 302)
        self.begin_login("super@example.test")
        with self.client.session_transaction() as state:
            state["pending_at"] = int(time.time()) - 301
        self.assertEqual(self.client.get("/connexion/verification").status_code, 302)
        self.assertNotIn("auth_token", self.session_data())

    def test_superadmin_can_manage_staff_and_revoke_sessions(self):
        self.login("super@example.test")
        self.assertEqual(self.client.get("/admin/equipe").status_code, 200)
        self.assertEqual(
            self.post(
                "/admin/equipe",
                action="create",
                name="Nouvel agent",
                email="new-agent@example.test",
                password="a-unique-initial-passphrase",
                role="agent",
            ).status_code,
            302,
        )
        with app.app_context():
            created = (
                db()
                .execute("SELECT * FROM users WHERE email='new-agent@example.test'")
                .fetchone()
            )
            self.assertEqual(created["role"], "agent")
            self.assertFalse(created["totp_secret"])
        # Force a live server session then verify revocation is immediate.
        with app.app_context():
            target = (
                db()
                .execute("SELECT id FROM users WHERE email='agent@example.test'")
                .fetchone()[0]
            )
            db().execute(
                "INSERT INTO auth_sessions VALUES(?,?,?,?,?,?)",
                ("fixture", target, 1, int(time.time()), int(time.time()), 0),
            )
            db().commit()
        self.assertEqual(
            self.post(
                "/admin/equipe",
                action="update",
                id=str(target),
                role="admin",
                active="1",
                permissions="content.manage",
            ).status_code,
            302,
        )
        with app.app_context():
            self.assertEqual(
                db()
                .execute(
                    "SELECT COUNT(*) FROM auth_sessions WHERE user_id=?", (target,)
                )
                .fetchone()[0],
                0,
            )

    def test_oversized_identifiers_do_not_cause_server_errors(self):
        self.login("super@example.test")
        huge = "9" * 200
        self.assertEqual(self.client.get("/espace/demandes/" + huge).status_code, 404)
        self.assertEqual(self.post("/admin", action="user", id=huge).status_code, 400)
        self.assertEqual(
            self.post(
                "/admin/equipe", action="update", id=huge, role="agent", active="1"
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.get("/admin/activite?page=" + huge).status_code, 200
        )

    def test_last_superadmin_protected_in_database(self):
        with app.app_context():
            for sql in [
                "DELETE FROM users WHERE role='superadmin'",
                "UPDATE users SET role='admin' WHERE role='superadmin'",
                "UPDATE users SET active=0 WHERE role='superadmin'",
            ]:
                with self.assertRaises(sqlite3.IntegrityError):
                    db().execute(sql)
                db().rollback()
            self.assertEqual(
                db()
                .execute(
                    "SELECT COUNT(*) FROM users WHERE role='superadmin' AND active=1"
                )
                .fetchone()[0],
                1,
            )

    def test_no_self_role_change_or_public_promotion(self):
        self.login("super@example.test")
        own = self.session_data()["uid"]
        self.assertEqual(
            self.post(
                "/admin/equipe", action="update", id=str(own), role="agent", active="1"
            ).status_code,
            400,
        )
        self.post("/deconnexion")
        self.client.get("/inscription")
        self.post(
            "/inscription",
            name="Public",
            email="public@example.test",
            password="a-long-client-passphrase",
            role="superadmin",
            permissions="users.manage",
        )
        with app.app_context():
            self.assertEqual(
                db()
                .execute("SELECT role FROM users WHERE email='public@example.test'")
                .fetchone()[0],
                "client",
            )

    def test_csrf_xss_and_sql_injection(self):
        self.login("super@example.test")
        self.assertEqual(
            self.client.post("/admin/equipe", data={"action": "create"}).status_code,
            400,
        )
        self.post(
            "/admin",
            action="service",
            id="svc-web-1",
            title="<script>alert(1)</script>",
            description="Description",
            price="",
        )
        html = self.client.get("/admin").text
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.post("/deconnexion")
        self.client.get("/connexion")
        self.assertEqual(
            self.post(
                "/connexion", email="' OR 1=1 --", password="anything"
            ).status_code,
            200,
        )
        self.assertNotIn("auth_token", self.session_data())

    def test_new_device_alert_and_failed_auth_are_audited(self):
        self.login("super@example.test")
        html = self.client.get("/admin").text
        self.assertIn("alerte(s) de sécurité", html)
        events = self.client.get("/admin/activite").text
        self.assertIn("login.new_device", events)
        self.assertIn("login.success", events)
        self.post("/deconnexion")
        self.client.get("/connexion")
        self.post(
            "/connexion", email="super@example.test", password="wrong-secret-never-log"
        )
        with app.app_context():
            log = " ".join(
                str(tuple(r)) for r in db().execute("SELECT * FROM audit_events")
            )
            self.assertIn("login.failed", log)
            self.assertNotIn("wrong-secret-never-log", log)
            self.assertNotIn(SECRET, log)

    def test_staff_enrollment_and_recovery_codes_not_in_cookies(self):
        with app.app_context():
            db().execute(
                "UPDATE users SET totp_secret=NULL WHERE email='super@example.test'"
            )
            db().commit()
        result = self.begin_login("super@example.test")
        self.assertIn("/configurer-2fa", result.location)
        html = self.client.get(result.location).text
        secret = re.search(r"<code>([A-Z2-7]+)</code>", html)[1]
        self.assertNotIn(secret, str(self.session_data()))
        result = self.post("/connexion/configurer-2fa", code=pyotp.TOTP(secret).now())
        self.assertEqual(result.status_code, 200)
        self.assertIn("Conservez vos codes", result.text)
        codes = re.findall(r"<code>([a-f0-9]{32})</code>", result.text)
        self.assertEqual(len(codes), 8)
        self.assertNotIn(codes[0], str(self.session_data()))
        self.assertEqual(self.client.get("/admin").status_code, 200)
        with app.app_context():
            row = (
                db()
                .execute("SELECT * FROM users WHERE email='super@example.test'")
                .fetchone()
            )
            self.assertNotIn(codes[0], row["recovery_hashes"])
            self.assertNotEqual(row["totp_secret"], secret)

    def test_bootstrap_is_one_time_local_command(self):
        runner = app.test_cli_runner()
        result = runner.invoke(
            args=[
                "bootstrap-superadmin",
                "--email",
                "other@example.test",
                "--name",
                "Owner",
            ]
        )
        self.assertNotEqual(result.exit_code, 0)
        with patch.dict(os.environ, {"ALLOW_SUPERADMIN_BOOTSTRAP": "1"}):
            result = runner.invoke(
                args=[
                    "bootstrap-superadmin",
                    "--email",
                    "other@example.test",
                    "--name",
                    "Owner",
                ],
                input="a-unique-personal-passphrase\na-unique-personal-passphrase\n",
            )
        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("déjà effectuée", result.output)
        self.assertNotIn("a-unique-personal-passphrase", result.output)
        self.assertEqual(self.client.get("/bootstrap-superadmin").status_code, 404)

    def test_password_rotation_revokes_all_sessions(self):
        self.login("super@example.test")
        self.assertEqual(
            self.post(
                "/admin/securite",
                action="password",
                current_password="wrong",
                new_password="a-new-private-long-passphrase",
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post(
                "/admin/securite",
                action="password",
                current_password=PASSWORD,
                new_password="a-new-private-long-passphrase",
            ).status_code,
            302,
        )
        self.assertNotIn("auth_token", self.session_data())
        with app.app_context():
            user = (
                db()
                .execute("SELECT * FROM users WHERE email='super@example.test'")
                .fetchone()
            )
            self.assertTrue(
                security.verify_password(
                    user["password"], "a-new-private-long-passphrase"
                )
            )
            self.assertFalse(security.verify_password(user["password"], PASSWORD))
            self.assertEqual(
                db()
                .execute(
                    "SELECT COUNT(*) FROM auth_sessions WHERE user_id=?", (user["id"],)
                )
                .fetchone()[0],
                0,
            )

    def test_successful_reauthentication(self):
        self.login("super@example.test")
        with app.app_context():
            db().execute("UPDATE auth_sessions SET reauth_until=0")
            db().commit()
        code = pyotp.TOTP(SECRET).at((int(time.time()) // 30 + 1) * 30)
        response = self.post("/admin/verification", password=PASSWORD, code=code)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.post(
                "/admin",
                action="settings",
                headline="Titre confirmé",
                intro="Présentation confirmée",
                phone="+22370000000",
            ).status_code,
            302,
        )
        self.assertEqual(
            self.client.get("/api/site").json["settings"]["headline"], "Titre confirmé"
        )

    def test_encrypted_backup_and_verification(self):
        key = Fernet.generate_key().decode()
        with (
            tempfile.TemporaryDirectory() as work,
            patch.dict(os.environ, {"BACKUP_ENCRYPTION_KEY": key}),
        ):
            runner = app.test_cli_runner()
            result = runner.invoke(args=["backup-db", "--directory", work])
            self.assertEqual(result.exit_code, 0, result.output)
            path = next(Path(work).glob("*.enc"))
            self.assertNotIn(b"SQLite format", path.read_bytes())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            result = runner.invoke(args=["verify-backup", "--file", str(path)])
            self.assertEqual(result.exit_code, 0, result.output)
            snapshot = Path(work) / "restored.sqlite3"
            snapshot.write_bytes(Fernet(key.encode()).decrypt(path.read_bytes()))
            conn = sqlite3.connect(snapshot)
            self.assertEqual(
                conn.execute(
                    "SELECT COUNT(*) FROM users WHERE role='superadmin'"
                ).fetchone()[0],
                1,
            )
            conn.close()
            self.assertNotIn(key, result.output)


class BootstrapTests(unittest.TestCase):
    def test_fresh_bootstrap_and_initial_mfa_enrollment(self):
        with tempfile.TemporaryDirectory() as work:
            old = app.config["DATABASE"]
            app.config["DATABASE"] = work + "/fresh.sqlite3"
            try:
                with app.app_context():
                    init_db()
                with patch.dict(os.environ, {"ALLOW_SUPERADMIN_BOOTSTRAP": "1"}):
                    result = app.test_cli_runner().invoke(
                        args=[
                            "bootstrap-superadmin",
                            "--email",
                            "owner@example.test",
                            "--name",
                            "Owner",
                        ],
                        input="a-private-initial-passphrase\na-private-initial-passphrase\n",
                    )
                self.assertEqual(result.exit_code, 0, result.output)
                self.assertNotIn("a-private-initial-passphrase", result.output)
                with app.app_context():
                    user = db().execute("SELECT * FROM users").fetchone()
                    self.assertEqual(user["role"], "superadmin")
                    self.assertIsNone(user["totp_secret"])
                    self.assertTrue(user["password"].startswith("$argon2id$"))
            finally:
                app.config["DATABASE"] = old


class ConfigurationTests(unittest.TestCase):
    def test_key_generation_is_private_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "private.env"
            command = [
                sys.executable,
                "tools/generate_keys.py",
                "--output",
                str(output),
                "--data-dir",
                work + "/data",
            ]
            result = subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            original = output.read_text()
            self.assertIn("COOKIE_SECURE=1", original)
            self.assertIn("MFA_ENCRYPTION_KEY=", original)
            self.assertNotIn(original, result.stdout)
            result = subprocess.run(
                command, capture_output=True, text=True, check=False
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(output.read_text(), original)

    def test_production_rejects_missing_configuration(self):
        with tempfile.TemporaryDirectory() as work:
            environment = dict(os.environ)
            for key in ["SECRET_KEY", "MFA_ENCRYPTION_KEY", "COOKIE_SECURE"]:
                environment.pop(key, None)
            environment.update(CALY_ENV="production", CALY_DATA_DIR=work)
            result = subprocess.run(
                [sys.executable, "-c", "import app"],
                env=environment,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Production: configurer", result.stderr)


class MigrationTests(unittest.TestCase):
    def test_legacy_data_and_foreign_keys_preserved(self):
        with tempfile.TemporaryDirectory() as work:
            old = app.config["DATABASE"]
            app.config["DATABASE"] = work + "/legacy.sqlite3"
            try:
                with app.app_context():
                    db().executescript(
                        "CREATE TABLE users(id INTEGER PRIMARY KEY,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('client','admin')),active INTEGER NOT NULL DEFAULT 1); INSERT INTO users VALUES(1,'Legacy','legacy@example.test','legacyhash','client',1); CREATE TABLE tickets(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id),subject TEXT,service TEXT,status TEXT,created TEXT); INSERT INTO tickets VALUES(1,1,'Historique','svc-web-1','Nouvelle','2026-01-01');"
                    )
                    db().commit()
                    init_db()
                    init_db()
                    self.assertEqual(
                        db().execute("SELECT name FROM users WHERE id=1").fetchone()[0],
                        "Legacy",
                    )
                    self.assertEqual(
                        db()
                        .execute("SELECT user_id FROM tickets WHERE id=1")
                        .fetchone()[0],
                        1,
                    )
                    self.assertEqual(
                        db().execute("PRAGMA foreign_key_check").fetchall(), []
                    )
            finally:
                app.config["DATABASE"] = old
