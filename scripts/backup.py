"""Salva uma cópia do banco antes de atualizar a estrutura."""

from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from servicos.database.conector import DB_CONFIG


def backup():
    pasta = ROOT / ".backups"
    pasta.mkdir(mode=0o700, exist_ok=True)
    destino = pasta / f"ingressos-{datetime.now():%Y%m%d-%H%M%S-%f}.dump"
    ambiente = {**os.environ, "PGPASSWORD": DB_CONFIG["password"]}
    comando = [
        "pg_dump",
        "--format=custom",
        "--no-owner",
        "--no-acl",
        "--host",
        DB_CONFIG["host"],
        "--port",
        str(DB_CONFIG["port"]),
        "--username",
        DB_CONFIG["user"],
        "--dbname",
        DB_CONFIG["dbname"],
    ]
    with destino.open("xb") as arquivo:
        destino.chmod(0o600)
        subprocess.run(comando, env=ambiente, stdout=arquivo, check=True)
    print(f"Backup salvo: {destino}")


if __name__ == "__main__":
    backup()
