"""Read a JSON object. Generation routes may omit the body to use defaults."""

from flask import request
from werkzeug.exceptions import BadRequest


def parse_json_request() -> dict:
    if not request.get_data():
        return {}
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise BadRequest("Expected a JSON object")
    return data
