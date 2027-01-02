from typing import Any


class ApiError(Exception):
    """Never answer 502 or 504: Cloudflare puts its own page in their place, and the shopper does not see the message."""

    def __init__(self, status: int, code: str, message: str, details: Any = None, headers: dict[str, str] | None = None):
        super().__init__(message)
        self.status, self.code, self.message, self.details, self.headers = status, code, message, details, headers


def not_found(what: str = "That item") -> ApiError:
    return ApiError(404, "not_found", f"{what} could not be found.")
