from flask import Blueprint, jsonify, request, session

from servicos.portariaDB import portariaDB
from util import EQUIPE, corpo, inteiro, requer_perfil, texto

portaria_blueprint = Blueprint("portaria", __name__)


@portaria_blueprint.route("/portaria/escalas", methods=["GET"])
@requer_perfil(*EQUIPE)
def minhas_escalas():
    return jsonify(portariaDB().minhas_escalas(session["cpf"])), 200


@portaria_blueprint.route("/portaria/validacoes", methods=["GET"])
@requer_perfil(*EQUIPE)
def listar_validacoes():
    id_evento = inteiro(request.args.get("id_evento"), "id_evento", minimo=1, obrigatorio=False)
    return jsonify(portariaDB().ultimas_validacoes(session["cpf"], id_evento=id_evento)), 200


@portaria_blueprint.route("/portaria/validar", methods=["POST"])
@requer_perfil(*EQUIPE)
def validar():
    d = corpo()
    codigo = texto(d.get("codigo"), "código de validação", maximo=20)
    id_evento = inteiro(d.get("id_evento"), "id_evento", minimo=1)
    return jsonify(portariaDB().validar_ingresso(session["cpf"], codigo, id_evento=id_evento)), 200
