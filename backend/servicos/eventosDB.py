from servicos.database.conector import conectar
from util import ErroNegocio


class eventosDB:
    def buscar(
        self,
        titulo=None,
        categoria=None,
        data_ini=None,
        data_fim=None,
        preco_min=None,
        preco_max=None,
        incluir_encerrados=False,
        em_andamento=False,
    ):
        """RF5 - Busca avançada: filtros combinados por categoria, período e faixa de preço."""
        sql = """
            SELECT e.id_evento, e.titulo, e.categoria, e.data_evento, e.horario_ini, e.horario_fim,
                   e.endereco, e.data_fim, e.fuso_horario, e.capacidade, pr.nome_produtora,
                   CASE WHEN s.status = 'Ativo' AND s.inicio <= CURRENT_TIMESTAMP
                        THEN 'Em andamento' ELSE s.status END AS status,
                   s.status = 'Ativo' AS vendas_abertas,
                   e.capacidade - s.ingressos_emitidos AS vagas,
                   (SELECT MIN(l.preco) FROM lote l
                     WHERE l.id_evento = e.id_evento AND l.status = 'Ativo' AND l.qtd_vendida<l.qtd_total
                     AND NOT EXISTS (SELECT FROM lote ant WHERE ant.id_evento=l.id_evento
                         AND ant.categoria=l.categoria AND ant.status='Ativo' AND ant.id_fase<l.id_fase)) AS preco_a_partir
            FROM evento e
            JOIN produtor pr         ON pr.cpf = e.cpf_produtor
            JOIN vw_evento_status s  ON s.id_evento = e.id_evento
            WHERE 1 = 1
        """
        params = []
        if titulo:
            sql += " AND e.titulo ILIKE %s"
            params.append(f"%{titulo}%")
        if categoria:
            sql += " AND e.categoria = %s"
            params.append(categoria)
        if data_ini:
            sql += " AND e.data_evento >= %s"
            params.append(data_ini)
        if data_fim:
            sql += " AND e.data_evento <= %s"
            params.append(data_fim)
        if preco_min is not None or preco_max is not None:
            # o evento precisa ter ao menos um lote à venda dentro da faixa de preço
            sql += """ AND EXISTS (SELECT 1 FROM lote l
                                   WHERE l.id_evento = e.id_evento AND l.status = 'Ativo' AND l.qtd_vendida<l.qtd_total
                     AND NOT EXISTS (SELECT FROM lote ant WHERE ant.id_evento=l.id_evento
                         AND ant.categoria=l.categoria AND ant.status='Ativo' AND ant.id_fase<l.id_fase)
                                     AND l.preco BETWEEN %s AND %s)"""
            params += [
                preco_min if preco_min is not None else 0,
                preco_max if preco_max is not None else 10**9,
            ]
        if em_andamento:
            # eventos que já começaram e ainda não terminaram
            sql += " AND s.status = 'Ativo' AND s.inicio <= CURRENT_TIMESTAMP"
        elif not incluir_encerrados:
            sql += " AND s.status = 'Ativo'"
        sql += " ORDER BY e.data_evento, e.horario_ini"
        with conectar() as db:
            return db.fetch_all(sql, params)

    def categorias(self):
        with conectar() as db:
            return [
                r["categoria"]
                for r in db.fetch_all("SELECT DISTINCT categoria FROM evento ORDER BY categoria")
            ]

    def detalhes(self, id_evento):
        with conectar() as db:
            evento = db.fetch_one(
                """
                SELECT e.id_evento, e.titulo, e.categoria, e.data_evento, e.horario_ini, e.horario_fim,
                       e.endereco, e.data_fim, e.fuso_horario, e.capacidade, pr.nome_produtora,
                       CASE WHEN s.status = 'Ativo' AND s.inicio <= CURRENT_TIMESTAMP
                            THEN 'Em andamento' ELSE s.status END AS status,
                       s.status = 'Ativo' AS vendas_abertas,
                       (s.status = 'Ativo' AND s.inicio > CURRENT_TIMESTAMP) AS antes_do_evento,
                       e.capacidade - s.ingressos_emitidos AS vagas
                FROM evento e
                JOIN produtor pr        ON pr.cpf = e.cpf_produtor
                JOIN vw_evento_status s ON s.id_evento = e.id_evento
                WHERE e.id_evento = %s
            """,
                (id_evento,),
            )
            if not evento:
                raise ErroNegocio("Evento não encontrado.", 404)

            # Lote vigente de cada categoria = menor fase ainda 'Ativo' (RF2)
            evento["vigentes"] = db.fetch_all(
                """
                SELECT DISTINCT ON (l.categoria)
                       l.id_lote, l.categoria, l.id_fase, l.preco,
                       l.qtd_total - l.qtd_vendida AS restantes
                FROM lote l
                WHERE l.id_evento = %s AND l.status = 'Ativo'
                ORDER BY l.categoria, l.id_fase
            """,
                (id_evento,),
            )
            evento["lotes"] = db.fetch_all(
                """
                SELECT id_lote, categoria, id_fase, preco, qtd_total, qtd_vendida, status
                FROM lote WHERE id_evento = %s ORDER BY categoria, id_fase
            """,
                (id_evento,),
            )
        return evento
