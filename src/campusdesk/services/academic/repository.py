from campusdesk.common.db import Database

from .domain import Course

SCHEMA = """
CREATE TABLE IF NOT EXISTS courses(student TEXT, semester INTEGER, code TEXT,
  credits REAL, points REAL, PRIMARY KEY(student, semester, code));
CREATE TABLE IF NOT EXISTS attendance(student TEXT, subject TEXT, attended INTEGER,
  held INTEGER, minimum REAL, PRIMARY KEY(student, subject));
"""


class AcademicRepository:
    def __init__(self, path):
        self.db = Database(path, SCHEMA)

    def save_course(self, student: str, c: Course, actor: str) -> None:
        with self.db.transaction() as conn:
            conn.execute("INSERT OR REPLACE INTO courses VALUES(?,?,?,?,?)",
                         (student, c.semester, c.code, c.credits, c.points))
            self.db.record_event(conn, "grade.recorded",
                                 {"student": student, "actor": actor, **vars(c)})

    def delete_course(self, student: str, semester: int, code: str, actor: str) -> bool:
        with self.db.transaction() as conn:
            done = conn.execute("DELETE FROM courses WHERE student=? AND semester=? AND code=?",
                                (student, semester, code)).rowcount > 0
            if done:
                self.db.record_event(conn, "grade.deleted", {
                    "student": student, "actor": actor, "semester": semester, "code": code})
        return done

    def courses(self, student: str) -> list[Course]:
        with self.db.transaction() as conn:
            rows = conn.execute("SELECT semester,code,credits,points FROM courses "
                                "WHERE student=? ORDER BY semester,code", (student,)).fetchall()
        return [Course(**dict(r)) for r in rows]

    def save_attendance(self, student, subject, attended, held, minimum) -> None:
        with self.db.transaction() as conn:
            conn.execute("INSERT OR REPLACE INTO attendance VALUES(?,?,?,?,?)",
                         (student, subject, attended, held, minimum))

    def attendance(self, student: str) -> list[dict]:
        with self.db.transaction() as conn:
            rows = conn.execute("SELECT subject,attended,held,minimum FROM attendance "
                                "WHERE student=? ORDER BY subject", (student,)).fetchall()
        return [dict(r) for r in rows]
