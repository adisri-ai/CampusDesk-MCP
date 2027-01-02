"""For MCP Inspector: mcp dev inspector_entry.py (runs services in-process)."""
from campusdesk.common.config import Settings
from campusdesk.common.rpc import LocalClient
from campusdesk.gateway.server import build_server
from campusdesk.services.registry import build_all

settings = Settings.load()
mcp = build_server(LocalClient(build_all(settings)), settings)
