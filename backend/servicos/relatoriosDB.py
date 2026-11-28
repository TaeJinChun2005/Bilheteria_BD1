from servicos.database.conector import conectar


class relatoriosDB:
    def engajamento_clientes(self, data_ini, data_fim, limite=25):
        """RF6 - Consumidores mais ativos da plataforma no intervalo de tempo."""
        with conectar() as db:
            return db.fetch_all("""
                SELECT u.cpf, u.nome, u.email,
                       COUNT(DISTINCT p.id_pedido) AS total_pedidos,
                       COUNT(i.id_ingresso) FILTER (WHERE i.status <> 'Cancelado') AS total_ingressos,
                       COALESCE(SUM(l.preco) FILTER (WHERE i.status <> 'Cancelado'), 0) AS valor_ingressos,
                       MAX(p.data_horario) AS ultima_compra
                FROM cliente c
                JOIN usuario u       ON u.cpf = c.cpf
                JOIN pedido p        ON p.cpf_cliente = c.cpf
                LEFT JOIN ingresso i ON i.id_pedido = p.id_pedido
                LEFT JOIN lote l     ON l.id_lote = i.id_lote
                WHERE p.status = 'Concluída'
                  AND p.data_horario::date BETWEEN %s AND %s
                GROUP BY u.cpf, u.nome, u.email
                HAVING COUNT(DISTINCT p.id_pedido) > 0
                ORDER BY total_ingressos DESC, total_pedidos DESC, valor_ingressos DESC
                LIMIT %s
            """, (data_ini, data_fim, limite))

    def bonificacao_colaboradores(self, data_ini, data_fim, tipo_vinculo=None):
        """RF7 - Desempenho e participação de voluntários/colaboradores para bonificação."""
        filtro = " AND f.tipo_vinculo = %s" if tipo_vinculo else ""
        params = [data_ini, data_fim] + ([tipo_vinculo] if tipo_vinculo else [])
        with conectar() as db:
            return db.fetch_all(f"""
                SELECT f.cpf, u.nome, u.email, f.tipo_vinculo,
                       COUNT(t.id_evento) AS eventos_trabalhados,
                       ROUND(AVG(t.nota), 2) AS nota_media,
                       COUNT(t.nota) AS eventos_avaliados,
                       COALESCE(SUM(t.salario), 0) AS total_remuneracao,
                       MAX(e.data_evento) AS ultimo_evento
                FROM funcionario f
                JOIN usuario u     ON u.cpf = f.cpf
                JOIN trabalha_em t ON t.cpf_funcionario = f.cpf
                JOIN evento e      ON e.id_evento = t.id_evento
                WHERE e.data_evento BETWEEN %s AND %s
                  {filtro}
                GROUP BY f.cpf, u.nome, u.email, f.tipo_vinculo
                ORDER BY eventos_trabalhados DESC, nota_media DESC NULLS LAST, u.nome
            """, params)

    def painel_taxas(self, data_ini, data_fim):
        """RF10 - Receita da plataforma (taxas) vs. valor líquido repassado às organizações."""
        with conectar() as db:
            resumo = db.fetch_one("""
                SELECT COUNT(*) FILTER (WHERE p.status = 'Concluída') AS pedidos_concluidos,
                       COUNT(*) FILTER (WHERE p.status = 'Reembolsada') AS pedidos_reembolsados,
                       COALESCE(SUM(p.valor_total) FILTER (WHERE p.status = 'Concluída'), 0) AS volume_bruto,
                       COALESCE(SUM(p.valor_subtotal) FILTER (WHERE p.status = 'Concluída'), 0) AS repasse_organizacoes,
                       COALESCE(SUM(p.taxa) FILTER (WHERE p.status = 'Concluída'), 0) AS receita_plataforma
                FROM pedido p
                WHERE p.data_horario::date BETWEEN %s AND %s
            """, (data_ini, data_fim))

            reembolsos = db.fetch_one("""
                SELECT COUNT(*) AS qtd_reembolsos,
                       COALESCE(SUM(r.valor), 0) AS total_reembolsado,
                       COALESCE(SUM(r.valor) FILTER (WHERE c.autor = 'Usuário'), 0) AS reembolso_usuario,
                       COALESCE(SUM(r.valor) FILTER (WHERE c.autor = 'Organização'), 0) AS reembolso_organizacao
                FROM reembolso r
                JOIN cancelamento c ON c.id_cancelamento = r.id_cancelamento
                WHERE r.data_horario::date BETWEEN %s AND %s
            """, (data_ini, data_fim))

            por_produtor = db.fetch_all("""
                SELECT pr.cpf, pr.nome_produtora,
                       COUNT(DISTINCT e.id_evento) AS eventos,
                       COUNT(i.id_ingresso) FILTER (WHERE i.status IN ('Ativo', 'Utilizado', 'Transferido')) AS ingressos_validos,
                       COALESCE(SUM(l.preco) FILTER (WHERE i.status IN ('Ativo', 'Utilizado', 'Transferido')), 0) AS repasse_liquido,
                       COALESCE(SUM(ROUND(l.preco * 0.10, 2)) FILTER (WHERE i.status IN ('Ativo', 'Utilizado', 'Transferido')), 0) AS taxa_retida
                FROM produtor pr
                JOIN evento e        ON e.cpf_produtor = pr.cpf
                JOIN lote l          ON l.id_evento = e.id_evento
                JOIN ingresso i      ON i.id_lote = l.id_lote
                JOIN pedido p        ON p.id_pedido = i.id_pedido
                WHERE p.data_horario::date BETWEEN %s AND %s
                GROUP BY pr.cpf, pr.nome_produtora
                ORDER BY taxa_retida DESC
            """, (data_ini, data_fim))

            por_metodo = db.fetch_all("""
                SELECT pg.metodo,
                       COUNT(*) AS qtd_pedidos,
                       COALESCE(SUM(p.valor_total), 0) AS volume_bruto,
                       COALESCE(SUM(p.taxa), 0) AS receita_taxas
                FROM pagamento pg
                JOIN pedido p ON p.id_pedido = pg.id_pedido
                WHERE p.status = 'Concluída'
                  AND p.data_horario::date BETWEEN %s AND %s
                GROUP BY pg.metodo
                ORDER BY volume_bruto DESC
            """, (data_ini, data_fim))

        return {
            "resumo": {**resumo, **reembolsos},
            "por_produtor": por_produtor,
            "por_metodo": por_metodo,
        }
