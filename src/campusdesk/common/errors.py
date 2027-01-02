class DomainError(Exception):
    """An expected failure whose message is safe to show to the user."""
    code = "domain_error"


class ValidationError(DomainError):
    code = "validation"


class AuthError(DomainError):
    code = "unauthenticated"


class Forbidden(DomainError):
    code = "forbidden"


class NotFound(DomainError):
    code = "not_found"


ERRORS = {c.code: c for c in (DomainError, ValidationError, AuthError, Forbidden, NotFound)}
