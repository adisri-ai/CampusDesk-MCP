from datetime import date

from campusdesk.common.db import Database
from campusdesk.common.errors import NotFound, ValidationError
from campusdesk.common.rpc import ServiceApp
from campusdesk.common.security import Role

from . import domain
from .calendar import to_ics

SCHEMA = """CREATE TABLE IF NOT EXISTS exams(student TEXT, subject TEXT, day TEXT,
  difficulty INTEGER, PRIMARY KEY(student, subject));"""
STUDENT = frozenset({Role.STUDENT})


def create_app(settings, tokens) -> ServiceApp:
    app = ServiceApp("scheduler", tokens)
    db = Database(settings.home / "scheduler.db", SCHEMA)

    def exams_of(student: str) -> list[domain.Exam]:
        with db.transaction() as conn:
            rows = conn.execute("SELECT subject,day,difficulty FROM exams WHERE student=? "
                                "ORDER BY day,subject", (student,)).fetchall()
        return [domain.Exam(r["subject"], date.fromisoformat(r["day"]), r["difficulty"])
                for r in rows]

    def as_dict(exam):
        return {"subject": exam.subject, "date": exam.day.isoformat(),
                "difficulty": exam.difficulty}

    def build(principal, options):
        exams = [e for e in exams_of(principal.username) if e.day >= date.today()]
        if not exams:
            raise NotFound("Add an upcoming exam first.")
        try:
            sessions, unplaced = domain.plan(exams, date.today(), **options)
        except TypeError:
            raise ValidationError("Unknown planning option.") from None
        return exams, sessions, unplaced

    @app.operation("add_exam", roles=STUDENT)
    def add_exam(principal, subject: str, exam_date: str, difficulty: int = 3):
        subject = subject.strip().upper()
        try:
            day = date.fromisoformat(exam_date)
        except ValueError:
            raise ValidationError("Date must be YYYY-MM-DD.") from None
        if not 0 < len(subject) <= 60 or not 1 <= difficulty <= 5 or day < date.today():
            raise ValidationError("Need a subject, difficulty 1-5 and a date not in the past.")
        with db.transaction() as conn:
            conn.execute("INSERT OR REPLACE INTO exams VALUES(?,?,?,?)",
                         (principal.username, subject, day.isoformat(), difficulty))
        return as_dict(domain.Exam(subject, day, difficulty))

    @app.operation("remove_exam", roles=STUDENT)
    def remove_exam(principal, subject: str):
        with db.transaction() as conn:
            count = conn.execute("DELETE FROM exams WHERE student=? AND subject=?",
                                 (principal.username, subject.strip().upper())).rowcount
        if not count:
            raise NotFound("No such exam.")
        return {"deleted": True}

    @app.operation("list_exams", roles=STUDENT)
    def list_exams(principal):
        return [as_dict(e) for e in exams_of(principal.username)]

    @app.operation("study_plan", roles=STUDENT)
    def study_plan(principal, daily_minutes: int = 120, block_minutes: int = 50,
                   start_hour: int = 18):
        _, sessions, unplaced = build(principal, {"daily_minutes": daily_minutes,
                                      "block_minutes": block_minutes, "start_hour": start_hour})
        return {"sessions": [{"subject": s.subject, "start": s.start.isoformat(),
                              "minutes": s.minutes, "days_before_exam": s.days_before_exam}
                             for s in sessions], "unplaced": unplaced}

    @app.operation("export_ics", roles=STUDENT)
    def export_ics(principal, daily_minutes: int = 120, block_minutes: int = 50,
                   start_hour: int = 18):
        exams, sessions, unplaced = build(principal, {"daily_minutes": daily_minutes,
                                          "block_minutes": block_minutes,
                                          "start_hour": start_hour})
        return {"owner": principal.username, "sessions": len(sessions),
                "unplaced": unplaced, "ics": to_ics(principal.username, exams, sessions)}

    return app
