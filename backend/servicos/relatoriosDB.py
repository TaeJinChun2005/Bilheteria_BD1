from servicos.database.conector import conectar


class relatoriosDB:
    def engajamento_clientes(self, cpf_produtor, data_ini, data_fim, limite=25):
        with conectar() as db:
            return db.fetch_all(
                """SELECT u.nome,u.email,COUNT(DISTINCT f.id_pedido) AS total_pedidos,
                COUNT(*) FILTER (WHERE f.status<>'Cancelado') AS total_ingressos,
                SUM(f.repasse_liquido) AS valor_ingressos,MAX(f.data_horario) AS ultima_compra
                FROM vw_ingresso_financeiro f JOIN usuario u ON u.cpf=f.cpf_cliente
                WHERE f.cpf_produtor=%s AND f.data_horario::date BETWEEN %s AND %s
                GROUP BY u.cpf HAVING COUNT(*) FILTER (WHERE f.status<>'Cancelado')>0
                ORDER BY total_ingressos DESC,total_pedidos DESC,valor_ingressos DESC LIMIT %s""",
                (cpf_produtor, data_ini, data_fim, limite),
            )

    def bonificacao_colaboradores(self, cpf, produtor, data_ini, data_fim, tipo_vinculo=None):
        with conectar() as db:
            return db.fetch_all(
                """SELECT u.nome,u.email,f.tipo_vinculo,
                COUNT(*) AS eventos_trabalhados,ROUND(AVG(t.nota),2) AS nota_media,
                COUNT(t.nota) AS eventos_avaliados,COALESCE(SUM(t.salario),0) AS total_remuneracao,
                MAX(e.data_evento) AS ultimo_evento
                FROM trabalha_em t JOIN funcionario f ON f.cpf=t.cpf_funcionario
                JOIN usuario u ON u.cpf=f.cpf JOIN evento e USING(id_evento)
                JOIN vw_evento_status s USING(id_evento)
                WHERE t.situacao='Concluído' AND s.status='Encerrado'
                  AND e.data_evento BETWEEN %s AND %s
                  AND ((%s AND e.cpf_produtor=%s) OR (NOT %s AND f.cpf=%s))
                  AND (%s IS NULL OR f.tipo_vinculo=%s)
                GROUP BY u.cpf,f.tipo_vinculo
                ORDER BY eventos_trabalhados DESC,nota_media DESC NULLS LAST,u.nome""",
                (data_ini, data_fim, produtor, cpf, produtor, cpf, tipo_vinculo, tipo_vinculo),
            )

    def painel_taxas(self, cpf_produtor, data_ini, data_fim):
        params = (cpf_produtor, data_ini, data_fim)
        filtro = " WHERE f.cpf_produtor=%s AND f.data_horario::date BETWEEN %s AND %s "
        with conectar() as db:
            resumo = db.fetch_one(
                """SELECT COUNT(DISTINCT f.id_pedido) FILTER (WHERE p.status='Concluída') AS pedidos_concluidos,
                COUNT(DISTINCT f.id_pedido) FILTER (WHERE p.status='Reembolsada') AS pedidos_reembolsados,
                COUNT(DISTINCT f.id_pedido) FILTER (WHERE p.status='Reembolso parcial') AS pedidos_parciais,
                COALESCE(SUM(f.valor_unitario+f.taxa),0) AS volume_bruto,
                COALESCE(SUM(f.repasse_liquido),0) AS repasse_organizacoes,
                COALESCE(SUM(f.taxa_retida),0) AS receita_plataforma,
                COALESCE(SUM(f.reembolso_ingresso+f.reembolso_taxa),0) AS total_reembolsado,
                COUNT(r.id_reembolso) FILTER (WHERE r.status='Processado') AS qtd_reembolsos
                FROM vw_ingresso_financeiro f JOIN pedido p USING(id_pedido)
                LEFT JOIN cancelamento c USING(id_ingresso) LEFT JOIN reembolso r USING(id_cancelamento)
                """
                + filtro,
                params,
            )
            por_produtor = db.fetch_all(
                """SELECT pr.nome_produtora,
                COUNT(*) FILTER (WHERE f.status<>'Cancelado') AS ingressos_validos,
                SUM(f.repasse_liquido) AS repasse_liquido,SUM(f.taxa_retida) AS taxa_retida
                FROM vw_ingresso_financeiro f JOIN produtor pr ON pr.cpf=f.cpf_produtor
                """ + filtro + " GROUP BY pr.cpf",
                params,
            )
            por_metodo = db.fetch_all(
                """SELECT pg.metodo,COUNT(DISTINCT f.id_pedido) AS qtd_pedidos,
                SUM(f.valor_unitario+f.taxa) AS volume_bruto,SUM(f.taxa_retida) AS receita_taxas
                FROM vw_ingresso_financeiro f JOIN pagamento pg USING(id_pedido)
                """ + filtro + " GROUP BY pg.metodo ORDER BY volume_bruto DESC",
                params,
            )
        return {"resumo": resumo, "por_produtor": por_produtor, "por_metodo": por_metodo}
