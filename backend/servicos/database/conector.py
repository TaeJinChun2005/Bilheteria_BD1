from contextlib import contextmanager
import os

import psycopg2
from psycopg2.extras import RealDictCursor

# Configurações do banco (podem ser sobrescritas por variáveis de ambiente)
DB_CONFIG = {
    "dbname": os.getenv("DB_NAME", "Ingressos"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "postgres"),   # <--- VERIFIQUE SUA SENHA AQUI
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": os.getenv("DB_PORT", "5432"),
}


class DatabaseManager:
    """Abre uma conexão por operação, sempre apontando para o schema INGRESSOS."""

    def __init__(self) -> None:
        self.conn = psycopg2.connect(
            **DB_CONFIG,
            options="-c search_path=ingressos,public -c client_encoding=utf8",
        )
        self.cursor = self.conn.cursor(cursor_factory=RealDictCursor)

    # --- consultas -------------------------------------------------------
    def fetch_all(self, sql: str, params=()) -> list[dict]:
        self.cursor.execute(sql, params)
        return [dict(r) for r in self.cursor.fetchall()]

    def fetch_one(self, sql: str, params=()) -> dict | None:
        self.cursor.execute(sql, params)
        row = self.cursor.fetchone()
        return dict(row) if row else None

    def execute(self, sql: str, params=()) -> int:
        self.cursor.execute(sql, params)
        return self.cursor.rowcount

    # --- transação -------------------------------------------------------
    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()

    def close(self):
        try:
            self.cursor.close()
        finally:
            self.conn.close()


@contextmanager
def conectar():
    """Uso: with conectar() as db: ...  (commit automático; rollback em erro)."""
    db = DatabaseManager()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
