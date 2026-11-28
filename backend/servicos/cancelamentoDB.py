"""Regra comum de cancelamento + reembolso (RF9), usada pelo cliente e pela organização."""
from servicos.comprasDB import centavos
from util import TAXA_CONVENIENCIA


def cancelar_ingresso(db, id_ingresso, autor, motivo):
    """
    Cancela um ingresso dentro da transação `db`:
      * ingresso -> 'Cancelado' e a cota volta ao lote (qtd_vendida - 1);
      * registra CANCELAMENTO e o REEMBOLSO correspondente;
        - desistência do usuário: devolve o valor do ingresso (taxa de conveniência é retida);
        - decisão da organização: devolve ingresso + taxa;
      * se todos os ingressos do pedido foram cancelados, o pedido vira 'Reembolsada'
        e o pagamento 'Estornado'.
    """
    ing = db.fetch_one("""
        SELECT i.id_ingresso, i.id_lote, i.id_pedido, l.preco, pg.metodo
        FROM ingresso i
        JOIN lote l            ON l.id_lote = i.id_lote
        LEFT JOIN pagamento pg ON pg.id_pedido = i.id_pedido
        WHERE i.id_ingresso = %s
    """, (id_ingresso,))

    db.execute("UPDATE ingresso SET status = 'Cancelado' WHERE id_ingresso = %s", (id_ingresso,))
    db.execute("UPDATE lote SET qtd_vendida = qtd_vendida - 1 WHERE id_lote = %s", (ing["id_lote"],))

    id_canc = db.fetch_one("""
        INSERT INTO cancelamento (autor, data_horario_solicitacao, motivo, id_ingresso)
        VALUES (%s, CURRENT_TIMESTAMP, %s, %s) RETURNING id_cancelamento
    """, (autor, motivo, id_ingresso))["id_cancelamento"]

    valor = ing["preco"] if autor == "Usuário" else centavos(ing["preco"] * (1 + TAXA_CONVENIENCIA))
    db.execute("""
        INSERT INTO reembolso (valor, data_horario, metodo, id_cancelamento)
        VALUES (%s, CURRENT_TIMESTAMP, %s, %s)
    """, (valor, ing["metodo"] or "PIX", id_canc))

    if ing["id_pedido"]:
        db.execute("""
            UPDATE pedido SET status = 'Reembolsada'
            WHERE id_pedido = %s
              AND NOT EXISTS (SELECT 1 FROM ingresso
                              WHERE id_pedido = %s AND status <> 'Cancelado')
        """, (ing["id_pedido"], ing["id_pedido"]))
        db.execute("""
            UPDATE pagamento SET status = 'Estornado'
            WHERE id_pedido = %s
              AND (SELECT status FROM pedido WHERE id_pedido = %s) = 'Reembolsada'
        """, (ing["id_pedido"], ing["id_pedido"]))
    return valor
