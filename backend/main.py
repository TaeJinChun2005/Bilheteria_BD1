from datetime import date, datetime, time
from decimal import Decimal
import os
import re

from flask import Flask, jsonify, send_from_directory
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


FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
EM_PRODUCAO = bool(os.getenv("RENDER")) or os.getenv("FLASK_ENV") == "production"


def criar_app():
    # O próprio Flask serve o frontend (mesma origem => sem CORS e cookie de sessão funciona)
    app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
    app.json = JsonBrasilProvider(app)

    secret = os.getenv("SECRET_KEY")
    if not secret:
        if EM_PRODUCAO:
            raise RuntimeError("Defina a variável de ambiente SECRET_KEY em produção.")
        secret = "dev-somente-local"
    app.secret_key = secret
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=EM_PRODUCAO,
        MAX_CONTENT_LENGTH=64 * 1024,
    )

    # CORS só é necessário no desenvolvimento local (front na 8080, back na 8000)
    origens = [re.compile(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$")]
    origens += [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
    CORS(app, supports_credentials=True, origins=origens)

    @app.errorhandler(ErroNegocio)
    def handle_erro_negocio(err):
        return jsonify({"erro": err.mensagem}), err.status

    @app.errorhandler(psycopg2.Error)
    def handle_banco(err):
        app.logger.exception("Falha na operação do banco")
        return jsonify({"erro": "Não foi possível concluir a operação. Tente novamente."}), 503

    @app.route("/", methods=["GET"])
    def index():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.route("/health", methods=["GET"])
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
    # Só para uso local; em produção o Render usa gunicorn (ver render.yaml)
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "8000")), debug=os.getenv("FLASK_DEBUG") == "1")
