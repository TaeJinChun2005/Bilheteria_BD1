"""Aplica as migrações pendentes em uma única transação."""

from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from servicos.database.conector import conectar


def migrar():
    with conectar() as db:
        schema = db.fetch_one("SELECT current_schema() AS nome")["nome"]
        if schema != os.getenv("DB_SCHEMA", "ingressos"):
            raise RuntimeError("Schema não encontrado. Configure o banco antes de migrar.")
        db.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(current_schema() || ':migracoes', 0))"
        )
        db.execute("""CREATE TABLE IF NOT EXISTS schema_migration (
            versao TEXT PRIMARY KEY, aplicada_em TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        aplicadas = {r["versao"] for r in db.fetch_all("SELECT versao FROM schema_migration")}
        for path in sorted((ROOT / "banco/migracoes").glob("*.sql")):
            if path.name not in aplicadas:
                db.execute(path.read_text(encoding="utf-8"))
                db.execute("INSERT INTO schema_migration (versao) VALUES (%s)", (path.name,))
                print(f"Migração aplicada: {path.name}")


if __name__ == "__main__":
    migrar()
