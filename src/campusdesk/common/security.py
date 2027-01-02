import time
from dataclasses import dataclass
from enum import StrEnum

import jwt

from .errors import AuthError, Forbidden


class Role(StrEnum):
    STUDENT = "student"
    FACULTY = "faculty"
    SERVICE = "service"  # service-to-service calls; never a user account


USER_ROLES = frozenset({Role.STUDENT, Role.FACULTY})
EVENT_READERS = frozenset({Role.FACULTY, Role.SERVICE})


@dataclass(frozen=True)
class Principal:
    username: str
    role: Role


class TokenService:
    def __init__(self, secret: str, ttl_minutes: int):
        self._secret, self._ttl = secret, ttl_minutes * 60

    def issue(self, principal: Principal) -> str:
        now = int(time.time())
        claims = {"sub": principal.username, "role": principal.role.value,
                  "iat": now, "exp": now + self._ttl}
        return jwt.encode(claims, self._secret, algorithm="HS256")

    def verify(self, token: str) -> Principal:
        try:
            claims = jwt.decode(token, self._secret, algorithms=["HS256"],
                                options={"require": ["sub", "role", "exp"]})
            return Principal(claims["sub"], Role(claims["role"]))
        except (jwt.PyJWTError, ValueError) as exc:
            raise AuthError("Session invalid or expired. Run: campusdesk login") from exc


def resolve_subject(principal: Principal, student: str | None) -> str:
    """Whose record is being accessed: students only their own, faculty any."""
    if principal.role is Role.STUDENT:
        if student and student != principal.username:
            raise Forbidden("Students can access only their own records.")
        return principal.username
    if not student:
        raise Forbidden("Faculty must name the student.")
    return student
