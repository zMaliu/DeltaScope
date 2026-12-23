import uuid
from typing import Optional

from flask import Flask, g, jsonify
from pydantic import ValidationError as PydanticValidationError
from pymysql import MySQLError
from werkzeug.exceptions import HTTPException

from app.container import Container
from app.core.config import Settings
from app.core.errors import ApiError


def create_app(settings: Optional[Settings] = None, container: Optional[Container] = None) -> Flask:
    settings = settings or Settings.from_env()
    settings.validate_production_config()
    container = container or Container(settings)

    app = Flask(__name__)
    app.config.update(
        APP_ENV=settings.app_env,
        MAX_CONTENT_LENGTH=settings.max_content_length,
    )
    app.extensions["settings"] = settings
    app.extensions["container"] = container
    app.extensions["token_service"] = container.token_service

    for blueprint in container.blueprints():
        app.register_blueprint(blueprint)

    @app.before_request
    def assign_request_id() -> None:
        g.request_id = uuid.uuid4().hex

    @app.after_request
    def add_response_headers(response):
        response.headers["X-Request-ID"] = getattr(g, "request_id", "")
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.errorhandler(ApiError)
    def handle_api_error(error: ApiError):
        return jsonify(code=error.code, message=error.message), error.status_code

    @app.errorhandler(NotImplementedError)
    def handle_not_implemented_error(error: NotImplementedError):
        return jsonify(code=501, message=str(error) or "功能尚未实现"), 501

    @app.errorhandler(PydanticValidationError)
    def handle_validation_error(error: PydanticValidationError):
        details = [
            {"field": ".".join(str(part) for part in item["loc"]), "message": item["msg"]}
            for item in error.errors()
        ]
        return jsonify(code=400, message="请求数据无效", errors=details), 400

    @app.errorhandler(ValueError)
    def handle_value_error(error: ValueError):
        return jsonify(code=400, message=str(error)), 400

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        status_code = error.code or 500
        return jsonify(code=status_code, message=error.name), status_code

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        app.logger.exception("Unhandled request error (request_id=%s)", g.get("request_id", ""))
        return (
            jsonify(
                code=500,
                message="服务器内部错误",
                request_id=getattr(g, "request_id", ""),
            ),
            500,
        )

    @app.get("/health/live")
    def liveness():
        return jsonify(status="ok")

    @app.get("/health/ready")
    def readiness():
        try:
            with container.db.connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
        except MySQLError:
            app.logger.warning("Readiness check failed (request_id=%s)", g.request_id)
            return jsonify(status="unavailable", request_id=g.request_id), 503
        return jsonify(status="ok")

    return app
