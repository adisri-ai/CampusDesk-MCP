import os
from datetime import date
from typing import Any

from ..context import GatewayContext, annotations


def register(ctx: GatewayContext) -> None:
    def call(op, **params):
        return ctx.call("scheduler", op, **params)

    @ctx.mcp.tool(annotations=annotations(destructive=True, idempotent=True))
    def add_exam(subject: str, exam_date: str, difficulty: int = 3) -> dict[str, Any]:
        """Add or replace an exam. exam_date is YYYY-MM-DD, difficulty 1-5."""
        return call("add_exam", subject=subject, exam_date=exam_date, difficulty=difficulty)

    @ctx.mcp.tool(annotations=annotations(destructive=True))
    def remove_exam(subject: str) -> dict[str, Any]:
        """Remove an exam."""
        return call("remove_exam", subject=subject)

    @ctx.mcp.tool(annotations=annotations(read_only=True))
    def list_exams() -> list[dict[str, Any]]:
        """List saved exams."""
        return call("list_exams")

    @ctx.mcp.tool(annotations=annotations(read_only=True))
    def study_plan(daily_minutes: int = 120, block_minutes: int = 50,
                   start_hour: int = 18) -> dict[str, Any]:
        """Spaced-repetition study blocks for upcoming exams."""
        return call("study_plan", daily_minutes=daily_minutes,
                    block_minutes=block_minutes, start_hour=start_hour)

    @ctx.mcp.tool(annotations=annotations(destructive=True, idempotent=True))
    def export_study_calendar(daily_minutes: int = 120, block_minutes: int = 50,
                              start_hour: int = 18) -> dict[str, Any]:
        """Write the plan and exams to an .ics file in the CampusDesk exports folder.
        Replaces today's earlier export."""
        result = call("export_ics", daily_minutes=daily_minutes,
                      block_minutes=block_minutes, start_hour=start_hour)
        folder = ctx.settings.home / "exports"
        folder.mkdir(exist_ok=True, mode=0o700)
        path = folder / f"study-{result['owner']}-{date.today()}.ics"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", newline="") as handle:
            handle.write(result.pop("ics"))
        return {**result, "file": str(path)}

    @ctx.mcp.prompt()
    def plan_my_exams() -> str:
        """Guided exam preparation."""
        return ("List my exams, build my study plan, point out any sessions that did not "
                "fit, and ask before exporting the calendar.")
