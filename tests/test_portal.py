import tempfile
import time
import unittest

import pyotp
from werkzeug.security import generate_password_hash

import security
from app import app, db, init_db


class PortalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        app.config.update(
            TESTING=True,
            DATABASE=self.tmp.name + "/test.sqlite3",
            SECRET_KEY="test-only",
        )
        self.client = app.test_client()
        with app.app_context():
            init_db()
            for email, role in [
                ("admin@example.test", "admin"),
                ("one@example.test", "client"),
                ("two@example.test", "client"),
            ]:
                db().execute(
                    "INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                    (role, email, generate_password_hash("long-test-password"), role),
                )
            db().execute(
                "UPDATE users SET permissions=?,totp_secret=? WHERE role='admin'",
                (
                    '["tickets.manage","users.manage","content.manage","services.manage","audit.view"]',
                    security.encrypt_secret("JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"),
                ),
            )
            db().commit()

    def tearDown(self):
        self.tmp.cleanup()

    def csrf(self):
        with self.client.session_transaction() as s:
            return s["csrf"]

    def login(self, email):
        self.client.get("/connexion")
        result = self.client.post(
            "/connexion",
            data={
                "csrf": self.csrf(),
                "email": email,
                "password": "long-test-password",
            },
        )
        if result.status_code == 302 and "/connexion/verification" in result.location:
            return self.post(
                "/connexion/verification",
                code=pyotp.TOTP("JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP").now(),
            )
        return result

    def post(self, path, **kw):
        return self.client.post(path, data={"csrf": self.csrf(), **kw})

    def test_workflow_and_access(self):
        self.assertEqual(self.client.get("/admin").status_code, 302)
        self.assertEqual(self.login("one@example.test").status_code, 302)
        self.assertEqual(self.client.get("/admin").status_code, 403)
        self.assertEqual(self.client.post("/espace", data={}).status_code, 400)
        r = self.post(
            "/espace",
            subject="Mon projet",
            service="svc-web-1",
            body="<script>alert(1)</script>",
        )
        self.assertEqual(r.status_code, 302)
        path = r.location
        self.assertIn("&lt;script&gt;", self.client.get(path).text)
        self.assertEqual(self.client.get("/espace").status_code, 200)
        self.post("/deconnexion")
        self.login("two@example.test")
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.post(path, body="intrusion").status_code, 403)
        self.post("/deconnexion")
        self.login("admin@example.test")
        self.assertEqual(self.client.get("/admin").status_code, 200)
        self.post(path, action="status", status="En cours")
        self.post(path, body="Bonjour, nous vous accompagnons.")
        self.post(
            "/admin",
            action="service",
            id="svc-web-1",
            title="Nouveau titre",
            description="Description modifiée",
            price="Sur devis",
        )
        self.post(
            "/admin",
            action="settings",
            headline="Nouveau titre accueil",
            intro="Présentation",
            phone="+22370000000",
        )
        self.assertEqual(
            self.client.get("/api/site").json["settings"]["phone"], "+22370000000"
        )
        self.post("/admin", action="user", id="2")
        self.post("/deconnexion")
        self.login("one@example.test")
        self.assertEqual(self.client.get(path).status_code, 302)

    def test_registration_cannot_set_role(self):
        self.client.get("/inscription")
        self.post(
            "/inscription",
            name="Nouveau",
            email="new@example.test",
            password="long-test-password",
            role="admin",
        )
        with app.app_context():
            self.assertEqual(
                db()
                .execute("SELECT role FROM users WHERE email=?", ("new@example.test",))
                .fetchone()["role"],
                "client",
            )

    def test_bad_status_and_rate_limit(self):
        self.login("admin@example.test")
        r = self.post(
            "/espace", subject="Test", service="svc-web-1", body="Besoin test"
        )
        self.assertEqual(
            self.post(r.location, action="status", status="Invalide").status_code, 400
        )
        self.post("/deconnexion")
        self.client.get("/connexion")
        for i in range(11):
            r = self.post(
                "/connexion", email="unknown@example.test", password="bad-password"
            )
        self.assertEqual(r.status_code, 429)

    def test_return_to_requested_ticket_after_login(self):
        self.login("one@example.test")
        created = self.post(
            "/espace", subject="Suivi", service="svc-web-1", body="Projet à suivre"
        )
        self.post("/deconnexion")
        self.client.get(created.location)
        result = self.login("one@example.test")
        self.assertEqual(result.location, created.location)

    def test_public_headers_and_privacy(self):
        response = self.client.get("/")
        self.assertIn("script-src 'self'", response.headers["Content-Security-Policy"])
        self.assertNotIn("Set-Cookie", response.headers)
        response.close()
        self.assertEqual(self.client.get("/confidentialite").status_code, 200)
        self.assertIn("no-store", self.client.get("/api/site").headers["Cache-Control"])
        self.assertIn(
            "Cette page est introuvable", self.client.get("/page-inexistante").text
        )

    def test_password_whitespace_is_preserved(self):
        self.client.get("/inscription")
        password = "  long-test-password  "
        self.post(
            "/inscription", name="Test", email="spaces@example.test", password=password
        )
        with app.app_context():
            from security import verify_password as check_password_hash

            stored = (
                db()
                .execute(
                    "SELECT password FROM users WHERE email=?", ("spaces@example.test",)
                )
                .fetchone()["password"]
            )
            self.assertTrue(check_password_hash(stored, password))
            self.assertFalse(check_password_hash(stored, password.strip()))

    def test_invalid_admin_targets(self):
        self.login("admin@example.test")
        self.assertEqual(
            self.post("/admin", action="user", id="99999").status_code, 404
        )
        self.assertEqual(
            self.post(
                "/admin",
                action="service",
                id="unknown",
                title="Titre",
                description="Description",
                price="",
            ).status_code,
            404,
        )

    def test_client_cannot_read_or_write_admin_even_with_fake_role(self):
        self.login("one@example.test")
        with self.client.session_transaction() as session:
            session["role"] = "admin"  # The database role remains authoritative.
        self.assertEqual(self.client.get("/admin").status_code, 403)
        response = self.post(
            "/admin",
            action="settings",
            phone="+22370000000",
            headline="Intrusion",
            intro="Intrusion",
        )
        self.assertEqual(response.status_code, 403)
        self.assertNotEqual(
            self.client.get("/api/site").json["settings"]["headline"], "Intrusion"
        )

    def test_admin_idle_session_expires(self):

        self.login("admin@example.test")
        self.assertEqual(self.client.get("/admin").status_code, 200)
        with app.app_context():
            db().execute(
                "UPDATE auth_sessions SET last_seen=?", (int(time.time()) - 1801,)
            )
            db().commit()
        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/connexion", response.location)
        with self.client.session_transaction() as session:
            self.assertNotIn("uid", session)

    def test_expired_admin_cannot_post_and_absolute_lifetime(self):

        self.login("admin@example.test")
        token = self.csrf()
        with app.app_context():
            db().execute(
                "UPDATE auth_sessions SET created=?", (int(time.time()) - 8 * 3600 - 1,)
            )
            db().commit()
        response = self.client.post(
            "/admin", data={"csrf": token, "action": "user", "id": "2"}
        )
        self.assertEqual(response.status_code, 400)
        with app.app_context():
            self.assertEqual(
                db()
                .execute("SELECT active FROM users WHERE id=2")
                .fetchone()["active"],
                1,
            )

    def test_expired_form_has_safe_recovery_and_accepts_fresh_form(self):
        self.client.get("/connexion")
        expired = self.csrf()
        with self.client.session_transaction() as state:
            state["csrf"] = "a-different-session-token"
        result = self.client.post(
            "/connexion",
            data={
                "csrf": expired,
                "email": "one@example.test",
                "password": "long-test-password",
            },
        )
        self.assertEqual(result.status_code, 400)
        self.assertIn("Rouvrir le formulaire", result.text)
        self.assertIn('href="/connexion"', result.text)
        with self.client.session_transaction() as state:
            self.assertNotIn("auth_token", state)
        self.client.get("/connexion")
        result = self.post(
            "/connexion", email="one@example.test", password="long-test-password"
        )
        self.assertEqual(result.status_code, 302)
        self.assertEqual(self.client.get("/espace").status_code, 200)

    def test_csrf_recovery_never_reposts_or_uses_post_only_endpoint(self):
        self.client.get("/connexion")
        result = self.client.post("/deconnexion", data={"csrf": "invalid"})
        self.assertEqual(result.status_code, 400)
        self.assertIn('href="/connexion"', result.text)
        self.assertNotIn('href="/deconnexion"', result.text)
        self.assertNotIn("invalid", result.text)

    def test_embedded_preview_cookie_flags_and_csrf(self):
        keys = [
            "SESSION_COOKIE_SECURE",
            "SESSION_COOKIE_SAMESITE",
            "SESSION_COOKIE_PARTITIONED",
            "EMBEDDED_PREVIEW",
        ]
        original = {key: app.config.get(key) for key in keys}
        try:
            app.config.update(
                SESSION_COOKIE_SECURE=True,
                SESSION_COOKIE_SAMESITE="None",
                SESSION_COOKIE_PARTITIONED=True,
                EMBEDDED_PREVIEW=True,
            )
            result = self.client.get(
                "/connexion", base_url="https://preview.example.test"
            )
            cookie = result.headers["Set-Cookie"]
            self.assertNotIn("X-Frame-Options", result.headers)
            self.assertIn(
                "frame-ancestors 'self' https://arena.ai",
                result.headers["Content-Security-Policy"],
            )
            for flag in ["Secure", "HttpOnly", "SameSite=None", "Partitioned"]:
                self.assertIn(flag, cookie)
            self.assertEqual(
                self.client.post(
                    "/connexion",
                    base_url="https://preview.example.test",
                    data={"csrf": "wrong"},
                ).status_code,
                400,
            )
        finally:
            app.config.update(original)

    def test_admin_changes_require_csrf(self):
        self.login("admin@example.test")
        self.assertEqual(
            self.client.post("/admin", data={"action": "user", "id": "2"}).status_code,
            400,
        )


if __name__ == "__main__":
    unittest.main()
