from psycopg2.errors import UniqueViolation
from werkzeug.security import check_password_hash, generate_password_hash

from servicos.database.conector import conectar
from util import VINCULO_PERFIL, ErroNegocio

SQL_USUARIO_PERFIS = """
    SELECT u.cpf, u.nome, u.email, u.senha, u.data_nasc,
           (c.cpf IS NOT NULL) AS is_cliente,
           p.nome_produtora,
           f.tipo_vinculo
    FROM usuario u
    LEFT JOIN cliente     c ON c.cpf = u.cpf
    LEFT JOIN produtor    p ON p.cpf = u.cpf
    LEFT JOIN funcionario f ON f.cpf = u.cpf
"""


def montar_perfis(row):
    perfis = []
    if row["is_cliente"]:
        perfis.append("cliente")
    if row["nome_produtora"]:
        perfis.append("produtor")
    if row["tipo_vinculo"]:
        perfis.append(VINCULO_PERFIL[row["tipo_vinculo"]])
    return perfis


def resumo_usuario(row):
    return {
        "cpf": row["cpf"],
        "nome": row["nome"],
        "email": row["email"],
        "perfis": montar_perfis(row),
        "nome_produtora": row["nome_produtora"],
        "tipo_vinculo": row["tipo_vinculo"],
    }


class authDB:
    def login(self, email, senha):
        with conectar() as db:
            row = db.fetch_one(SQL_USUARIO_PERFIS + " WHERE lower(u.email) = lower(%s)", (email,))
        if not row or not check_password_hash(row["senha"], senha):
            return None
        return resumo_usuario(row)

    def get_usuario(self, cpf):
        with conectar() as db:
            row = db.fetch_one(SQL_USUARIO_PERFIS + " WHERE u.cpf = %s", (cpf,))
        return resumo_usuario(row) if row else None

    def criar_usuario(self, cpf, nome, data_nasc, email, senha, perfis, nome_produtora=None, tipo_vinculo=None):
        """Cria o usuário e suas especializações em uma única transação."""
        try:
            with conectar() as db:
                db.execute(
                    "INSERT INTO usuario (cpf, nome, data_nasc, email, senha) VALUES (%s, %s, %s, %s, %s)",
                    (cpf, nome, data_nasc, email, generate_password_hash(senha)),
                )
                if "cliente" in perfis:
                    db.execute("INSERT INTO cliente (cpf) VALUES (%s)", (cpf,))
                if "produtor" in perfis:
                    db.execute("INSERT INTO produtor (cpf, nome_produtora) VALUES (%s, %s)", (cpf, nome_produtora))
                if tipo_vinculo:
                    db.execute("INSERT INTO funcionario (cpf, tipo_vinculo) VALUES (%s, %s)", (cpf, tipo_vinculo))
        except UniqueViolation:
            raise ErroNegocio("CPF ou e-mail já cadastrado.", 409)
        return self.get_usuario(cpf)
