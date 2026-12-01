"""Official Python client for the SocialLens API (https://sociallens.dev)."""
from ._version import __version__
from .client import CACHE_MAX_AGE, COVERAGE, CORE_PLATFORMS, DEFAULT_BASE_URL, PLATFORMS, SocialLens
from .errors import (
    AccountBusyError,
    APIConnectionError,
    APIError,
    AuthenticationError,
    BadRequestError,
    InsufficientCreditsError,
    NotAvailableError,
    PermissionDeniedError,
    RateLimitError,
    SocialLensError,
    SourceUnavailableError,
)

__all__ = [
    "__version__",
    "SocialLens",
    "PLATFORMS",
    "CORE_PLATFORMS",
    "COVERAGE",
    "CACHE_MAX_AGE",
    "DEFAULT_BASE_URL",
    "SocialLensError",
    "APIConnectionError",
    "APIError",
    "BadRequestError",
    "AuthenticationError",
    "InsufficientCreditsError",
    "PermissionDeniedError",
    "AccountBusyError",
    "RateLimitError",
    "NotAvailableError",
    "SourceUnavailableError",
]
