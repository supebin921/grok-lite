"""Error types for grok-lite.

The API key is never included in any error message.
"""


class GrokError(Exception):
    """Base error for all grok-lite failures."""

    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class APIError(GrokError):
    """A generic non-2xx response from the Grok API."""


class AuthenticationError(GrokError):
    """HTTP 401 — the API key is missing or invalid."""


class PermissionError(GrokError):
    """HTTP 403 — the key / account has no permission for this resource."""


class ModelNotFoundError(GrokError):
    """HTTP 404 — unknown model (or unknown endpoint)."""


class RateLimitError(GrokError):
    """HTTP 429 — rate limited. ``retry_after`` is in seconds, if given."""

    def __init__(self, message, status_code=429, retry_after=None):
        super().__init__(message, status_code=status_code)
        self.retry_after = retry_after
