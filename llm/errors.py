"""Provider-agnostic classification of retryable LLM/embedding errors.

Celery's `autoretry_for` needs concrete exception classes, which would tie the
task layer to one vendor's SDK. Instead tasks ask `is_transient(exc)`, which knows
the throttling/availability errors of every supported provider and walks the
exception chain (LangChain often wraps the SDK error).
"""

from __future__ import annotations

_BEDROCK_TRANSIENT_CODES = {
    "ThrottlingException",
    "TooManyRequestsException",
    "ServiceUnavailableException",
    "InternalServerException",
    "ModelNotReadyException",
    "ModelTimeoutException",
    "RequestTimeout",
}


def _is_groq_transient(exc: BaseException) -> bool:
    try:
        import groq
    except ImportError:
        return False
    return isinstance(
        exc, (groq.RateLimitError, groq.APIConnectionError, groq.APITimeoutError, groq.InternalServerError)
    )


def _is_aws_transient(exc: BaseException) -> bool:
    try:
        from botocore.exceptions import ClientError, ReadTimeoutError
        from botocore.exceptions import ConnectionError as BotoConnectionError
    except ImportError:
        return False
    if isinstance(exc, (BotoConnectionError, ReadTimeoutError)):
        return True
    if isinstance(exc, ClientError):
        return exc.response.get("Error", {}).get("Code") in _BEDROCK_TRANSIENT_CODES
    return False


def is_transient(exc: BaseException | None) -> bool:
    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if _is_groq_transient(exc) or _is_aws_transient(exc) or isinstance(exc, (TimeoutError, ConnectionError)):
            return True
        exc = exc.__cause__ or exc.__context__
    return False
