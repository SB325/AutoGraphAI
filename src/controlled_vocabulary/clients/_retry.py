"""Shared retry policy for HTTP calls (requests + exponential backoff)."""
import backoff
import requests


def _giveup(exc: Exception) -> bool:
    """Do not retry client errors, except timeouts (408) and rate limits (429)."""
    response = getattr(exc, "response", None)
    if response is None:
        return False
    return 400 <= response.status_code < 500 and response.status_code not in (408, 429)


def http_retry(max_tries: int = 5):
    """Decorator retrying requests exceptions with exponential backoff and jitter."""
    return backoff.on_exception(
        backoff.expo,
        requests.exceptions.RequestException,
        max_tries=max_tries,
        giveup=_giveup,
    )
