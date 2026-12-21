from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler


class ApiError(APIException):
    """Raise with an explicit code, message and HTTP status."""

    def __init__(self, code, message, status_code=status.HTTP_400_BAD_REQUEST):
        self.status_code = status_code
        self.error_code = code
        super().__init__(detail=message, code=code)


def error_body(code, message):
    return {"error": {"code": code, "message": message}}


def _first_message(detail):
    if isinstance(detail, list) and detail:
        return _first_message(detail[0])
    if isinstance(detail, dict) and "detail" in detail:
        return str(detail["detail"])
    if isinstance(detail, dict) and detail:
        field, value = next(iter(detail.items()))
        message = _first_message(value)
        return message if field == "non_field_errors" else f"{field}: {message}"
    return str(detail)


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, ApiError):
        code = exc.error_code
    elif isinstance(exc, ValidationError):
        code = "validation_error"
    elif isinstance(exc, APIException):
        code = exc.default_code
    else:
        code = "error"

    message = _first_message(exc.detail)
    return Response(error_body(code, message), status=response.status_code, headers=_auth_headers(response))


def _auth_headers(response):
    headers = {}
    for name in ("WWW-Authenticate", "Retry-After"):
        if name in response:
            headers[name] = response[name]
    return headers
