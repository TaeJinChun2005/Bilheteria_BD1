from flask import Blueprint, jsonify, session

from servicos.carteiraDB import carteiraDB
from util import corpo, requer_perfil, texto

carteira_blueprint = Blueprint("carteira", __name__)


@carteira_blueprint.route("/carteira", methods=["GET"])
@requer_perfil("cliente")
def ver_carteira():
    return jsonify(carteiraDB().carteira(session["cpf"])), 200


@carteira_blueprint.route("/ingressos/<int:id_ingresso>", methods=["GET"])
@requer_perfil("cliente")
def ver_ingresso(id_ingresso):
    return jsonify(carteiraDB().ingresso(id_ingresso, session["cpf"])), 200


@carteira_blueprint.route("/ingressos/<int:id_ingresso>/transferir", methods=["POST"])
@requer_perfil("cliente")
def transferir_ingresso(id_ingresso):
    d = corpo()
    destinatario = texto(d.get("destinatario"), "destinatário (e-mail ou CPF)", maximo=120)
    return jsonify(carteiraDB().transferir(id_ingresso, session["cpf"], destinatario)), 200


@carteira_blueprint.route("/ingressos/<int:id_ingresso>/cancelar", methods=["POST"])
@requer_perfil("cliente")
def cancelar_meu_ingresso(id_ingresso):
    d = corpo()
    motivo = texto(d.get("motivo"), "motivo do cancelamento", maximo=255)
    return jsonify(carteiraDB().cancelar(id_ingresso, session["cpf"], motivo)), 200
