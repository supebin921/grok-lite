"""grok-lite: a lightweight, stdlib-only Python SDK for the xAI Grok API.

No third-party dependencies. All HTTP is done with :mod:`urllib`.
"""

from .client import DEFAULT_MODEL, SUPPORTED_MODELS, GrokClient
from .async_client import AsyncGrokClient
from .errors import (
    APIError,
    AuthenticationError,
    GrokError,
    ModelNotFoundError,
    PermissionError,
    RateLimitError,
)

__version__ = "0.1.0"

__all__ = [
    "GrokClient",
    "AsyncGrokClient",
    "GrokError",
    "APIError",
    "AuthenticationError",
    "PermissionError",
    "ModelNotFoundError",
    "RateLimitError",
    "DEFAULT_MODEL",
    "SUPPORTED_MODELS",
    "__version__",
]
