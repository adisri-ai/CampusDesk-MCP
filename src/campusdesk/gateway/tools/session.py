from typing import Any

from ..context import GatewayContext, annotations


def register(ctx: GatewayContext) -> None:
    @ctx.mcp.tool(annotations=annotations(read_only=True))
    def whoami() -> dict[str, Any]:
        """Show the logged-in user and role."""
        return ctx.call("identity", "whoami")
