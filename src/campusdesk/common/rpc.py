"""Minimal service framework: named operations, role checks, two transports."""
import inspect
import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Protocol

from .errors import ERRORS, AuthError, DomainError, Forbidden, NotFound, ValidationError
from .security import USER_ROLES, Role, TokenService

log = logging.getLogger("campusdesk")
MAX_BODY = 2_000_000
ANY_ROLE = USER_ROLES


@dataclass(frozen=True)
class Operation:
    handler: Callable[..., Any]
    roles: frozenset[Role] | None  # None means no login required


class ServiceApp:
    def __init__(self, name: str, tokens: TokenService):
        self.name, self._tokens = name, tokens
        self._operations: dict[str, Operation] = {}

    def operation(self, name: str, roles: frozenset[Role] | None = ANY_ROLE):
        def register(handler):
            self._operations[name] = Operation(handler, roles)
            return handler
        return register

    def dispatch(self, op: str, params: dict, token: str | None = None) -> Any:
        operation = self._operations.get(op)
        if operation is None:
            raise NotFound(f"Unknown operation {self.name}.{op}")
        principal = self._tokens.verify(token) if token else None
        if operation.roles is not None:
            if principal is None:
                raise AuthError("Not logged in. Run: campusdesk login")
            if principal.role not in operation.roles:
                raise Forbidden(f"The {principal.role} role cannot do this.")
        try:
            inspect.signature(operation.handler).bind(principal, **params)
        except TypeError as exc:
            raise ValidationError(f"Bad parameters for {op}: {exc}") from exc
        return operation.handler(principal, **params)


class ServiceClient(Protocol):
    def call(self, service: str, op: str, params: dict, token: str | None = None) -> Any: ...


class LocalClient:
    """In-process transport, used by the CLI and tests."""

    def __init__(self, apps: dict[str, ServiceApp]):
        self._apps = apps

    def call(self, service, op, params, token=None):
        return self._apps[service].dispatch(op, params, token)


class HttpClient:
    """Loopback HTTP transport. Ignores proxy settings on purpose."""

    def __init__(self, urls: dict[str, str]):
        self._urls = urls
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(self, service, op, params, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = urllib.request.Request(
            f"{self._urls[service]}/{op}", json.dumps(params).encode(), headers)
        try:
            with self._opener.open(request, timeout=300) as response:
                return json.load(response)["result"]
        except urllib.error.HTTPError as exc:
            body = json.load(exc)
            raise ERRORS.get(body["code"], DomainError)(body["error"]) from None
        except urllib.error.URLError as exc:
            raise DomainError(f"The {service} service is unavailable.") from exc


def make_http_server(app: ServiceApp, port: int = 0) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            try:
                # Requiring JSON blocks simple cross-site requests from browsers.
                if self.headers.get("Content-Type") != "application/json":
                    raise ValidationError("JSON required")
                length = int(self.headers.get("Content-Length", 0))
                if not 0 <= length <= MAX_BODY:
                    raise ValidationError("Request too large")
                params = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(params, dict):
                    raise ValidationError("Parameters must be an object")
                token = self.headers.get("Authorization", "").removeprefix("Bearer ")
                op = self.path.strip("/")
                self._send(200, {"result": app.dispatch(op, params, token or None)})
            except DomainError as exc:
                self._send(400, {"code": exc.code, "error": str(exc)})
            except json.JSONDecodeError:
                self._send(400, {"code": "validation", "error": "Invalid JSON"})
            except Exception:
                log.exception("Unhandled error in %s", app.name)
                self._send(500, {"code": "domain_error", "error": "Internal service error"})

        def _send(self, status: int, body: dict):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
