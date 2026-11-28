from psycopg2.errors import UniqueViolation

from servicos.cancelamentoDB import cancelar_ingresso
from servicos.database.conector import conectar
from util import ErroNegocio


class produtorDB:
    def _verificar_dono(self, db, id_evento, cpf_produtor):
        ev = db.fetch_one("""
            SELECT e.id_evento, e.titulo, e.capacidade, e.cpf_produtor, s.status
            FROM evento e
            JOIN vw_evento_status s ON s.id_evento = e.id_evento
            WHERE e.id_evento = %s
        """, (id_evento,))
        if not ev:
            raise ErroNegocio("Evento não encontrado.", 404)
        if ev["cpf_produtor"] != cpf_produtor:
            raise ErroNegocio("Você não é o produtor responsável por este evento.", 403)
        return ev

    def meus_eventos(self, cpf_produtor):
        with conectar() as db:
            eventos = db.fetch_all("""
                SELECT e.id_evento, e.titulo, e.categoria, e.data_evento, e.horario_ini, e.horario_fim,
                       e.endereco, e.capacidade, s.status, s.ingressos_emitidos,
                       COALESCE(SUM(CASE WHEN i.status IN ('Ativo', 'Utilizado', 'Transferido')
                                         THEN l.preco ELSE 0 END), 0) AS receita_liquida
                FROM evento e
                JOIN vw_evento_status s ON s.id_evento = e.id_evento
                LEFT JOIN lote l        ON l.id_evento = e.id_evento
                LEFT JOIN ingresso i    ON i.id_lote = l.id_lote
                WHERE e.cpf_produtor = %s
                GROUP BY e.id_evento, s.status, s.ingressos_emitidos
                ORDER BY e.data_evento DESC, e.horario_ini DESC
            """, (cpf_produtor,))
        return eventos

    def criar_evento(self, cpf_produtor, dados, lotes):
        if not lotes:
            raise ErroNegocio("Informe pelo menos um lote de ingressos.")
        with conectar() as db:
            id_evento = db.fetch_one("""
                INSERT INTO evento (titulo, categoria, data_evento, horario_ini, horario_fim,
                                    endereco, capacidade, cpf_produtor)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id_evento
            """, (
                dados["titulo"], dados["categoria"], dados["data_evento"],
                dados["horario_ini"], dados["horario_fim"], dados["endereco"],
                dados["capacidade"], cpf_produtor,
            ))["id_evento"]

            for lote in lotes:
                try:
                    db.execute("""
                        INSERT INTO lote (id_fase, categoria, status, preco, qtd_total, qtd_vendida, id_evento)
                        VALUES (%s, %s, 'Ativo', %s, %s, 0, %s)
                    """, (lote["id_fase"], lote["categoria"], lote["preco"], lote["qtd_total"], id_evento))
                except UniqueViolation:
                    raise ErroNegocio(f"Fase {lote['id_fase']} duplicada para a categoria '{lote['categoria']}'.")
        return {"id_evento": id_evento, "mensagem": "Evento criado com sucesso."}

    def adicionar_lote(self, cpf_produtor, id_evento, categoria, id_fase, preco, qtd_total):
        with conectar() as db:
            ev = self._verificar_dono(db, id_evento, cpf_produtor)
            if ev["status"] == "Cancelado":
                raise ErroNegocio("Não é possível adicionar lotes a um evento cancelado.")
            try:
                id_lote = db.fetch_one("""
                    INSERT INTO lote (id_fase, categoria, status, preco, qtd_total, qtd_vendida, id_evento)
                    VALUES (%s, %s, 'Ativo', %s, %s, 0, %s)
                    RETURNING id_lote
                """, (id_fase, categoria, preco, qtd_total, id_evento))["id_lote"]
            except UniqueViolation:
                raise ErroNegocio(f"Já existe o lote fase {id_fase} para '{categoria}'.", 409)
        return {"id_lote": id_lote, "mensagem": "Lote adicionado com sucesso."}

    def cancelar_evento(self, cpf_produtor, id_evento, motivo):
        """RF9 - Cancelamento do evento pela organização com reembolso integral (ingresso + taxa)."""
        with conectar() as db:
            ev = self._verificar_dono(db, id_evento, cpf_produtor)
            if ev["status"] == "Cancelado":
                raise ErroNegocio("Este evento já está cancelado.")
            if ev["status"] == "Encerrado":
                raise ErroNegocio("Não é possível cancelar um evento já encerrado.")

            ativos = db.fetch_all("""
                SELECT i.id_ingresso
                FROM ingresso i
                JOIN lote l ON l.id_lote = i.id_lote
                WHERE l.id_evento = %s AND i.status IN ('Ativo', 'Transferido')
                FOR UPDATE OF i
            """, (id_evento,))

            total_reembolsado = 0
            for row in ativos:
                total_reembolsado += cancelar_ingresso(db, row["id_ingresso"], "Organização", motivo)

            db.execute("UPDATE lote SET status = 'Cancelado' WHERE id_evento = %s", (id_evento,))
        return {
            "mensagem": f"Evento '{ev['titulo']}' cancelado. {len(ativos)} ingresso(s) reembolsado(s).",
            "ingressos_cancelados": len(ativos),
            "valor_reembolsado": total_reembolsado,
        }

    def listar_equipe(self, cpf_produtor, id_evento):
        with conectar() as db:
            self._verificar_dono(db, id_evento, cpf_produtor)
            alocados = db.fetch_all("""
                SELECT t.cpf_funcionario, u.nome, u.email, f.tipo_vinculo,
                       t.cargo, t.turno, t.salario, t.nota
                FROM trabalha_em t
                JOIN funcionario f ON f.cpf = t.cpf_funcionario
                JOIN usuario u     ON u.cpf = f.cpf
                WHERE t.id_evento = %s
                ORDER BY u.nome
            """, (id_evento,))
            disponiveis = db.fetch_all("""
                SELECT f.cpf, u.nome, u.email, f.tipo_vinculo
                FROM funcionario f
                JOIN usuario u ON u.cpf = f.cpf
                WHERE NOT EXISTS (
                    SELECT 1 FROM trabalha_em t
                    WHERE t.cpf_funcionario = f.cpf AND t.id_evento = %s
                )
                ORDER BY u.nome
            """, (id_evento,))
        return {"alocados": alocados, "disponiveis": disponiveis}

    def alocar_membro(self, cpf_produtor, id_evento, cpf_funcionario, turno, cargo, salario):
        with conectar() as db:
            ev = self._verificar_dono(db, id_evento, cpf_produtor)
            if ev["status"] == "Cancelado":
                raise ErroNegocio("Não é possível alocar equipe em evento cancelado.")
            func = db.fetch_one("SELECT cpf, tipo_vinculo FROM funcionario WHERE cpf = %s", (cpf_funcionario,))
            if not func:
                raise ErroNegocio("Colaborador/funcionário não encontrado.", 404)
            if func["tipo_vinculo"] == "Voluntário":
                salario = None
            try:
                db.execute("""
                    INSERT INTO trabalha_em (cpf_funcionario, id_evento, turno, salario, nota, cargo)
                    VALUES (%s, %s, %s, %s, NULL, %s)
                """, (cpf_funcionario, id_evento, turno, salario, cargo))
            except UniqueViolation:
                raise ErroNegocio("Este colaborador já está alocado neste evento.", 409)
        return {"mensagem": "Colaborador alocado ao evento."}

    def avaliar_membro(self, cpf_produtor, id_evento, cpf_funcionario, nota):
        with conectar() as db:
            self._verificar_dono(db, id_evento, cpf_produtor)
            n = db.execute("""
                UPDATE trabalha_em SET nota = %s
                WHERE cpf_funcionario = %s AND id_evento = %s
            """, (nota, cpf_funcionario, id_evento))
            if n == 0:
                raise ErroNegocio("Alocação não encontrada.", 404)
        return {"mensagem": "Nota de desempenho registrada."}

    def remover_membro(self, cpf_produtor, id_evento, cpf_funcionario):
        with conectar() as db:
            self._verificar_dono(db, id_evento, cpf_produtor)
            n = db.execute("""
                DELETE FROM trabalha_em
                WHERE cpf_funcionario = %s AND id_evento = %s
            """, (cpf_funcionario, id_evento))
            if n == 0:
                raise ErroNegocio("Alocação não encontrada.", 404)
        return {"mensagem": "Colaborador removido da escala."}

    def faturamento(self, cpf_produtor, data_ini, data_fim, id_evento=None):
        """RF3 / RF13 - Relatório de faturamento do produtor por período e categoria de ingresso."""
        filtro_ev = " AND e.id_evento = %s" if id_evento else ""
        params = [cpf_produtor, data_ini, data_fim] + ([id_evento] if id_evento else [])

        with conectar() as db:
            resumo = db.fetch_one(f"""
                SELECT COUNT(DISTINCT e.id_evento) AS total_eventos,
                       COUNT(i.id_ingresso) FILTER (WHERE i.status IN ('Ativo', 'Utilizado', 'Transferido')) AS qtd_vendida,
                       COUNT(i.id_ingresso) FILTER (WHERE i.status = 'Cancelado') AS qtd_cancelada,
                       COALESCE(SUM(l.preco) FILTER (WHERE i.status IN ('Ativo', 'Utilizado', 'Transferido')), 0) AS receita_liquida,
                       COALESCE(SUM(ROUND(l.preco * 0.10, 2)) FILTER (WHERE i.status IN ('Ativo', 'Utilizado', 'Transferido')), 0) AS taxas_plataforma,
                       COALESCE(SUM(r.valor), 0) AS total_reembolsos
                FROM evento e
                LEFT JOIN lote l         ON l.id_evento = e.id_evento
                LEFT JOIN ingresso i     ON i.id_lote = l.id_lote
                LEFT JOIN pedido p       ON p.id_pedido = i.id_pedido
                LEFT JOIN cancelamento c ON c.id_ingresso = i.id_ingresso
                LEFT JOIN reembolso r    ON r.id_cancelamento = c.id_cancelamento
                WHERE e.cpf_produtor = %s
                  AND e.data_evento BETWEEN %s AND %s
                  {filtro_ev}
            """, params)

            por_categoria = db.fetch_all(f"""
                SELECT l.categoria,
                       COUNT(i.id_ingresso) FILTER (WHERE i.status IN ('Ativo', 'Utilizado', 'Transferido')) AS qtd_vendida,
                       COUNT(i.id_ingresso) FILTER (WHERE i.status = 'Cancelado') AS qtd_cancelada,
                       COALESCE(SUM(l.preco) FILTER (WHERE i.status IN ('Ativo', 'Utilizado', 'Transferido')), 0) AS receita_liquida,
                       COALESCE(SUM(ROUND(l.preco * 0.10, 2)) FILTER (WHERE i.status IN ('Ativo', 'Utilizado', 'Transferido')), 0) AS taxas_plataforma
                FROM evento e
                JOIN lote l     ON l.id_evento = e.id_evento
                JOIN ingresso i ON i.id_lote = l.id_lote
                WHERE e.cpf_produtor = %s
                  AND e.data_evento BETWEEN %s AND %s
                  {filtro_ev}
                GROUP BY l.categoria
                ORDER BY receita_liquida DESC, l.categoria
            """, params)

            por_evento = db.fetch_all(f"""
                SELECT e.id_evento, e.titulo, e.data_evento, s.status,
                       COUNT(i.id_ingresso) FILTER (WHERE i.status IN ('Ativo', 'Utilizado', 'Transferido')) AS qtd_vendida,
                       COUNT(i.id_ingresso) FILTER (WHERE i.status = 'Cancelado') AS qtd_cancelada,
                       COALESCE(SUM(l.preco) FILTER (WHERE i.status IN ('Ativo', 'Utilizado', 'Transferido')), 0) AS receita_liquida
                FROM evento e
                JOIN vw_evento_status s ON s.id_evento = e.id_evento
                LEFT JOIN lote l        ON l.id_evento = e.id_evento
                LEFT JOIN ingresso i    ON i.id_lote = l.id_lote
                WHERE e.cpf_produtor = %s
                  AND e.data_evento BETWEEN %s AND %s
                  {filtro_ev}
                GROUP BY e.id_evento, s.status
                ORDER BY e.data_evento DESC
            """, params)

        return {"resumo": resumo, "por_categoria": por_categoria, "por_evento": por_evento}
