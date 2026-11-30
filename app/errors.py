"""Domain exceptions and their HTTP mapping."""
from __future__ import annotations


class DomainError(Exception):
    """Base class for expected business-rule failures."""

    status_code = 400
    code = "bad_request"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    status_code = 404
    code = "not_found"


class NoAvailabilityError(DomainError):
    """No qualified technician and/or free bay for the requested window."""

    status_code = 409
    code = "no_availability"


class ValidationError(DomainError):
    status_code = 400
    code = "validation_error"
