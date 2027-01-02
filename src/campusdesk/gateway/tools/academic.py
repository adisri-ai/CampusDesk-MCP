from typing import Any, TypedDict

from ..context import GatewayContext, annotations


class HypotheticalCourse(TypedDict):
    semester: int
    code: str
    credits: float
    grade: str


def register(ctx: GatewayContext) -> None:
    read = annotations(read_only=True)
    overwrite = annotations(destructive=True, idempotent=True)

    def call(op, **params):
        return ctx.call("academic", op, **params)

    @ctx.mcp.tool(annotations=overwrite)
    def record_course(semester: int, code: str, credits: float, grade: str,
                      student: str | None = None) -> dict[str, Any]:
        """Save or overwrite a course result. grade is O, A+, A, B+, B, C, P, F or 0-10.
        student is for faculty only."""
        return call("record_course", semester=semester, code=code, credits=credits,
                    grade=grade, student=student)

    @ctx.mcp.tool(annotations=overwrite)
    def delete_course(semester: int, code: str, student: str | None = None) -> dict[str, Any]:
        """Delete a saved course result."""
        return call("delete_course", semester=semester, code=code, student=student)

    @ctx.mcp.tool(annotations=read)
    def academic_summary(student: str | None = None) -> dict[str, Any]:
        """SGPA per semester, CGPA and saved courses."""
        return call("summary", student=student)

    @ctx.mcp.tool(annotations=read)
    def required_grade(target_cgpa: float, remaining_credits: float,
                       student: str | None = None) -> dict[str, Any]:
        """Average grade point needed on remaining credits to reach a target CGPA."""
        return call("required_grade", target_cgpa=target_cgpa,
                    remaining_credits=remaining_credits, student=student)

    @ctx.mcp.tool(annotations=read)
    def simulate_cgpa(hypothetical: list[HypotheticalCourse],
                      student: str | None = None) -> dict[str, Any]:
        """Project the CGPA with hypothetical results. Nothing is saved."""
        return call("simulate", hypothetical=hypothetical, student=student)

    @ctx.mcp.tool(annotations=overwrite)
    def set_attendance(subject: str, attended: int, held: int, minimum_pct: float = 75,
                       student: str | None = None) -> dict[str, Any]:
        """Save attendance totals for a subject and show the buffer."""
        return call("set_attendance", subject=subject, attended=attended, held=held,
                    minimum_pct=minimum_pct, student=student)

    @ctx.mcp.tool(annotations=read)
    def attendance_report(student: str | None = None) -> list[dict[str, Any]]:
        """Classes that can be missed or must be attended, per subject."""
        return call("attendance_report", student=student)

    @ctx.mcp.resource("campusdesk://grading-scale")
    def grading_scale() -> str:
        """The grading scale used in calculations."""
        return "O=10, A+=9, A=8, B+=7, B=6, C=5, P=4, F=0. CGPA is credit weighted."
