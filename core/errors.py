from __future__ import annotations

from flask import jsonify


class APIError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def error_response(status: int, code: str, message: str):
    return jsonify({"error": {"code": code, "message": message}}), status


def bad_request(message: str, code: str = "invalid_request") -> APIError:
    return APIError(400, code, message)


def not_found(message: str = "Endpoint not found") -> APIError:
    return APIError(404, "not_found", message)
