from flask import Blueprint, jsonify, request, session

from servicos.relatoriosDB import relatoriosDB
from util import EQUIPE, ErroNegocio, inteiro, periodo, requer_perfil, texto

relatorios_blueprint = Blueprint("relatorios", __name__)


@relatorios_blueprint.route("/relatorios/engajamento", methods=["GET"])
@requer_perfil("produtor")
def engajamento():
    data_ini, data_fim = periodo()
    limite = inteiro(request.args.get("limite") or 25, "limite", minimo=1, maximo=100)
    return (
        jsonify(
            relatoriosDB().engajamento_clientes(session["cpf"], data_ini, data_fim, limite=limite)
        ),
        200,
    )


@relatorios_blueprint.route("/relatorios/bonificacao", methods=["GET"])
@requer_perfil("produtor", *EQUIPE)
def bonificacao():
    data_ini, data_fim = periodo()
    vinculo = texto(request.args.get("tipo_vinculo"), "vínculo", obrigatorio=False, maximo=20)
    if vinculo and vinculo not in ("Funcionário", "Voluntário", "Promotor"):
        raise ErroNegocio("Tipo de vínculo inválido.")
    return (
        jsonify(
            relatoriosDB().bonificacao_colaboradores(
                session["cpf"],
                "produtor" in session["perfis"],
                data_ini,
                data_fim,
                tipo_vinculo=vinculo,
            )
        ),
        200,
    )


@relatorios_blueprint.route("/relatorios/taxas", methods=["GET"])
@requer_perfil("produtor")
def taxas():
    data_ini, data_fim = periodo()
    return jsonify(relatoriosDB().painel_taxas(session["cpf"], data_ini, data_fim)), 200
