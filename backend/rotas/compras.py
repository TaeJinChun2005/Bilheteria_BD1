from uuid import UUID

from flask import Blueprint, current_app, jsonify, session
from itsdangerous import BadSignature, URLSafeTimedSerializer

from servicos.comprasDB import comprasDB
from util import ErroNegocio, corpo, inteiro, requer_perfil, texto

compras_blueprint = Blueprint("compras", __name__)


def ler_itens(d):
    itens = d.get("itens")
    if not isinstance(itens, list) or not itens or len(itens) > 10:
        raise ErroNegocio("Informe os ingressos desejados.")
    resultado = []
    for item in itens:
        if not isinstance(item, dict):
            raise ErroNegocio("Cada item deve informar categoria e quantidade.")
        cat = texto(item.get("categoria"), "categoria", maximo=40)
        qtd = inteiro(item.get("quantidade"), "quantidade", minimo=1, maximo=10)
        resultado.append({"categoria": cat, "quantidade": qtd})
    return resultado


def assinador():
    return URLSafeTimedSerializer(current_app.secret_key, salt="cotacao-compra")


@compras_blueprint.route("/compras/cotacao", methods=["POST"])
@requer_perfil("cliente")
def cotar():
    d = corpo()
    evento = inteiro(d.get("id_evento"), "evento", minimo=1)
    itens = ler_itens(d)
    cotacao = comprasDB().cotar(evento, itens)
    token = assinador().dumps(
        {"cpf": session["cpf"], "evento": evento, "itens": itens, "cotacao": cotacao}
    )
    return jsonify({**cotacao, "token": token, "validade_segundos": 300})


@compras_blueprint.route("/comprar", methods=["POST"])
@requer_perfil("cliente")
def realizar_compra():
    d = corpo()
    try:
        chave = str(UUID(str(d.get("chave_compra"))))
    except (ValueError, TypeError):
        raise ErroNegocio("Identificação de compra inválida.")
    try:
        dados = assinador().loads(texto(d.get("token"), "cotação", maximo=10000), max_age=300)
    except BadSignature:
        raise ErroNegocio("A cotação expirou ou é inválida. Consulte o preço novamente.", 409)
    if dados["cpf"] != session["cpf"]:
        raise ErroNegocio("Esta cotação pertence a outro cliente.", 403)
    resultado = comprasDB().comprar(
        session["cpf"],
        dados["evento"],
        dados["itens"],
        texto(d.get("metodo"), "método de pagamento", maximo=20),
        dados["cotacao"],
        chave,
    )
    return jsonify(resultado), 201


@compras_blueprint.route("/meus-pedidos")
@requer_perfil("cliente")
def meus_pedidos():
    return jsonify(comprasDB().meus_pedidos(session["cpf"]))
