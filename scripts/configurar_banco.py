"""Configura o PostgreSQL local do Ubuntu sem apagar uma base existente."""

import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

import psycopg2
from psycopg2.extensions import adapt

ROOT = Path(__file__).resolve().parents[1]


def main():
    env_file = ROOT / ".env"
    if not env_file.exists():
        fd = os.open(env_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(
                "DB_NAME=Ingressos\nDB_USER=bilheteria\n"
                f"DB_PASSWORD={secrets.token_hex(16)}\n"
                "DB_HOST=127.0.0.1\nDB_PORT=5432\n"
                f"SECRET_KEY={secrets.token_hex(32)}\nFLASK_DEBUG=0\n"
            )
        print("Configuração e senhas geradas em .env (arquivo privado).", flush=True)

    sys.path.insert(0, str(ROOT / "backend"))
    from servicos.database.conector import DB_CONFIG

    cfg = DB_CONFIG
    if cfg["host"] not in ("127.0.0.1", "localhost"):
        raise RuntimeError("Este assistente configura apenas o PostgreSQL local.")

    # Se a conexão já funciona, não é necessário solicitar sudo novamente.
    try:
        conn = psycopg2.connect(**cfg, connect_timeout=5)
    except psycopg2.OperationalError:
        print("Autorize com a senha de login do Ubuntu; ela não aparece ao digitar.", flush=True)
        subprocess.run(["sudo", "-v"], check=True)
        literal = lambda value: adapt(str(value)).getquoted().decode("utf-8")
        user, password, database = map(literal, (cfg["user"], cfg["password"], cfg["dbname"]))
        # Não troca senhas nem donos de objetos que já existam.
        sql = rf"""
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', {user}, {password})
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = {user})
\gexec
SELECT format('CREATE DATABASE %I OWNER %I', {database}, {user})
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = {database})
\gexec
"""
        subprocess.run(
            [
                "sudo",
                "-u",
                "postgres",
                "psql",
                "-X",
                "-w",
                "-v",
                "ON_ERROR_STOP=1",
                "-h",
                "/var/run/postgresql",
                "-p",
                str(cfg["port"]),
                "-d",
                "postgres",
            ],
            input=sql,
            text=True,
            check=True,
            cwd="/tmp",
        )
        conn = psycopg2.connect(**cfg, connect_timeout=5)

    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT EXISTS (SELECT FROM pg_namespace WHERE nspname = 'ingressos')")
                if cur.fetchone()[0]:
                    print("Schema ingressos já existe: dados preservados.")
                else:
                    cur.execute((ROOT / "banco" / "script.sql").read_text(encoding="utf-8"))
                    print("Tabelas, views, trigger e dados de demonstração importados.")
                cur.execute("SELECT count(*) FROM ingressos.usuario")
                print(f"Conexão validada: {cur.fetchone()[0]} usuários no banco.")
    finally:
        conn.close()

    sys.path.insert(0, str(ROOT / "banco"))
    from migrar import migrar

    migrar()

    servers = {
        "Servers": {
            "1": {
                "Name": "Bilheteria BD1",
                "Group": "Servers",
                "Host": cfg["host"],
                "Port": int(cfg["port"]),
                "MaintenanceDB": cfg["dbname"],
                "Username": cfg["user"],
                "SSLMode": "prefer",
            }
        }
    }
    (ROOT / "banco" / "pgadmin-servidor.json").write_text(
        json.dumps(servers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("Pronto! Execute: bash scripts/iniciar.sh")
    print("No pgAdmin, importe banco/pgadmin-servidor.json e use a senha DB_PASSWORD do .env.")


if __name__ == "__main__":
    try:
        main()
    except (psycopg2.Error, subprocess.CalledProcessError, OSError, RuntimeError) as exc:
        print(f"Não foi possível concluir: {exc}", file=sys.stderr)
        print(
            "Verifique o serviço PostgreSQL e os dados do .env. Nenhum schema existente é apagado.",
            file=sys.stderr,
        )
        sys.exit(1)
