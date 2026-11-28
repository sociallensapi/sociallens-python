"""Exceptions raised by the SocialLens client."""
from __future__ import annotations

from typing import Any, Dict, Optional


class SocialLensError(Exception):
    """Base class for every error raised by this package."""


class APIConnectionError(SocialLensError):
    """The request got no HTTP answer: network error or timeout.

    A read that timed out on your side may still have completed on the server,
    so the client never retries these on its own.
    """


class APIError(SocialLensError):
    """The API answered with an error status. Error statuses are never charged.

    Attributes:
        status: HTTP status code.
        code: the "error" field of the JSON body, for example "rate_limited".
        message: the "message" field of the JSON body.
        body: the decoded JSON body ({} when the body was not JSON).
        retry_after: seconds to wait before a retry, when the API sent it.
    """

    def __init__(
        self,
        message: str,
        *,
        status: int,
        code: Optional[str] = None,
        body: Optional[Dict[str, Any]] = None,
        retry_after: Optional[float] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.body = body or {}
        self.retry_after = retry_after

    def __str__(self) -> str:
        code = f" {self.code}" if self.code else ""
        return f"[{self.status}{code}] {self.message}"


class BadRequestError(APIError):
    """400 bad_request: a parameter is missing or invalid."""


class AuthenticationError(APIError):
    """401 invalid_token: the API key is missing, wrong or revoked."""


class InsufficientCreditsError(APIError):
    """402 no_credits or free_tier_exhausted: no balance left."""


class PermissionDeniedError(APIError):
    """403 email_not_verified: confirm your email before using the API."""


class AccountBusyError(APIError):
    """409 account_busy: another request of this account is in progress."""


class RateLimitError(APIError):
    """429 rate_limited: more than 60 requests per minute on one key."""


class NotAvailableError(APIError):
    """501 platform_not_available: the platform is not offered on this endpoint."""


class SourceUnavailableError(APIError):
    """503 source_unavailable: the network could not be read right now."""


STATUS_TO_ERROR = {
    400: BadRequestError,
    401: AuthenticationError,
    402: InsufficientCreditsError,
    403: PermissionDeniedError,
    409: AccountBusyError,
    429: RateLimitError,
    501: NotAvailableError,
    503: SourceUnavailableError,
}

# Statuses that are safe to retry: the read was not delivered and nothing was charged.
RETRYABLE_STATUSES = (409, 429, 503)
