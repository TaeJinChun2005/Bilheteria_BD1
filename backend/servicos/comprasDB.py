import secrets
from decimal import ROUND_HALF_UP, Decimal

from servicos.database.conector import conectar
from util import TAXA_CONVENIENCIA, ErroNegocio

METODOS_PAGAMENTO = ("PIX", "Cartão de Crédito", "Cartão de Débito", "Boleto")
MAX_POR_PEDIDO = 10
_ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def gerar_codigo():
    return "".join(secrets.choice(_ALFABETO) for _ in range(10))


def centavos(valor):
    return Decimal(valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class comprasDB:
    def comprar(self, cpf_cliente, id_evento, itens, metodo):
        """
        Fluxo de compra em UMA transação:
          RF1  - valida capacidade do evento e cota do lote ANTES de registrar o pagamento;
          RF2  - consome o lote vigente e faz a virada para a fase seguinte quando esgota
                 (o trigger trg_virada_lote marca o lote como 'Esgotado');
          RF10 - calcula a taxa de conveniência separada do valor repassado ao produtor.
        """
        if metodo not in METODOS_PAGAMENTO:
            raise ErroNegocio("Método de pagamento inválido.")
        pedidos = [(i["categoria"], int(i["quantidade"])) for i in itens if int(i.get("quantidade") or 0) > 0]
        total_qtd = sum(q for _, q in pedidos)
        if total_qtd == 0:
            raise ErroNegocio("Selecione ao menos um ingresso.")
        if total_qtd > MAX_POR_PEDIDO:
            raise ErroNegocio(f"Limite de {MAX_POR_PEDIDO} ingressos por pedido.")

        with conectar() as db:
            # Bloqueia o evento: compras simultâneas do mesmo evento são serializadas
            evento = db.fetch_one("SELECT id_evento, titulo, capacidade FROM evento WHERE id_evento = %s FOR UPDATE",
                                  (id_evento,))
            if not evento:
                raise ErroNegocio("Evento não encontrado.", 404)
            status = db.fetch_one("SELECT status, ingressos_emitidos FROM vw_evento_status WHERE id_evento = %s",
                                  (id_evento,))
            if status["status"] != "Ativo":
                raise ErroNegocio(f"Vendas encerradas: evento {status['status'].lower()}.")

            # RF1 - capacidade máxima do evento
            vagas = evento["capacidade"] - status["ingressos_emitidos"]
            if total_qtd > vagas:
                raise ErroNegocio(f"Capacidade máxima do evento atingida. Vagas restantes: {max(vagas, 0)}.", 409)

            alocados, viradas = [], []
            for categoria, qtd in pedidos:
                restante = qtd
                while restante > 0:
                    lote = db.fetch_one("""
                        SELECT id_lote, id_fase, preco, qtd_total, qtd_vendida
                        FROM lote
                        WHERE id_evento = %s AND categoria = %s AND status = 'Ativo'
                        ORDER BY id_fase
                        LIMIT 1
                        FOR UPDATE
                    """, (id_evento, categoria))
                    if not lote:
                        # RF1 - cota esgotada: nenhum lote vigente para a categoria
                        raise ErroNegocio(f"Ingressos '{categoria}' esgotados.", 409)
                    n = min(restante, lote["qtd_total"] - lote["qtd_vendida"])
                    novo = db.fetch_one(
                        "UPDATE lote SET qtd_vendida = qtd_vendida + %s WHERE id_lote = %s RETURNING status",
                        (n, lote["id_lote"]))
                    if novo["status"] == "Esgotado":
                        viradas.append(f"{categoria} - lote {lote['id_fase']}")
                    alocados += [(lote["id_lote"], categoria, lote["id_fase"], lote["preco"])] * n
                    restante -= n

            subtotal = sum(p for *_, p in alocados)
            taxa = centavos(subtotal * TAXA_CONVENIENCIA)
            total = subtotal + taxa

            id_pedido = db.fetch_one("""
                INSERT INTO pedido (data_horario, valor_subtotal, taxa, valor_total, status, cpf_cliente)
                VALUES (CURRENT_TIMESTAMP, %s, %s, %s, 'Concluída', %s)
                RETURNING id_pedido
            """, (subtotal, taxa, total, cpf_cliente))["id_pedido"]
            db.execute("""
                INSERT INTO pagamento (data_horario, metodo, status, id_pedido)
                VALUES (CURRENT_TIMESTAMP, %s, 'Aprovado', %s)
            """, (metodo, id_pedido))

            ingressos = []
            for id_lote, categoria, fase, preco in alocados:
                row = db.fetch_one("""
                    INSERT INTO ingresso (status, cod_validacao, id_lote, id_pedido)
                    VALUES ('Ativo', %s, %s, %s)
                    RETURNING id_ingresso, cod_validacao
                """, (gerar_codigo(), id_lote, id_pedido))
                ingressos.append({**row, "categoria": categoria, "id_fase": fase, "preco": preco})

        return {"id_pedido": id_pedido, "evento": evento["titulo"], "valor_subtotal": subtotal,
                "taxa": taxa, "valor_total": total, "ingressos": ingressos, "viradas": viradas}

    def meus_pedidos(self, cpf):
        with conectar() as db:
            return db.fetch_all("""
                SELECT p.id_pedido, p.data_horario, p.valor_subtotal, p.taxa, p.valor_total, p.status,
                       pg.metodo, pg.status AS status_pagamento,
                       COUNT(i.id_ingresso) AS qtd_ingressos,
                       MIN(e.titulo) AS evento
                FROM pedido p
                LEFT JOIN pagamento pg ON pg.id_pedido = p.id_pedido
                LEFT JOIN ingresso i   ON i.id_pedido = p.id_pedido
                LEFT JOIN lote l       ON l.id_lote = i.id_lote
                LEFT JOIN evento e     ON e.id_evento = l.id_evento
                WHERE p.cpf_cliente = %s
                GROUP BY p.id_pedido, pg.metodo, pg.status
                ORDER BY p.data_horario DESC
            """, (cpf,))
