from flask import Blueprint, jsonify, request

from servicos.eventosDB import eventosDB
from util import decimal, parse_data, texto

eventos_blueprint = Blueprint("eventos", __name__)


@eventos_blueprint.route("/eventos", methods=["GET"])
def listar_eventos():
    titulo = texto(request.args.get("titulo"), "titulo", obrigatorio=False, maximo=120)
    categoria = texto(request.args.get("categoria"), "categoria", obrigatorio=False, maximo=40)
    data_ini = parse_data(request.args.get("data_ini"), "data_ini")
    data_fim = parse_data(request.args.get("data_fim"), "data_fim")
    preco_min = decimal(request.args.get("preco_min"), "preco_min", minimo=0, obrigatorio=False)
    preco_max = decimal(request.args.get("preco_max"), "preco_max", minimo=0, obrigatorio=False)
    incluir_encerrados = request.args.get("incluir_encerrados") in ("1", "true", "sim")
    em_andamento = request.args.get("em_andamento") in ("1", "true", "sim")

    eventos = eventosDB().buscar(
        titulo=titulo, categoria=categoria, data_ini=data_ini, data_fim=data_fim,
        preco_min=preco_min, preco_max=preco_max, incluir_encerrados=incluir_encerrados,
        em_andamento=em_andamento,
    )
    return jsonify(eventos), 200


@eventos_blueprint.route("/eventos/categorias", methods=["GET"])
def listar_categorias():
    return jsonify(eventosDB().categorias()), 200


@eventos_blueprint.route("/eventos/<int:id_evento>", methods=["GET"])
def detalhe_evento(id_evento):
    return jsonify(eventosDB().detalhes(id_evento)), 200
