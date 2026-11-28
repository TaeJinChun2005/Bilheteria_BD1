from flask import Blueprint, jsonify, session

from servicos.authDB import authDB
from util import ErroNegocio, corpo, parse_data, somente_digitos, texto, usuario_logado

auth_blueprint = Blueprint("auth", __name__)

VINCULOS_VALIDOS = ("Funcionário", "Voluntário", "Promotor")


def _salvar_sessao(usuario):
    session.clear()
    session["cpf"] = usuario["cpf"]
    session["nome"] = usuario["nome"]
    session["email"] = usuario["email"]
    session["perfis"] = usuario["perfis"]


@auth_blueprint.route("/me", methods=["GET"])
def me():
    if not session.get("cpf"):
        return jsonify({"usuario": None}), 200
    usuario = authDB().get_usuario(session["cpf"])
    if not usuario:
        session.clear()
        return jsonify({"usuario": None}), 200
    session["perfis"] = usuario["perfis"]
    return jsonify({"usuario": usuario}), 200


@auth_blueprint.route("/login", methods=["POST"])
def login():
    d = corpo()
    email = texto(d.get("email"), "e-mail", maximo=120)
    senha = texto(d.get("senha"), "senha", maximo=120)
    usuario = authDB().login(email, senha)
    if not usuario:
        return jsonify({"erro": "E-mail ou senha inválidos."}), 401
    _salvar_sessao(usuario)
    return jsonify({"usuario": usuario, "mensagem": f"Bem-vindo(a), {usuario['nome']}!"}), 200


@auth_blueprint.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"mensagem": "Sessão encerrada."}), 200


@auth_blueprint.route("/cadastro", methods=["POST"])
def cadastro():
    d = corpo()
    cpf = somente_digitos(d.get("cpf"))
    if len(cpf) != 11 or len(set(cpf)) == 1:
        raise ErroNegocio("Informe um CPF válido com 11 dígitos.")
    nome = texto(d.get("nome"), "nome", maximo=100)
    data_nasc = parse_data(d.get("data_nasc"), "data de nascimento")
    if not data_nasc:
        raise ErroNegocio("Campo 'data de nascimento' é obrigatório.")
    email = texto(d.get("email"), "e-mail", maximo=120)
    senha = texto(d.get("senha"), "senha", maximo=120)
    if len(senha) < 4:
        raise ErroNegocio("A senha deve ter pelo menos 4 caracteres.")

    perfis = d.get("perfis") or ["cliente"]
    perfis = [p for p in perfis if p in ("cliente", "produtor")]
    tipo_vinculo = texto(d.get("tipo_vinculo"), "vínculo", obrigatorio=False, maximo=20)
    if tipo_vinculo and tipo_vinculo not in VINCULOS_VALIDOS:
        raise ErroNegocio("Tipo de vínculo inválido.")
    if not perfis and not tipo_vinculo:
        raise ErroNegocio("Selecione ao menos um perfil de acesso.")

    nome_produtora = None
    if "produtor" in perfis:
        nome_produtora = texto(d.get("nome_produtora"), "nome da produtora", maximo=100)

    usuario = authDB().criar_usuario(
        cpf, nome, data_nasc, email, senha, perfis,
        nome_produtora=nome_produtora, tipo_vinculo=tipo_vinculo,
    )
    _salvar_sessao(usuario)
    return jsonify({"usuario": usuario, "mensagem": "Cadastro realizado com sucesso!"}), 201
