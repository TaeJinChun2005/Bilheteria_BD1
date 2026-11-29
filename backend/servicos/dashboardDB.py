from servicos.database.conector import conectar


def financeiro(db, cpf, perfil, inicio, fim):
    # A coluna vem do perfil da rota, nunca de um parâmetro enviado pelo navegador.
    coluna = "cpf_produtor" if perfil == "produtor" else "cpf_cliente"
    filtro = f" WHERE {coluna}=%s AND data_horario::date BETWEEN %s AND %s"
    params = (cpf, inicio, fim)
    resumo = db.fetch_one(
        """SELECT COUNT(DISTINCT id_pedido) AS pedidos, COUNT(*) AS ingressos,
        COUNT(*) FILTER (WHERE status='Cancelado') AS cancelados,
        COALESCE(SUM(valor_unitario+taxa),0) AS valor_bruto,
        COALESCE(SUM(reembolso_ingresso+reembolso_taxa),0) AS reembolsos,
        COALESCE(SUM(repasse_liquido),0) AS receita_liquida,
        COALESCE(SUM(taxa_retida),0) AS taxas,
        COALESCE(SUM(repasse_liquido+taxa_retida),0) AS gasto_liquido
        FROM vw_ingresso_financeiro""" + filtro,
        params,
    )
    mensal = db.fetch_all(
        """SELECT date_trunc('month',data_horario)::date AS mes,
        SUM(repasse_liquido) AS receita_liquida,
        SUM(repasse_liquido+taxa_retida) AS gasto_liquido,
        SUM(reembolso_ingresso+reembolso_taxa) AS reembolsos,
        COUNT(*) FILTER (WHERE status<>'Cancelado') AS ingressos
        FROM vw_ingresso_financeiro""" + filtro + " GROUP BY mes ORDER BY mes",
        params,
    )
    categorias = db.fetch_all(
        """SELECT categoria, COUNT(*) FILTER (WHERE status<>'Cancelado') AS ingressos,
        SUM(repasse_liquido+taxa_retida) AS gasto_liquido
        FROM vw_ingresso_financeiro"""
        + filtro
        + " GROUP BY categoria ORDER BY ingressos DESC, categoria",
        params,
    )
    return {"resumo": resumo, "mensal": mensal, "categorias": categorias}


class dashboardDB:
    def cliente(self, cpf, inicio, fim):
        with conectar() as db:
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            dados = financeiro(db, cpf, "cliente", inicio, fim)
            dados["carteira"] = db.fetch_all(
                """SELECT CASE
                    WHEN v.status='Cancelado' OR s.status='Cancelado' THEN 'Cancelados'
                    WHEN v.status='Utilizado' THEN 'Utilizados'
                    WHEN s.fim<=CURRENT_TIMESTAMP THEN 'Expirados'
                    ELSE 'Disponíveis' END AS situacao, COUNT(*) AS quantidade
                FROM vw_ingresso_titular v JOIN lote l USING(id_lote)
                JOIN vw_evento_status s USING(id_evento)
                WHERE v.cpf_titular=%s GROUP BY situacao ORDER BY situacao""",
                (cpf,),
            )
            dados["agenda"] = db.fetch_all(
                """SELECT e.id_evento,e.titulo,e.data_evento,e.horario_ini,e.fuso_horario,
                s.inicio<=CURRENT_TIMESTAMP AS em_andamento,COUNT(*) AS ingressos
                FROM vw_ingresso_titular v JOIN lote l USING(id_lote)
                JOIN evento e USING(id_evento) JOIN vw_evento_status s USING(id_evento)
                WHERE v.cpf_titular=%s AND v.status IN ('Ativo','Transferido')
                  AND s.status='Ativo'
                GROUP BY e.id_evento,s.inicio ORDER BY s.inicio,e.id_evento LIMIT 6""",
                (cpf,),
            )
            return dados

    def produtor(self, cpf, inicio, fim):
        with conectar() as db:
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            dados = financeiro(db, cpf, "produtor", inicio, fim)
            dados["eventos"] = db.fetch_all(
                """SELECT e.id_evento,e.titulo,SUM(f.repasse_liquido) AS receita_liquida
                FROM vw_ingresso_financeiro f JOIN evento e USING(id_evento)
                WHERE f.cpf_produtor=%s AND f.data_horario::date BETWEEN %s AND %s
                GROUP BY e.id_evento ORDER BY receita_liquida DESC,e.id_evento LIMIT 8""",
                (cpf, inicio, fim),
            )
            dados["ocupacao"] = db.fetch_all(
                """SELECT e.id_evento,e.titulo,e.data_evento,e.capacidade,s.ingressos_emitidos,
                ROUND(100.0*s.ingressos_emitidos/e.capacidade,1) AS percentual
                FROM evento e JOIN vw_evento_status s USING(id_evento)
                WHERE e.cpf_produtor=%s AND s.status='Ativo'
                ORDER BY s.inicio,e.id_evento LIMIT 8""",
                (cpf,),
            )
            return dados

    def equipe(self, cpf, inicio, fim):
        with conectar() as db:
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            vinculo = db.fetch_one("SELECT tipo_vinculo FROM funcionario WHERE cpf=%s", (cpf,))
            filtro = """ FROM trabalha_em t JOIN evento e USING(id_evento)
                JOIN vw_evento_status s USING(id_evento)
                WHERE t.cpf_funcionario=%s AND e.data_evento BETWEEN %s AND %s"""
            params = (cpf, inicio, fim)
            confirmadas = " AND t.situacao='Concluído' AND s.status='Encerrado'"
            resumo = db.fetch_one(
                """SELECT COUNT(*) AS participacoes,COUNT(t.nota) AS avaliacoes,
                AVG(t.nota) AS nota_media,COALESCE(SUM(t.salario),0) AS remuneracao"""
                + filtro
                + confirmadas,
                params,
            )
            resumo["aguardando_confirmacao"] = db.fetch_one(
                "SELECT COUNT(*) AS quantidade"
                + filtro
                + " AND t.situacao='Escalado' AND s.status='Encerrado'",
                params,
            )["quantidade"]
            mensal = db.fetch_all(
                """SELECT date_trunc('month',e.data_evento)::date AS mes,
                COUNT(*) AS participacoes,COALESCE(SUM(t.salario),0) AS remuneracao"""
                + filtro
                + confirmadas
                + " GROUP BY mes ORDER BY mes",
                params,
            )
            avaliacoes = db.fetch_all(
                "SELECT e.titulo,e.data_evento,t.nota"
                + filtro
                + confirmadas
                + " AND t.nota IS NOT NULL ORDER BY e.data_evento DESC,e.id_evento DESC LIMIT 8",
                params,
            )
            agenda = db.fetch_all(
                """SELECT e.titulo,e.data_evento,e.horario_ini,e.fuso_horario,
                t.turno,t.cargo,u.nome AS supervisor,s.inicio<=CURRENT_TIMESTAMP AS em_andamento
                FROM trabalha_em t JOIN evento e USING(id_evento)
                JOIN vw_evento_status s USING(id_evento)
                LEFT JOIN usuario u ON u.cpf=t.cpf_supervisor
                WHERE t.cpf_funcionario=%s AND t.situacao='Escalado' AND s.status='Ativo'
                ORDER BY s.inicio,e.id_evento LIMIT 6""",
                (cpf,),
            )
            return {
                "vinculo": vinculo["tipo_vinculo"],
                "resumo": resumo,
                "mensal": mensal,
                "avaliacoes": avaliacoes,
                "agenda": agenda,
            }
