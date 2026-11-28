from datetime import datetime

from flask import Blueprint, jsonify, request, session

from servicos.produtorDB import produtorDB
from util import ErroNegocio, corpo, decimal, inteiro, parse_data, periodo, requer_perfil, somente_digitos, texto

produtor_blueprint = Blueprint("produtor", __name__)


def _parse_hora(valor, campo):
    v = texto(valor, campo, maximo=8)
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(v, fmt).time()
        except ValueError:
            pass
    raise ErroNegocio(f"Horário inválido em '{campo}'. Use HH:MM.")


def _montar_endereco(d):
    if d.get("endereco"):
        return texto(d.get("endereco"), "endereço", maximo=255)
    est = texto(d.get("estabelecimento"), "nome do estabelecimento", maximo=60)
    cep = texto(d.get("cep"), "CEP", maximo=15)
    rua = texto(d.get("rua"), "rua", maximo=80)
    num = texto(d.get("numero"), "número", maximo=15)
    bairro = texto(d.get("bairro"), "bairro", maximo=50)
    cidade = texto(d.get("cidade"), "cidade", maximo=50)
    uf = texto(d.get("estado"), "estado", maximo=2).upper()
    endereco = f"{est} - {rua}, {num} - {bairro}, {cidade}/{uf} - CEP {cep}"
    if len(endereco) > 255:
        raise ErroNegocio("Endereço muito longo (máximo de 255 caracteres).")
    return endereco


@produtor_blueprint.route("/produtor/eventos", methods=["GET"])
@requer_perfil("produtor")
def meus_eventos():
    return jsonify(produtorDB().meus_eventos(session["cpf"])), 200


@produtor_blueprint.route("/produtor/eventos", methods=["POST"])
@requer_perfil("produtor")
def criar_evento():
    d = corpo()
    data_ev = parse_data(d.get("data_evento"), "data do evento")
    if not data_ev:
        raise ErroNegocio("Campo 'data do evento' é obrigatório.")

    dados = {
        "titulo": texto(d.get("titulo"), "título", maximo=120),
        "categoria": texto(d.get("categoria"), "categoria", maximo=40),
        "data_evento": data_ev,
        "horario_ini": _parse_hora(d.get("horario_ini"), "horário de início"),
        "horario_fim": _parse_hora(d.get("horario_fim"), "horário de término"),
        "endereco": _montar_endereco(d),
        "capacidade": inteiro(d.get("capacidade"), "capacidade", minimo=1),
    }

    lotes_raw = d.get("lotes") or []
    lotes = []
    for item in lotes_raw:
        lotes.append({
            "categoria": texto(item.get("categoria"), "categoria do lote", maximo=40),
            "id_fase": inteiro(item.get("id_fase"), "fase do lote", minimo=1),
            "preco": decimal(item.get("preco"), "preço do lote", minimo=0),
            "qtd_total": inteiro(item.get("qtd_total"), "quantidade do lote", minimo=1),
        })

    return jsonify(produtorDB().criar_evento(session["cpf"], dados, lotes)), 201


@produtor_blueprint.route("/produtor/eventos/<int:id_evento>/lotes", methods=["POST"])
@requer_perfil("produtor")
def adicionar_lote(id_evento):
    d = corpo()
    categoria = texto(d.get("categoria"), "categoria", maximo=40)
    id_fase = inteiro(d.get("id_fase"), "fase", minimo=1)
    preco = decimal(d.get("preco"), "preço", minimo=0)
    qtd_total = inteiro(d.get("qtd_total"), "quantidade total", minimo=1)
    return jsonify(produtorDB().adicionar_lote(session["cpf"], id_evento, categoria, id_fase, preco, qtd_total)), 201


@produtor_blueprint.route("/produtor/eventos/<int:id_evento>/cancelar", methods=["POST"])
@requer_perfil("produtor")
def cancelar_evento(id_evento):
    d = corpo()
    motivo = texto(d.get("motivo"), "motivo do cancelamento", maximo=255)
    return jsonify(produtorDB().cancelar_evento(session["cpf"], id_evento, motivo)), 200


@produtor_blueprint.route("/produtor/eventos/<int:id_evento>/equipe", methods=["GET"])
@requer_perfil("produtor")
def listar_equipe(id_evento):
    return jsonify(produtorDB().listar_equipe(session["cpf"], id_evento)), 200


@produtor_blueprint.route("/produtor/eventos/<int:id_evento>/equipe", methods=["POST"])
@requer_perfil("produtor")
def alocar_membro(id_evento):
    d = corpo()
    cpf_func = somente_digitos(d.get("cpf_funcionario"))
    if len(cpf_func) != 11:
        raise ErroNegocio("Informe o CPF do colaborador.")
    turno = texto(d.get("turno"), "turno", maximo=10)
    if turno not in ("Manhã", "Tarde", "Noite", "Madrugada"):
        raise ErroNegocio("Turno inválido.")
    cargo = texto(d.get("cargo"), "cargo", maximo=40)
    salario = decimal(d.get("salario"), "salário", minimo=0, obrigatorio=False)
    return jsonify(produtorDB().alocar_membro(session["cpf"], id_evento, cpf_func, turno, cargo, salario)), 201


@produtor_blueprint.route("/produtor/eventos/<int:id_evento>/equipe/<cpf_func>", methods=["PATCH"])
@requer_perfil("produtor")
def avaliar_membro(id_evento, cpf_func):
    d = corpo()
    nota = decimal(d.get("nota"), "nota", minimo=0, maximo=10)
    return jsonify(produtorDB().avaliar_membro(session["cpf"], id_evento, somente_digitos(cpf_func), nota)), 200


@produtor_blueprint.route("/produtor/eventos/<int:id_evento>/equipe/<cpf_func>", methods=["DELETE"])
@requer_perfil("produtor")
def remover_membro(id_evento, cpf_func):
    return jsonify(produtorDB().remover_membro(session["cpf"], id_evento, somente_digitos(cpf_func))), 200


@produtor_blueprint.route("/produtor/faturamento", methods=["GET"])
@requer_perfil("produtor")
def faturamento():
    data_ini, data_fim = periodo()
    id_evento = inteiro(request.args.get("id_evento"), "id_evento", minimo=1, obrigatorio=False)
    return jsonify(produtorDB().faturamento(session["cpf"], data_ini, data_fim, id_evento=id_evento)), 200
