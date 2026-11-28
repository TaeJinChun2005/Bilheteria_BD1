from flask import Blueprint, jsonify, session

from servicos.comprasDB import comprasDB
from util import ErroNegocio, corpo, inteiro, requer_perfil, texto

compras_blueprint = Blueprint("compras", __name__)


@compras_blueprint.route("/comprar", methods=["POST"])
@requer_perfil("cliente")
def realizar_compra():
    d = corpo()
    id_evento = inteiro(d.get("id_evento"), "id_evento", minimo=1)
    metodo = texto(d.get("metodo"), "método de pagamento", maximo=20)
    itens = d.get("itens")
    if not isinstance(itens, list) or not itens:
        raise ErroNegocio("Informe os ingressos desejados.")

    itens_validos = []
    for item in itens:
        cat = texto(item.get("categoria"), "categoria", maximo=40)
        qtd = inteiro(item.get("quantidade"), "quantidade", minimo=0, maximo=10)
        if qtd > 0:
            itens_validos.append({"categoria": cat, "quantidade": qtd})

    resultado = comprasDB().comprar(session["cpf"], id_evento, itens_validos, metodo)
    return jsonify(resultado), 201


@compras_blueprint.route("/meus-pedidos", methods=["GET"])
@requer_perfil("cliente")
def meus_pedidos():
    return jsonify(comprasDB().meus_pedidos(session["cpf"])), 200
