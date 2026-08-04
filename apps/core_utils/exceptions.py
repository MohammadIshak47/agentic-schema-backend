"""Project-wide DRF exception handling.

Ensures every error response — validation errors, 404s, permission denials,
unhandled exceptions — comes back in one consistent shape the frontend can
rely on: {"detail": "...", "errors": {...} | null}.
"""
import logging

from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)

    if response is None:
        # Unhandled exception (bug, DB error, etc). Log it with context and
        # return a generic 500 instead of leaking a stack trace.
        logger.exception("Unhandled exception in %s", context.get("view"))
        return None

    if isinstance(response.data, dict) and "detail" in response.data and len(response.data) == 1:
        return response

    # Validation errors come back as {"field": ["msg"]} — normalize under "errors".
    detail = response.data.get("detail") if isinstance(response.data, dict) else None
    response.data = {
        "detail": detail or "Request failed.",
        "errors": response.data if detail is None else None,
    }
    return response
