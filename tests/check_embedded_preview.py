"""Local HTTPS proxy for the optional Chromium iframe regression test. No real credentials."""

import datetime
import http.client
import http.server
import ssl
import subprocess
import tempfile
import threading
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


class Proxy(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.forward()

    def do_POST(self):
        self.forward()

    def forward(self):
        if self.headers.get("Host", "").startswith("review.arena.ai"):
            body = b'<iframe title="Demo" src="https://app.arena.site/connexion" width="1200" height="900"></iframe>'
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        connection = http.client.HTTPConnection("127.0.0.1", 8081, timeout=15)
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        connection.request(
            self.command, self.path, body=body, headers=dict(self.headers)
        )
        result = connection.getresponse()
        payload = result.read()
        self.send_response(result.status)
        for key, value in result.getheaders():
            if key.lower() not in [
                "connection",
                "transfer-encoding",
                "server",
                "date",
                "content-length",
            ]:
                self.send_header(key, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        connection.close()


with tempfile.TemporaryDirectory() as work:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "QA only")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=1))
        .not_valid_after(now + datetime.timedelta(hours=1))
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.DNSName("review.arena.ai"), x509.DNSName("app.arena.site")]
            ),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    certpath = Path(work) / "cert.pem"
    keypath = Path(work) / "key.pem"
    certpath.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    keypath.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    server = http.server.ThreadingHTTPServer(("0.0.0.0", 8443), Proxy)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(certpath, keypath)
    server.socket = tls.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        result = subprocess.run(
            ["node", "tests/browser/embedded-session.cjs"], timeout=50, check=False
        )
    finally:
        server.shutdown()
        server.server_close()
    raise SystemExit(result.returncode)
