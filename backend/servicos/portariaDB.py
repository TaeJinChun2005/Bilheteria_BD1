from servicos.database.conector import conectar
from servicos.regras import bloquear_ingresso, verificar_equipe
from util import ErroNegocio


class portariaDB:
    def minhas_escalas(self, cpf):
        with conectar() as db:
            return db.fetch_all(
                """SELECT t.id_evento,t.turno,t.cargo,t.salario,t.nota,t.situacao,
                f.tipo_vinculo,e.titulo,e.categoria,e.data_evento,e.data_fim,e.horario_ini,e.horario_fim,e.endereco,
                s.status AS status_evento,pr.nome_produtora,u.nome AS supervisor,
                t.situacao='Escalado' AND s.status='Ativo' AND CURRENT_TIMESTAMP>=s.inicio
                    AND CURRENT_TIMESTAMP<s.fim AS pode_validar
                FROM trabalha_em t JOIN funcionario f ON f.cpf=t.cpf_funcionario
                JOIN evento e USING(id_evento)
                JOIN vw_evento_status s USING(id_evento) JOIN produtor pr ON pr.cpf=e.cpf_produtor
                LEFT JOIN usuario u ON u.cpf=t.cpf_supervisor
                WHERE t.cpf_funcionario=%s ORDER BY e.data_evento DESC""",
                (cpf,),
            )

    def ultimas_validacoes(self, cpf, id_evento=None):
        with conectar() as db:
            if id_evento:
                verificar_equipe(db, cpf, id_evento, historico=True)
            return db.fetch_all(
                """SELECT i.id_ingresso,i.cod_validacao,i.data_hora_validacao,
                l.categoria,l.id_fase,e.id_evento,e.titulo,u.nome AS titular
                FROM ingresso i JOIN vw_ingresso_titular v USING(id_ingresso)
                JOIN usuario u ON u.cpf=v.cpf_titular JOIN lote l ON l.id_lote=i.id_lote
                JOIN evento e USING(id_evento)
                JOIN trabalha_em t ON t.id_evento=e.id_evento AND t.cpf_funcionario=%s
                WHERE i.status='Utilizado' AND t.situacao IN ('Escalado','Concluído')
                  AND (%s IS NULL OR e.id_evento=%s)
                ORDER BY i.data_hora_validacao DESC LIMIT 20""",
                (cpf, id_evento, id_evento),
            )

    def validar_ingresso(self, cpf, codigo, id_evento):
        with conectar() as db:
            verificar_equipe(db, cpf, id_evento)
            row = db.fetch_one(
                """SELECT i.id_ingresso FROM ingresso i JOIN lote l USING(id_lote)
                WHERE i.cod_validacao=%s AND l.id_evento=%s""",
                (codigo.strip().upper(), id_evento),
            )
            if not row:
                raise ErroNegocio("Código não encontrado neste evento.", 404)
            evento = bloquear_ingresso(db, row["id_ingresso"])
            verificar_equipe(db, cpf, id_evento)
            if evento["status"] != "Ativo" or not evento["em_andamento"]:
                raise ErroNegocio("A entrada só pode ser validada durante o evento.", 409)
            ing = db.fetch_one(
                """SELECT v.*,u.nome AS titular,l.categoria,l.id_fase
                FROM vw_ingresso_titular v JOIN usuario u ON u.cpf=v.cpf_titular
                JOIN lote l USING(id_lote) WHERE v.id_ingresso=%s""",
                (row["id_ingresso"],),
            )
            if ing["cod_validacao"] != codigo.strip().upper():
                raise ErroNegocio("Este código foi substituído por uma transferência.", 409)
            if ing["status"] not in ("Ativo", "Transferido"):
                raise ErroNegocio(f"Ingresso {ing['status'].lower()}.", 409)
            atualizado = db.fetch_one(
                """UPDATE ingresso SET status='Utilizado',
                data_hora_validacao=CURRENT_TIMESTAMP WHERE id_ingresso=%s
                RETURNING data_hora_validacao""",
                (ing["id_ingresso"],),
            )
            return {
                "mensagem": f"Entrada liberada para {ing['titular']}.",
                "ingresso": {
                    "id_ingresso": ing["id_ingresso"],
                    "cod_validacao": ing["cod_validacao"],
                    "titular": ing["titular"],
                    "categoria": ing["categoria"],
                    "id_fase": ing["id_fase"],
                    "evento": evento["titulo"],
                    **atualizado,
                },
            }
