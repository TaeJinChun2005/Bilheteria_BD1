from psycopg2.errors import UniqueViolation

from servicos.cancelamentoDB import cancelar_ingresso
from servicos.database.conector import conectar
from servicos.regras import bloquear_evento
from util import ErroNegocio


class produtorDB:
    def _verificar_dono(self, db, id_evento, cpf_produtor):
        ev = bloquear_evento(db, id_evento)
        if ev["cpf_produtor"] != cpf_produtor:
            raise ErroNegocio("Você não é o produtor responsável por este evento.", 403)
        return ev

    def meus_eventos(self, cpf_produtor):
        with conectar() as db:
            return db.fetch_all(
                """SELECT e.*,s.status,s.ingressos_emitidos,
                (s.status='Ativo' AND s.inicio>CURRENT_TIMESTAMP) AS vendas_abertas,
                COALESCE((SELECT SUM(f.repasse_liquido) FROM vw_ingresso_financeiro f
                          WHERE f.id_evento=e.id_evento),0) AS receita_liquida
                FROM evento e JOIN vw_evento_status s USING(id_evento)
                WHERE e.cpf_produtor=%s ORDER BY s.inicio DESC""",
                (cpf_produtor,),
            )

    def criar_evento(self, cpf_produtor, dados, lotes):
        if not lotes:
            raise ErroNegocio("Informe pelo menos um lote.")
        with conectar() as db:
            if not db.fetch_one(
                "SELECT 1 FROM pg_timezone_names WHERE name=%s", (dados["fuso_horario"],)
            ):
                raise ErroNegocio("Fuso horário inválido.")
            ev = db.fetch_one(
                """INSERT INTO evento
                (titulo,categoria,data_evento,data_fim,horario_ini,horario_fim,fuso_horario,
                 endereco,estabelecimento,cep,rua,numero,bairro,cidade,estado,capacidade,cpf_produtor)
                VALUES (%(titulo)s,%(categoria)s,%(data_evento)s,%(data_fim)s,%(horario_ini)s,
                 %(horario_fim)s,%(fuso_horario)s,%(endereco)s,%(estabelecimento)s,%(cep)s,%(rua)s,
                 %(numero)s,%(bairro)s,%(cidade)s,%(estado)s,%(capacidade)s,%(cpf_produtor)s)
                RETURNING id_evento""",
                {**dados, "cpf_produtor": cpf_produtor},
            )
            evento = bloquear_evento(db, ev["id_evento"])
            if not evento["antes_do_evento"]:
                raise ErroNegocio("O evento deve começar no futuro.")
            for lote in lotes:
                self._inserir_lote(db, ev["id_evento"], **lote)
            return {**ev, "mensagem": "Evento criado com sucesso."}

    def _inserir_lote(self, db, id_evento, categoria, id_fase, preco, qtd_total):
        try:
            return db.fetch_one(
                """INSERT INTO lote (id_evento,categoria,id_fase,preco,qtd_total)
                VALUES (%s,%s,%s,%s,%s) RETURNING id_lote""",
                (id_evento, categoria, id_fase, preco, qtd_total),
            )
        except UniqueViolation:
            raise ErroNegocio("Essa fase já existe para a categoria.", 409)

    def adicionar_lote(self, cpf_produtor, id_evento, categoria, id_fase, preco, qtd_total):
        with conectar() as db:
            ev = self._verificar_dono(db, id_evento, cpf_produtor)
            if ev["status"] != "Ativo" or not ev["antes_do_evento"]:
                raise ErroNegocio("Os lotes só podem ser criados antes do início do evento.", 409)
            return {
                **self._inserir_lote(db, id_evento, categoria, id_fase, preco, qtd_total),
                "mensagem": "Lote adicionado.",
            }

    def cancelar_evento(self, cpf_produtor, id_evento, motivo):
        with conectar() as db:
            ev = self._verificar_dono(db, id_evento, cpf_produtor)
            if ev["status"] != "Ativo" or not ev["antes_do_evento"]:
                raise ErroNegocio("O evento só pode ser cancelado antes de começar.", 409)
            ativos = db.fetch_all(
                """SELECT i.id_ingresso FROM ingresso i JOIN lote l USING(id_lote)
                WHERE l.id_evento=%s AND i.status IN ('Ativo','Transferido')
                ORDER BY i.id_ingresso FOR UPDATE OF i""",
                (id_evento,),
            )
            total = sum(
                cancelar_ingresso(db, r["id_ingresso"], "Organização", motivo) for r in ativos
            )
            db.execute(
                "UPDATE evento SET cancelado_em=CURRENT_TIMESTAMP WHERE id_evento=%s", (id_evento,)
            )
            db.execute("UPDATE lote SET status='Cancelado' WHERE id_evento=%s", (id_evento,))
            db.execute(
                "UPDATE trabalha_em SET situacao='Cancelado' WHERE id_evento=%s AND situacao='Escalado'",
                (id_evento,),
            )
            return {
                "mensagem": "Evento cancelado e reembolsos processados (simulação).",
                "ingressos_cancelados": len(ativos),
                "valor_reembolsado": total,
            }

    def listar_equipe(self, cpf_produtor, id_evento):
        with conectar() as db:
            ev = self._verificar_dono(db, id_evento, cpf_produtor)
            alocados = db.fetch_all(
                """SELECT t.*,u.nome,u.email,f.tipo_vinculo,s.nome AS supervisor
                FROM trabalha_em t JOIN usuario u ON u.cpf=t.cpf_funcionario
                JOIN funcionario f ON f.cpf=u.cpf LEFT JOIN usuario s ON s.cpf=t.cpf_supervisor
                WHERE t.id_evento=%s ORDER BY u.nome""",
                (id_evento,),
            )
            disponiveis = db.fetch_all(
                """SELECT f.cpf,u.nome,u.email,f.tipo_vinculo FROM funcionario f
                JOIN usuario u USING(cpf) WHERE NOT EXISTS (SELECT FROM trabalha_em t
                    WHERE t.cpf_funcionario=f.cpf AND t.id_evento=%s AND t.situacao<>'Cancelado')
                ORDER BY u.nome""",
                (id_evento,),
            )
            return {"alocados": alocados, "disponiveis": disponiveis, "status_evento": ev["status"]}

    def alocar_membro(
        self, cpf_produtor, id_evento, cpf_funcionario, turno, cargo, salario, cpf_supervisor=None
    ):
        with conectar() as db:
            ev = self._verificar_dono(db, id_evento, cpf_produtor)
            if ev["status"] != "Ativo":
                raise ErroNegocio("Não é possível alocar equipe neste evento.", 409)
            func = db.fetch_one(
                "SELECT tipo_vinculo FROM funcionario WHERE cpf=%s", (cpf_funcionario,)
            )
            if not func:
                raise ErroNegocio("Colaborador não cadastrado.", 404)
            supervisor = cpf_supervisor or cpf_produtor
            if supervisor == cpf_funcionario:
                raise ErroNegocio("O supervisor deve ser outra pessoa.")
            if supervisor != cpf_produtor and not db.fetch_one(
                """SELECT 1 FROM trabalha_em
                WHERE cpf_funcionario=%s AND id_evento=%s AND situacao='Escalado' """,
                (supervisor, id_evento),
            ):
                raise ErroNegocio("O supervisor precisa ser o produtor ou um membro da equipe.")
            if func["tipo_vinculo"] != "Voluntário" and salario is None:
                raise ErroNegocio("Informe a remuneração do colaborador.")
            salario = None if func["tipo_vinculo"] == "Voluntário" else salario
            n = db.execute(
                """INSERT INTO trabalha_em
                (cpf_funcionario,id_evento,turno,cargo,salario,cpf_supervisor)
                VALUES (%s,%s,%s,%s,%s,%s)
                ON CONFLICT (cpf_funcionario,id_evento) DO UPDATE SET turno=EXCLUDED.turno,
                    cargo=EXCLUDED.cargo,salario=EXCLUDED.salario,cpf_supervisor=EXCLUDED.cpf_supervisor,
                    situacao='Escalado',nota=NULL WHERE trabalha_em.situacao='Cancelado' """,
                (cpf_funcionario, id_evento, turno, cargo, salario, supervisor),
            )
            if not n:
                raise ErroNegocio("Colaborador já alocado.", 409)
            return {"mensagem": "Colaborador alocado ao evento."}

    def avaliar_membro(self, cpf_produtor, id_evento, cpf_funcionario, nota):
        with conectar() as db:
            ev = self._verificar_dono(db, id_evento, cpf_produtor)
            if ev["status"] != "Encerrado":
                raise ErroNegocio("Confirme a participação e avalie após o término do evento.", 409)
            n = db.execute(
                """UPDATE trabalha_em SET nota=%s,situacao='Concluído'
                WHERE cpf_funcionario=%s AND id_evento=%s AND situacao<>'Cancelado' """,
                (nota, cpf_funcionario, id_evento),
            )
            if not n:
                raise ErroNegocio("Alocação não encontrada.", 404)
            return {"mensagem": "Participação confirmada e nota registrada."}

    def remover_membro(self, cpf_produtor, id_evento, cpf_funcionario):
        with conectar() as db:
            ev = self._verificar_dono(db, id_evento, cpf_produtor)
            if ev["status"] != "Ativo":
                raise ErroNegocio("As atuações de eventos encerrados são preservadas.", 409)
            if db.fetch_one(
                """SELECT 1 FROM trabalha_em WHERE id_evento=%s
                AND cpf_supervisor=%s AND situacao='Escalado' """,
                (id_evento, cpf_funcionario),
            ):
                raise ErroNegocio("Este colaborador supervisiona outra pessoa na escala.", 409)
            n = db.execute(
                """UPDATE trabalha_em SET situacao='Cancelado'
                WHERE cpf_funcionario=%s AND id_evento=%s AND situacao='Escalado'""",
                (cpf_funcionario, id_evento),
            )
            if not n:
                raise ErroNegocio("Alocação ativa não encontrada.", 404)
            return {"mensagem": "Escala cancelada. O histórico foi preservado."}

    def faturamento(self, cpf_produtor, data_ini, data_fim, id_evento=None):
        params = (cpf_produtor, data_ini, data_fim, id_evento, id_evento)
        filtro = """ WHERE f.cpf_produtor=%s AND f.data_horario::date BETWEEN %s AND %s
            AND (%s IS NULL OR f.id_evento=%s) """
        totais = """COUNT(*) FILTER (WHERE f.status<>'Cancelado') AS qtd_vendida,
            COUNT(*) FILTER (WHERE f.status='Cancelado') AS qtd_cancelada,
            COALESCE(SUM(f.repasse_liquido),0) AS receita_liquida,
            COALESCE(SUM(f.taxa_retida),0) AS taxas_plataforma,
            COALESCE(SUM(f.reembolso_ingresso+f.reembolso_taxa),0) AS total_reembolsos"""
        with conectar() as db:
            resumo = db.fetch_one(
                "SELECT COUNT(DISTINCT f.id_evento) AS total_eventos,"
                + totais
                + " FROM vw_ingresso_financeiro f "
                + filtro,
                params,
            )
            categorias = db.fetch_all(
                "SELECT f.categoria,"
                + totais
                + " FROM vw_ingresso_financeiro f "
                + filtro
                + " GROUP BY f.categoria ORDER BY receita_liquida DESC",
                params,
            )
            eventos = db.fetch_all(
                "SELECT e.id_evento,e.titulo,e.data_evento,s.status,"
                + totais
                + """ FROM vw_ingresso_financeiro f JOIN evento e USING(id_evento)
                    JOIN vw_evento_status s USING(id_evento) """
                + filtro
                + " GROUP BY e.id_evento,s.status ORDER BY e.data_evento DESC",
                params,
            )
            return {"resumo": resumo, "por_categoria": categorias, "por_evento": eventos}
