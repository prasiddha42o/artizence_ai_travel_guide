from django.core.exceptions import PermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler


class ApiError(exceptions.APIException):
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
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, PermissionDenied):
        exc = exceptions.PermissionDenied()

    response = exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, ApiError):
        code = exc.error_code
    elif isinstance(exc, exceptions.ValidationError):
        code = "validation_error"
    else:
        code = exc.default_code

    headers = {name: response[name] for name in ("WWW-Authenticate", "Retry-After") if name in response}
    return Response(error_body(code, _first_message(exc.detail)), status=response.status_code, headers=headers)
