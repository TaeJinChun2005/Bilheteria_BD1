"""Concessão de perfis pelo responsável que administra o banco local."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from servicos.database.conector import conectar

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("email")
grupo = parser.add_mutually_exclusive_group(required=True)
grupo.add_argument("--produtora", help="Nome da produtora")
grupo.add_argument("--vinculo", choices=["Funcionário", "Voluntário", "Promotor"])
args = parser.parse_args()
with conectar() as db:
    usuario = db.fetch_one("SELECT cpf FROM usuario WHERE lower(email)=lower(%s)", (args.email,))
    if not usuario:
        parser.error("Cadastre primeiro a conta pelo site.")
    if args.produtora:
        if not 1 <= len(args.produtora.strip()) <= 100:
            parser.error("O nome da produtora deve ter entre 1 e 100 caracteres.")
        db.execute(
            """INSERT INTO produtor (cpf,nome_produtora) VALUES (%s,%s)
            ON CONFLICT (cpf) DO UPDATE SET nome_produtora=EXCLUDED.nome_produtora""",
            (usuario["cpf"], args.produtora.strip()),
        )
    else:
        db.execute(
            """INSERT INTO funcionario (cpf,tipo_vinculo) VALUES (%s,%s)
            ON CONFLICT (cpf) DO UPDATE SET tipo_vinculo=EXCLUDED.tipo_vinculo""",
            (usuario["cpf"], args.vinculo),
        )
print("Perfil atualizado. O produtor ainda precisa alocar a equipe ao evento.")
