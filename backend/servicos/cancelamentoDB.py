def cancelar_ingresso(db, id_ingresso, autor, motivo):
    ing = db.fetch_one(
        """SELECT i.*,pg.metodo FROM ingresso i
        LEFT JOIN pagamento pg USING(id_pedido) WHERE i.id_ingresso=%s""",
        (id_ingresso,),
    )
    valor_taxa = ing["taxa"] if autor == "Organização" else 0
    valor = ing["valor_unitario"] + valor_taxa
    db.execute("UPDATE ingresso SET status='Cancelado' WHERE id_ingresso=%s", (id_ingresso,))
    db.execute("UPDATE lote SET qtd_vendida=qtd_vendida-1 WHERE id_lote=%s", (ing["id_lote"],))
    cancelamento = db.fetch_one(
        """INSERT INTO cancelamento (autor,motivo,id_ingresso)
        VALUES (%s,%s,%s) RETURNING id_cancelamento""",
        (autor, motivo, id_ingresso),
    )
    # O trabalho simula o processamento do pagamento e do estorno.
    db.execute(
        """INSERT INTO reembolso
        (valor,valor_ingresso,valor_taxa,metodo,id_cancelamento,status)
        VALUES (%s,%s,%s,%s,%s,'Processado')""",
        (
            valor,
            ing["valor_unitario"],
            valor_taxa,
            ing["metodo"] or "PIX",
            cancelamento["id_cancelamento"],
        ),
    )
    if ing["id_pedido"]:
        restantes = db.fetch_one(
            "SELECT count(*) AS n FROM ingresso WHERE id_pedido=%s AND status<>'Cancelado'",
            (ing["id_pedido"],),
        )["n"]
        db.execute(
            "UPDATE pedido SET status=%s WHERE id_pedido=%s",
            ("Reembolso parcial" if restantes else "Reembolsada", ing["id_pedido"]),
        )
        db.execute(
            "UPDATE pagamento SET status=%s WHERE id_pedido=%s",
            ("Estorno parcial" if restantes else "Estornado", ing["id_pedido"]),
        )
    return valor
