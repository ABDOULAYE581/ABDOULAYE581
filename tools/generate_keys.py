"""Create a private production environment file, without printing its secrets."""

import argparse
import os
import secrets
import shlex
from pathlib import Path

from cryptography.fernet import Fernet

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--data-dir", type=Path, required=True)
args = parser.parse_args()
values = {
    "CALY_ENV": "production",
    "SECRET_KEY": secrets.token_hex(48),
    "MFA_ENCRYPTION_KEY": Fernet.generate_key().decode(),
    "BACKUP_ENCRYPTION_KEY": Fernet.generate_key().decode(),
    "COOKIE_SECURE": "1",
    "CALY_DATA_DIR": str(args.data_dir.resolve()),
}
try:
    fd = os.open(args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
except FileExistsError:
    parser.error("Le fichier existe déjà. Aucun secret existant ne sera écrasé.")
with os.fdopen(fd, "w") as file:
    file.write(
        "\n".join(key + "=" + shlex.quote(value) for key, value in values.items())
        + "\n"
    )
print(
    "Configuration privée créée. Aucun secret affiché. Conservez une copie chiffrée hors du serveur."
)
