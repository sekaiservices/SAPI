from __future__ import annotations

import hmac
import time
from http import HTTPStatus

from flask import Flask, request
from werkzeug.exceptions import HTTPException

from .cache import cache
from .config import CONFIG
from .errors import APIError, error_response
from api.docs import bp as docs_bp
from api.image_routes import bp as image_bp
from api.text_routes import bp as text_bp
from api.utility_routes import bp as utility_bp
from api.web_routes import bp as web_bp
from api.youtube_routes import bp as youtube_bp
from api.roleplay_routes import bp as roleplay_bp

PUBLIC_PATHS = {"/health", "/docs"}


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = CONFIG.max_json_bytes
    app.config["JSON_SORT_KEYS"] = False
    app.config["PREFERRED_URL_SCHEME"] = "https"

    n = CONFIG.trusted_proxies
    if n:
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=n, x_proto=n, x_host=n, x_port=n)

    app.extensions["started_at"] = time.monotonic()

    @app.before_request
    def authenticate():
        if not CONFIG.api_key or request.path in PUBLIC_PATHS:
            return None
        supplied = request.headers.get("X-API-Key", "")
        if not supplied:
            auth = request.headers.get("Authorization", "")
            if auth.lower().startswith("bearer "):
                supplied = auth[7:].strip()
        if not supplied or not hmac.compare_digest(supplied, CONFIG.api_key):
            raise APIError(401, "unauthorized", "A valid API key is required.")
        return None

    @app.errorhandler(APIError)
    def handle_api_error(exc: APIError):
        return error_response(exc.status, exc.code, exc.message)

    @app.errorhandler(HTTPException)
    def handle_http_error(exc: HTTPException):
        status = exc.code or 500
        code = {
            400: "invalid_request",
            401: "unauthorized",
            403: "forbidden",
            404: "not_found",
            405: "method_not_allowed",
            413: "payload_too_large",
            429: "rate_limited",
        }.get(status, "http_error")
        return error_response(status, code, exc.description or HTTPStatus(status).phrase)

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception):
        app.logger.exception("Unhandled error: %s", exc)
        return error_response(500, "internal_error", "An internal error occurred.")

    for blueprint in (docs_bp, image_bp, youtube_bp, web_bp, text_bp, utility_bp, roleplay_bp):
        app.register_blueprint(blueprint)
    return app
