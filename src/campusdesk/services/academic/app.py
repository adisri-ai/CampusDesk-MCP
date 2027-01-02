from campusdesk.common.errors import NotFound, ValidationError
from campusdesk.common.rpc import ServiceApp
from campusdesk.common.security import EVENT_READERS, resolve_subject

from . import domain
from .repository import AcademicRepository


def create_app(settings, tokens) -> ServiceApp:
    app = ServiceApp("academic", tokens)
    repo = AcademicRepository(settings.home / "academic.db")

    @app.operation("record_course")
    def record_course(principal, semester: int, code: str, credits: float,
                      grade: str, student: str | None = None):
        subject = resolve_subject(principal, student)
        course = domain.make_course(semester, code, credits, grade)
        repo.save_course(subject, course, principal.username)
        return {"student": subject, **vars(course)}

    @app.operation("delete_course")
    def delete_course(principal, semester: int, code: str, student: str | None = None):
        subject = resolve_subject(principal, student)
        if not repo.delete_course(subject, semester, code.strip().upper(), principal.username):
            raise NotFound("No such course record.")
        return {"deleted": True}

    @app.operation("summary")
    def summary(principal, student: str | None = None):
        subject = resolve_subject(principal, student)
        courses = repo.courses(subject)
        semesters = {}
        for c in courses:
            semesters.setdefault(c.semester, []).append(c)
        cgpa = domain.gpa(courses)
        return {"student": subject, "cgpa": None if cgpa is None else round(cgpa, 2),
                "sgpa": {str(k): round(domain.gpa(v), 2) for k, v in semesters.items()},
                "credits": sum(c.credits for c in courses),
                "courses": [vars(c) for c in courses]}

    @app.operation("required_grade")
    def required_grade(principal, target_cgpa: float, remaining_credits: float,
                       student: str | None = None):
        courses = repo.courses(resolve_subject(principal, student))
        return domain.required_average(courses, target_cgpa, remaining_credits)

    @app.operation("simulate")
    def simulate(principal, hypothetical: list, student: str | None = None):
        courses = repo.courses(resolve_subject(principal, student))
        merged = {(c.semester, c.code): c for c in courses}
        for item in hypothetical:
            try:
                course = domain.make_course(**item)
            except TypeError:
                raise ValidationError("Each course needs semester, code, credits, grade.") from None
            merged[(course.semester, course.code)] = course
        before, after = domain.gpa(courses), domain.gpa(list(merged.values()))
        return {"current_cgpa": None if before is None else round(before, 2),
                "projected_cgpa": None if after is None else round(after, 2),
                "saved": False}

    @app.operation("set_attendance")
    def set_attendance(principal, subject: str, attended: int, held: int,
                       minimum_pct: float = 75, student: str | None = None):
        owner = resolve_subject(principal, student)
        subject = subject.strip().upper()
        if not subject:
            raise ValidationError("Subject is required.")
        status = domain.attendance_status(attended, held, minimum_pct)
        repo.save_attendance(owner, subject, attended, held, minimum_pct)
        return {"subject": subject, **status}

    @app.operation("attendance_report")
    def attendance_report(principal, student: str | None = None):
        owner = resolve_subject(principal, student)
        return [{"subject": r["subject"],
                 **domain.attendance_status(r["attended"], r["held"], r["minimum"])}
                for r in repo.attendance(owner)]

    @app.operation("events", roles=EVENT_READERS)
    def events(principal, after: int = 0):
        return repo.db.events_after(after)

    return app
