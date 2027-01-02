import ast
import asyncio
from datetime import date, timedelta
from pathlib import Path

from mcp import Client

from campusdesk.common.session import SessionStore
from campusdesk.gateway.launcher import ServiceCluster
from campusdesk.gateway.server import build_server


def run(server, action):
    async def main():
        async with Client(server) as mcp:
            return await action(mcp)
    return asyncio.run(main())


def test_every_tool_is_annotated(client, settings):
    tools = run(build_server(client, settings), lambda m: m.list_tools()).tools
    assert len(tools) >= 13
    for tool in tools:
        assert tool.annotations.read_only_hint is not None
        assert tool.annotations.destructive_hint is not None


def test_end_to_end_over_real_service_processes(settings, login):
    """MCP client -> gateway -> HTTP -> service processes -> SQLite."""
    SessionStore(settings).save(login("alice"))
    exam = {"subject": "os", "exam_date": str(date.today() + timedelta(days=20))}

    async def flow(mcp):
        assert not (await mcp.call_tool("add_exam", exam)).is_error
        export = await mcp.call_tool("export_study_calendar", {})
        denied = await mcp.call_tool("academic_summary", {"student": "bob"})
        return export, denied

    with ServiceCluster() as http:
        export, denied = run(build_server(http, settings), flow)
    text = Path(export.structured_content["file"]).read_text()
    assert "BEGIN:VCALENDAR" in text and "EXAM: OS" in text
    assert denied.is_error and "own records" in denied.content[0].text


def test_services_do_not_import_each_other():
    root = Path(__file__).parents[1] / "src/campusdesk/services"
    for package in (p for p in root.iterdir() if (p / "app.py").exists()):
        for source in package.glob("*.py"):
            for node in ast.walk(ast.parse(source.read_text())):
                if isinstance(node, ast.ImportFrom) and node.module:
                    assert not node.module.startswith("campusdesk.services"), source
