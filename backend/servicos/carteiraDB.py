from datetime import date

from servicos.cancelamentoDB import cancelar_ingresso
from servicos.database.conector import conectar
from util import ErroNegocio, somente_digitos

SQL_INGRESSOS = """
    SELECT v.id_ingresso, v.status, v.cod_validacao, v.data_hora_validacao, v.cpf_titular,
           l.categoria, l.id_fase, l.preco,
           e.id_evento, e.titulo, e.categoria AS categoria_evento, e.data_evento,
           e.horario_ini, e.horario_fim, e.endereco,
           pr.nome_produtora,
           s.status AS status_evento,
           (e.data_evento + e.horario_ini) > LOCALTIMESTAMP AS antes_do_evento,
           t.cpf_remetente, ur.nome AS nome_remetente,
           ut.nome AS nome_titular
    FROM vw_ingresso_titular v
    JOIN lote l               ON l.id_lote = v.id_lote
    JOIN evento e             ON e.id_evento = l.id_evento
    JOIN produtor pr          ON pr.cpf = e.cpf_produtor
    JOIN vw_evento_status s   ON s.id_evento = e.id_evento
    LEFT JOIN transferencia t ON t.id_ingresso = v.id_ingresso
    LEFT JOIN usuario ur      ON ur.cpf = t.cpf_remetente
    LEFT JOIN usuario ut      ON ut.cpf = v.cpf_titular
"""


class carteiraDB:
    def carteira(self, cpf):
        """RF4 - Separa ingressos ativos (eventos futuros) do histórico (usados/expirados/cancelados)."""
        with conectar() as db:
            meus = db.fetch_all(SQL_INGRESSOS + " WHERE v.cpf_titular = %s ORDER BY e.data_evento, e.horario_ini",
                                (cpf,))
            enviados = db.fetch_all("""
                SELECT t.id_ingresso, e.titulo, e.data_evento, l.categoria, u.nome AS destinatario
                FROM transferencia t
                JOIN ingresso i ON i.id_ingresso = t.id_ingresso
                JOIN lote l     ON l.id_lote = i.id_lote
                JOIN evento e   ON e.id_evento = l.id_evento
                JOIN usuario u  ON u.cpf = t.cpf_destinatario
                WHERE t.cpf_remetente = %s
                ORDER BY e.data_evento DESC
            """, (cpf,))

        hoje = date.today()
        ativos, historico = [], []
        for ing in meus:
            ing["recebido"] = ing["cpf_remetente"] is not None
            valido = ing["status"] in ("Ativo", "Transferido") and ing["status_evento"] != "Cancelado"
            if valido and ing["data_evento"] >= hoje:
                ativos.append(ing)
            else:
                if valido:
                    ing["situacao"] = "Expirado"
                else:
                    ing["situacao"] = ing["status"]
                historico.append(ing)
        historico.sort(key=lambda x: x["data_evento"], reverse=True)
        return {"ativos": ativos, "historico": historico, "enviados": enviados}

    def ingresso(self, id_ingresso, cpf):
        """RF12 - Dados completos do ingresso para download/impressão offline."""
        with conectar() as db:
            ing = db.fetch_one(SQL_INGRESSOS + " WHERE v.id_ingresso = %s", (id_ingresso,))
        if not ing or ing["cpf_titular"] != cpf:
            raise ErroNegocio("Ingresso não encontrado na sua carteira.", 404)
        return ing

    def transferir(self, id_ingresso, cpf, destinatario):
        """RF8 - Transferência de titularidade antes da realização do evento."""
        with conectar() as db:
            ing = db.fetch_one(SQL_INGRESSOS + " WHERE v.id_ingresso = %s", (id_ingresso,))
            if not ing or ing["cpf_titular"] != cpf:
                raise ErroNegocio("Ingresso não encontrado na sua carteira.", 404)
            if ing["status"] == "Transferido" or ing["cpf_remetente"]:
                raise ErroNegocio("Este ingresso já foi transferido uma vez e não pode ser transferido novamente.")
            if ing["status"] != "Ativo":
                raise ErroNegocio(f"Ingresso {ing['status'].lower()} não pode ser transferido.")
            if ing["status_evento"] == "Cancelado" or not ing["antes_do_evento"]:
                raise ErroNegocio("A transferência só é permitida antes do início do evento.")

            dest_digitos = somente_digitos(destinatario)
            dest = db.fetch_one("""
                SELECT u.cpf, u.nome FROM usuario u JOIN cliente c ON c.cpf = u.cpf
                WHERE lower(u.email) = lower(%s) OR u.cpf = %s
            """, (destinatario, dest_digitos or destinatario))
            if not dest:
                raise ErroNegocio("Destinatário não encontrado (precisa ser um cliente cadastrado).", 404)
            if dest["cpf"] == cpf:
                raise ErroNegocio("Você já é o titular deste ingresso.")

            db.execute("SELECT 1 FROM ingresso WHERE id_ingresso = %s FOR UPDATE", (id_ingresso,))
            db.execute("""
                INSERT INTO transferencia (id_ingresso, cpf_remetente, cpf_destinatario)
                VALUES (%s, %s, %s)
            """, (id_ingresso, cpf, dest["cpf"]))
            db.execute("UPDATE ingresso SET status = 'Transferido' WHERE id_ingresso = %s", (id_ingresso,))
        return {"mensagem": f"Ingresso transferido para {dest['nome']}."}

    def cancelar(self, id_ingresso, cpf, motivo):
        """RF9 - Cancelamento por desistência antecipada do usuário."""
        with conectar() as db:
            db.execute("SELECT 1 FROM ingresso WHERE id_ingresso = %s FOR UPDATE", (id_ingresso,))
            ing = db.fetch_one(SQL_INGRESSOS + " WHERE v.id_ingresso = %s", (id_ingresso,))
            if not ing or ing["cpf_titular"] != cpf:
                raise ErroNegocio("Ingresso não encontrado na sua carteira.", 404)
            if ing["status"] not in ("Ativo", "Transferido"):
                raise ErroNegocio(f"Ingresso {ing['status'].lower()} não pode ser cancelado.")
            if not ing["antes_do_evento"]:
                raise ErroNegocio("O cancelamento só é permitido antes do início do evento.")
            valor = cancelar_ingresso(db, id_ingresso, "Usuário", motivo)
        return {"mensagem": f"Ingresso cancelado. Reembolso de R$ {valor:.2f} (taxa de conveniência não reembolsável)."}
