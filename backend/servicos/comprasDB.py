import hashlib
import json
import secrets
from decimal import ROUND_HALF_UP, Decimal

from servicos.database.conector import conectar
from servicos.regras import bloquear_evento
from util import TAXA_CONVENIENCIA, ErroNegocio

METODOS_PAGAMENTO = ("PIX", "Cartão de Crédito", "Cartão de Débito", "Boleto")


def gerar_codigo():
    return "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(10))


def centavos(valor):
    return Decimal(valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class comprasDB:
    def _planejar(self, db, evento, itens):
        # Vendas seguem abertas até o término do evento, inclusive enquanto ele está em andamento.
        if evento["status"] != "Ativo":
            raise ErroNegocio("As vendas deste evento estão encerradas.", 409)
        quantidades = {}
        for item in itens:
            categoria = item["categoria"]
            quantidades[categoria] = quantidades.get(categoria, 0) + item["quantidade"]
        total_qtd = sum(quantidades.values())
        if not 1 <= total_qtd <= 10:
            raise ErroNegocio("Selecione de 1 a 10 ingressos por pedido.")
        if total_qtd > evento["capacidade"] - evento["ingressos_emitidos"]:
            raise ErroNegocio("Não há vagas suficientes no evento.", 409)

        plano = []
        for categoria, quantidade in sorted(quantidades.items()):
            lotes = db.fetch_all(
                """SELECT * FROM lote WHERE id_evento=%s AND categoria=%s
                AND status='Ativo' AND qtd_vendida<qtd_total ORDER BY id_fase""",
                (evento["id_evento"], categoria),
            )
            for lote in lotes:
                n = min(quantidade, lote["qtd_total"] - lote["qtd_vendida"])
                if n:
                    plano.append(
                        {
                            "id_lote": lote["id_lote"],
                            "categoria": categoria,
                            "id_fase": lote["id_fase"],
                            "quantidade": n,
                            "preco": str(lote["preco"]),
                        }
                    )
                    quantidade -= n
                if not quantidade:
                    break
            if quantidade:
                raise ErroNegocio(f"Ingressos de {categoria} insuficientes.", 409)
        subtotal = sum(Decimal(p["preco"]) * p["quantidade"] for p in plano)
        taxa = centavos(subtotal * TAXA_CONVENIENCIA)
        return {
            "lotes": plano,
            "valor_subtotal": str(subtotal),
            "taxa": str(taxa),
            "valor_total": str(subtotal + taxa),
        }

    def cotar(self, id_evento, itens):
        with conectar() as db:
            evento = bloquear_evento(db, id_evento)
            return self._planejar(db, evento, itens)

    def _pedido(self, db, id_pedido, cpf_cliente):
        pedido = db.fetch_one(
            """SELECT p.id_pedido,p.valor_subtotal,p.taxa,p.valor_total,
            MIN(e.titulo) AS evento FROM pedido p JOIN ingresso i USING(id_pedido)
            JOIN lote l USING(id_lote) JOIN evento e USING(id_evento)
            WHERE p.id_pedido=%s GROUP BY p.id_pedido""",
            (id_pedido,),
        )
        pedido["ingressos"] = db.fetch_all(
            """SELECT i.id_ingresso,
            CASE WHEN v.cpf_titular=%s THEN i.cod_validacao END AS cod_validacao,
            v.cpf_titular=%s AS na_carteira,
            l.categoria,l.id_fase,i.valor_unitario AS preco FROM ingresso i JOIN lote l USING(id_lote)
            JOIN vw_ingresso_titular v ON v.id_ingresso=i.id_ingresso
            WHERE i.id_pedido=%s ORDER BY i.id_ingresso""",
            (cpf_cliente, cpf_cliente, id_pedido),
        )
        return pedido

    def comprar(self, cpf_cliente, id_evento, itens, metodo, cotacao, chave):
        if metodo not in METODOS_PAGAMENTO:
            raise ErroNegocio("Método de pagamento inválido.")
        assinatura = hashlib.sha256(
            json.dumps(
                [id_evento, itens, metodo, cotacao], sort_keys=True, ensure_ascii=False
            ).encode()
        ).hexdigest()
        with conectar() as db:
            db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("compra:" + chave,))
            anterior = db.fetch_one("SELECT * FROM pedido WHERE chave_compra=%s", (chave,))
            if anterior:
                if (
                    anterior["cpf_cliente"] != cpf_cliente
                    or anterior["assinatura_compra"] != assinatura
                ):
                    raise ErroNegocio("Esta identificação de compra já foi utilizada.", 409)
                return self._pedido(db, anterior["id_pedido"], cpf_cliente)
            evento = bloquear_evento(db, id_evento)
            atual = self._planejar(db, evento, itens)
            if atual != cotacao:
                raise ErroNegocio(
                    "Os lotes mudaram. Consulte o novo preço antes de confirmar.", 409
                )
            pedido = db.fetch_one(
                """INSERT INTO pedido
                (valor_subtotal,taxa,valor_total,cpf_cliente,chave_compra,assinatura_compra)
                VALUES (%s,%s,%s,%s,%s,%s) RETURNING id_pedido""",
                (
                    atual["valor_subtotal"],
                    atual["taxa"],
                    atual["valor_total"],
                    cpf_cliente,
                    chave,
                    assinatura,
                ),
            )
            id_pedido = pedido["id_pedido"]
            db.execute(
                "INSERT INTO pagamento (metodo,id_pedido) VALUES (%s,%s)", (metodo, id_pedido)
            )
            acumulado = Decimal("0")
            taxa_anterior = Decimal("0")
            for lote in atual["lotes"]:
                db.execute(
                    "UPDATE lote SET qtd_vendida=qtd_vendida+%s WHERE id_lote=%s",
                    (lote["quantidade"], lote["id_lote"]),
                )
                for _ in range(lote["quantidade"]):
                    preco = Decimal(lote["preco"])
                    acumulado += preco
                    taxa_acumulada = centavos(acumulado * TAXA_CONVENIENCIA)
                    db.execute(
                        """INSERT INTO ingresso (cod_validacao,id_lote,id_pedido,valor_unitario,taxa)
                        VALUES (%s,%s,%s,%s,%s)""",
                        (
                            gerar_codigo(),
                            lote["id_lote"],
                            id_pedido,
                            preco,
                            taxa_acumulada - taxa_anterior,
                        ),
                    )
                    taxa_anterior = taxa_acumulada
            return self._pedido(db, id_pedido, cpf_cliente)

    def meus_pedidos(self, cpf):
        with conectar() as db:
            return db.fetch_all(
                """SELECT p.id_pedido,p.data_horario,p.valor_subtotal,p.taxa,p.valor_total,p.status,
                pg.metodo,pg.status AS status_pagamento,COUNT(i.id_ingresso) AS qtd_ingressos,
                MIN(e.titulo) AS evento
                FROM pedido p LEFT JOIN pagamento pg USING(id_pedido) LEFT JOIN ingresso i USING(id_pedido)
                LEFT JOIN lote l USING(id_lote) LEFT JOIN evento e USING(id_evento)
                WHERE p.cpf_cliente=%s GROUP BY p.id_pedido,pg.metodo,pg.status ORDER BY p.data_horario DESC""",
                (cpf,),
            )
