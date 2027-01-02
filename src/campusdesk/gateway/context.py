from dataclasses import dataclass, field
from typing import Any, Protocol

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations

from campusdesk.common.config import Settings
from campusdesk.common.errors import DomainError
from campusdesk.common.rpc import ServiceClient
from campusdesk.common.session import SessionStore


class Middleware(Protocol):
    order: int

    def process(self, operation: str, data: Any) -> Any: ...


def annotations(*, read_only=False, destructive=False, idempotent=False,
                open_world=False) -> ToolAnnotations:
    return ToolAnnotations(read_only_hint=read_only, destructive_hint=destructive,
                           idempotent_hint=idempotent or read_only, open_world_hint=open_world)


@dataclass
class GatewayContext:
    mcp: MCPServer
    client: ServiceClient
    settings: Settings
    session: SessionStore
    middleware: list[Middleware] = field(default_factory=list)

    def call(self, service: str, op: str, **params) -> Any:
        """The single path from a tool to a service: auth, errors, output filters."""
        params = {k: v for k, v in params.items() if v is not None}
        try:
            data = self.client.call(service, op, params, self.session.token())
            for step in self.middleware:
                data = step.process(f"{service}.{op}", data)
        except DomainError as exc:
            raise ToolError(str(exc)) from None
        return data
