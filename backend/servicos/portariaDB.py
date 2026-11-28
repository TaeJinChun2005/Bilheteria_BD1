from servicos.database.conector import conectar
from util import ErroNegocio


class portariaDB:
    def minhas_escalas(self, cpf):
        """Lista os eventos em que o colaborador (funcionário/voluntário/promotor) está alocado."""
        with conectar() as db:
            return db.fetch_all("""
                SELECT t.id_evento, t.turno, t.cargo, t.salario, t.nota,
                       e.titulo, e.categoria, e.data_evento, e.horario_ini, e.horario_fim,
                       e.endereco, s.status AS status_evento, pr.nome_produtora
                FROM trabalha_em t
                JOIN evento e           ON e.id_evento = t.id_evento
                JOIN produtor pr        ON pr.cpf = e.cpf_produtor
                JOIN vw_evento_status s ON s.id_evento = e.id_evento
                WHERE t.cpf_funcionario = %s
                ORDER BY e.data_evento DESC, e.horario_ini
            """, (cpf,))

    def ultimas_validacoes(self, id_evento=None):
        sql = """
            SELECT i.id_ingresso, i.cod_validacao, i.data_hora_validacao,
                   l.categoria, l.id_fase, e.id_evento, e.titulo,
                   u.nome AS titular
            FROM ingresso i
            JOIN vw_ingresso_titular v ON v.id_ingresso = i.id_ingresso
            JOIN usuario u             ON u.cpf = v.cpf_titular
            JOIN lote l                ON l.id_lote = i.id_lote
            JOIN evento e              ON e.id_evento = l.id_evento
            WHERE i.status = 'Utilizado'
        """
        params = []
        if id_evento:
            sql += " AND e.id_evento = %s"
            params.append(id_evento)
        sql += " ORDER BY i.data_hora_validacao DESC LIMIT 20"
        with conectar() as db:
            return db.fetch_all(sql, params)

    def validar_ingresso(self, codigo, id_evento=None):
        """Valida ingresso na portaria por código, registrando status='Utilizado' e data/hora exata."""
        cod = codigo.strip().upper()
        with conectar() as db:
            ing = db.fetch_one("""
                SELECT v.id_ingresso, v.status, v.cod_validacao, v.data_hora_validacao,
                       l.categoria, l.id_fase, e.id_evento, e.titulo, e.data_evento,
                       s.status AS status_evento, u.nome AS titular, u.cpf AS cpf_titular
                FROM vw_ingresso_titular v
                JOIN usuario u          ON u.cpf = v.cpf_titular
                JOIN lote l             ON l.id_lote = v.id_lote
                JOIN evento e           ON e.id_evento = l.id_evento
                JOIN vw_evento_status s ON s.id_evento = e.id_evento
                WHERE upper(v.cod_validacao) = %s
            """, (cod,))
            if not ing:
                raise ErroNegocio("Código de validação não encontrado.", 404)
            if id_evento and ing["id_evento"] != int(id_evento):
                raise ErroNegocio(f"Este ingresso pertence a outro evento: '{ing['titulo']}'.", 409)
            if ing["status_evento"] == "Cancelado":
                raise ErroNegocio("Este evento foi cancelado pela organização.", 409)
            if ing["status"] == "Utilizado":
                raise ErroNegocio(
                    f"Ingresso já utilizado em {ing['data_hora_validacao']:%d/%m/%Y às %H:%M:%S}.", 409
                )
            if ing["status"] == "Cancelado":
                raise ErroNegocio("Este ingresso foi cancelado e não permite acesso.", 409)

            atualizado = db.fetch_one("""
                UPDATE ingresso
                SET status = 'Utilizado', data_hora_validacao = CURRENT_TIMESTAMP
                WHERE id_ingresso = %s AND status IN ('Ativo', 'Transferido')
                RETURNING data_hora_validacao
            """, (ing["id_ingresso"],))
            if not atualizado:
                raise ErroNegocio("Não foi possível validar o ingresso.", 409)

        return {
            "mensagem": f"Entrada liberada para {ing['titular']} ({ing['categoria']}).",
            "ingresso": {
                "id_ingresso": ing["id_ingresso"],
                "cod_validacao": ing["cod_validacao"],
                "titular": ing["titular"],
                "categoria": ing["categoria"],
                "id_fase": ing["id_fase"],
                "evento": ing["titulo"],
                "data_hora_validacao": atualizado["data_hora_validacao"],
            },
        }
