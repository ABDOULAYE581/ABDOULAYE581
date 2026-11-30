"""Explicitly isolated disposable demo. Never use these accounts with real data."""

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-demo", action="store_true", required=True)
    parser.add_argument("--port", type=int, default=8081)
    arguments = parser.parse_args()
    if os.environ.get("CALY_ENV", "").lower() == "production":
        parser.error("La démo ne peut pas être lancée en production.")
    # Never inherit the real data directory, session key or MFA encryption key.
    os.environ["CALY_DATA_DIR"] = str(ROOT / "instance" / "demo")
    for key in ("SECRET_KEY", "MFA_ENCRYPTION_KEY", "BACKUP_ENCRYPTION_KEY"):
        os.environ.pop(key, None)
    sys.path.insert(0, str(ROOT))
    from waitress import serve

    import security
    from app import app, db, init_db

    app.config.update(
        SESSION_COOKIE_NAME="__Host-call_demo_preview_session"
        if app.config.get("EMBEDDED_PREVIEW")
        else "call_demo_session",
        DEMO_MODE=True,
    )
    with app.app_context():
        init_db()
        for name, email, role in (
            ("SUPER ADMIN Démo", "superadmin@example.test", "superadmin"),
            ("ADMIN Démo", "admin@example.test", "admin"),
        ):
            # Deliberate weak-password fixture confined to this disposable database.
            # The real registration / staff / bootstrap validators stay unchanged.
            db().execute(
                "INSERT OR IGNORE INTO users(name,email,password,role,permissions) VALUES(?,?,?,?,?)",
                (
                    name,
                    email,
                    security.hash_password("demo"),
                    role,
                    json.dumps(list(security.PERMISSIONS) if role == "admin" else []),
                ),
            )
        db().commit()

    @app.after_request
    def demo_banner(response):
        if response.mimetype == "text/html" and response.status_code != 304:
            response.direct_passthrough = False
            html = response.get_data(as_text=True)
            notice = (
                '<aside class="demo-notice" role="note"><strong>DÉMONSTRATION</strong>'
                " · Données fictives uniquement. Comptes publics : ne saisissez aucune donnée personnelle."
                " La 2FA reste obligatoire pour le personnel.</aside>"
            )
            response.set_data(
                re.sub(
                    r"(</body\s*>)", lambda match: notice + match[1], html, count=1
                )
            )
            response.headers["Cache-Control"] = "no-store"
            response.headers.pop("ETag", None)
        return response

    print(
        "Démo isolée démarrée : données fictives uniquement, 2FA obligatoire.",
        flush=True,
    )
    serve(app, host="0.0.0.0", port=arguments.port)


if __name__ == "__main__":
    main()
