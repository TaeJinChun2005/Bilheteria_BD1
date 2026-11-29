from datetime import date

from flask import Blueprint, jsonify, request, session

from servicos.dashboardDB import dashboardDB
from util import EQUIPE, ErroNegocio, parse_data, requer_perfil

dashboard_blueprint = Blueprint("dashboard", __name__)


def consultar(perfil):
    hoje = date.today()
    mes_inicial = hoje.year * 12 + hoje.month - 6
    inicio_padrao = date(mes_inicial // 12, mes_inicial % 12 + 1, 1)
    inicio = parse_data(request.args.get("data_ini"), "data_ini") or inicio_padrao
    fim = parse_data(request.args.get("data_fim"), "data_fim") or hoje
    if inicio > fim:
        raise ErroNegocio("A data inicial deve ser anterior à data final.")
    if (fim - inicio).days > 730:
        raise ErroNegocio("Selecione um período de até dois anos para os gráficos.")
    consulta = getattr(dashboardDB(), perfil)
    dados = consulta(session["cpf"], inicio, fim)
    return jsonify({"perfil": perfil, "periodo": {"inicio": inicio, "fim": fim}, **dados})


@dashboard_blueprint.get("/dashboard/cliente")
@requer_perfil("cliente")
def cliente():
    return consultar("cliente")


@dashboard_blueprint.get("/dashboard/produtor")
@requer_perfil("produtor")
def produtor():
    return consultar("produtor")


@dashboard_blueprint.get("/dashboard/equipe")
@requer_perfil(*EQUIPE)
def equipe():
    return consultar("equipe")
