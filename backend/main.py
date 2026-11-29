from datetime import date, datetime, time
from decimal import Decimal
import os
import re

from flask import Flask, jsonify
from flask.json.provider import DefaultJSONProvider
from flask_cors import CORS
import psycopg2

from rotas.auth import auth_blueprint
from rotas.carteira import carteira_blueprint
from rotas.compras import compras_blueprint
from rotas.dashboard import dashboard_blueprint
from rotas.eventos import eventos_blueprint
from rotas.portaria import portaria_blueprint
from rotas.produtor import produtor_blueprint
from rotas.relatorios import relatorios_blueprint
from util import ErroNegocio


class JsonBrasilProvider(DefaultJSONProvider):
    """Serializa Decimal, date, datetime e time em formato legível para o frontend."""

    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        if isinstance(obj, datetime):
            return obj.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(obj, date):
            return obj.strftime("%Y-%m-%d")
        if isinstance(obj, time):
            return obj.strftime("%H:%M")
        return super().default(obj)


def criar_app():
    app = Flask(__name__)
    app.json = JsonBrasilProvider(app)
    app.secret_key = os.getenv("SECRET_KEY")
    if not app.secret_key:
        raise RuntimeError("Defina SECRET_KEY no arquivo .env antes de iniciar.")
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=64 * 1024
    )

    CORS(
        app,
        supports_credentials=True,
        origins=[
            re.compile(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$"),
        ],
    )

    @app.errorhandler(ErroNegocio)
    def handle_erro_negocio(err):
        return jsonify({"erro": err.mensagem}), err.status

    @app.errorhandler(psycopg2.Error)
    def handle_banco(err):
        app.logger.exception("Falha na operação do banco")
        return jsonify({"erro": "Não foi possível concluir a operação. Tente novamente."}), 503

    @app.route("/", methods=["GET"])
    def health():
        return jsonify({"status": "ok", "servico": "Plataforma de Ingressos - BD1"}), 200

    app.register_blueprint(auth_blueprint)
    app.register_blueprint(eventos_blueprint)
    app.register_blueprint(compras_blueprint)
    app.register_blueprint(carteira_blueprint)
    app.register_blueprint(produtor_blueprint)
    app.register_blueprint(portaria_blueprint)
    app.register_blueprint(relatorios_blueprint)
    app.register_blueprint(dashboard_blueprint)
    return app


app = criar_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=os.getenv("FLASK_DEBUG") == "1")
