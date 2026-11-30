"""Utilitários compartilhados pelas rotas: sessão, perfis, erros e períodos."""

from datetime import date, datetime
from decimal import Decimal
from functools import wraps

from flask import jsonify, request, session

# Taxa de conveniência retida pela plataforma sobre cada ingresso (RF10)
TAXA_CONVENIENCIA = Decimal("0.10")

# Perfis de acesso (RF11)
EQUIPE = ("funcionario", "voluntario", "promotor")
VINCULO_PERFIL = {"Funcionário": "funcionario", "Voluntário": "voluntario", "Promotor": "promotor"}


class ErroNegocio(Exception):
    """Erro de regra de negócio, devolvido ao frontend como {"erro": ...}."""

    def __init__(self, mensagem, status=400):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status = status


def usuario_logado():
    return {
        "cpf": session.get("cpf"),
        "nome": session.get("nome"),
        "perfis": session.get("perfis", []),
    }


def requer_perfil(*perfis):
    """Exige login e (opcionalmente) ao menos um dos perfis informados."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not session.get("cpf"):
                return jsonify({"erro": "Faça login para continuar."}), 401
            from servicos.authDB import authDB

            usuario = authDB().get_usuario(session["cpf"])
            if not usuario:
                session.clear()
                return jsonify({"erro": "Faça login para continuar."}), 401
            session["perfis"] = usuario["perfis"]
            if perfis and not set(perfis) & set(usuario["perfis"]):
                return jsonify({"erro": "Seu perfil não tem permissão para esta ação."}), 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def corpo():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        raise ErroNegocio("Envie um objeto JSON válido.")
    return dados


def parse_data(valor, campo="data"):
    if not valor:
        return None
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        raise ErroNegocio(f"Data inválida em '{campo}'. Use o formato AAAA-MM-DD.")


def periodo():
    """Lê ?data_ini=&data_fim= (padrão: todo o histórico)."""
    ini = parse_data(request.args.get("data_ini"), "data_ini") or date(2000, 1, 1)
    fim = parse_data(request.args.get("data_fim"), "data_fim") or date(2100, 12, 31)
    if ini > fim:
        raise ErroNegocio("A data inicial deve ser anterior à data final.")
    return ini, fim


def inteiro(valor, campo, minimo=None, maximo=None, obrigatorio=True):
    if valor in (None, ""):
        if obrigatorio:
            raise ErroNegocio(f"Campo '{campo}' é obrigatório.")
        return None
    try:
        if isinstance(valor, bool) or str(valor).strip() != str(int(valor)):
            raise ValueError
        n = int(valor)
    except (TypeError, ValueError, OverflowError):
        raise ErroNegocio(f"Campo '{campo}' deve ser um número inteiro.")
    if minimo is not None and n < minimo:
        raise ErroNegocio(f"Campo '{campo}' deve ser no mínimo {minimo}.")
    if maximo is not None and n > maximo:
        raise ErroNegocio(f"Campo '{campo}' deve ser no máximo {maximo}.")
    return n


def decimal(valor, campo, minimo=None, maximo=None, obrigatorio=True):
    if valor in (None, ""):
        if obrigatorio:
            raise ErroNegocio(f"Campo '{campo}' é obrigatório.")
        return None
    try:
        n = Decimal(str(valor).replace(",", "."))
        if not n.is_finite():
            raise ValueError
    except Exception:
        raise ErroNegocio(f"Campo '{campo}' deve ser numérico.")
    if minimo is not None and n < minimo:
        raise ErroNegocio(f"Campo '{campo}' deve ser no mínimo {minimo}.")
    if maximo is not None and n > maximo:
        raise ErroNegocio(f"Campo '{campo}' deve ser no máximo {maximo}.")
    return n


def texto(valor, campo, obrigatorio=True, maximo=255):
    v = (valor or "").strip() if isinstance(valor, str) else valor
    if not v:
        if obrigatorio:
            raise ErroNegocio(f"Campo '{campo}' é obrigatório.")
        return None
    v = str(v)
    if len(v) > maximo:
        raise ErroNegocio(f"Campo '{campo}' deve ter no máximo {maximo} caracteres.")
    return v


def somente_digitos(valor):
    return "".join(ch for ch in str(valor or "") if ch.isdigit())
