"""Spaced-repetition planning: pure and deterministic."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from campusdesk.common.errors import ValidationError

OFFSETS = (1, 3, 7, 14, 21)  # days before the exam
HARD_EXTRA_OFFSET = 2


@dataclass(frozen=True)
class Exam:
    subject: str
    day: date
    difficulty: int = 3


@dataclass(frozen=True)
class Session:
    subject: str
    start: datetime
    minutes: int
    days_before_exam: int


def plan(exams: list[Exam], today: date, daily_minutes: int = 120,
         block_minutes: int = 50, start_hour: int = 18) -> tuple[list[Session], list[dict]]:
    """Return (sessions, unplaced). A full day pushes a session earlier, never later."""
    if not (15 <= block_minutes <= 180 and block_minutes <= daily_minutes <= 720):
        raise ValidationError("Need 15 <= block <= 180 and block <= daily <= 720 minutes.")
    if not 0 <= start_hour <= 23 or start_hour * 60 + daily_minutes + 150 > 1440:
        raise ValidationError("Study blocks would run past midnight; start earlier.")
    wanted = []
    for exam in exams:
        offsets = OFFSETS + ((HARD_EXTRA_OFFSET,) if exam.difficulty >= 4 else ())
        wanted += [(o, -exam.difficulty, exam.day, exam.subject) for o in offsets
                   if exam.day - timedelta(days=o) >= today]
    capacity = daily_minutes // block_minutes
    used: dict[date, list[str]] = {}
    sessions, unplaced = [], []
    for offset, _, exam_day, subject in sorted(wanted):
        day = exam_day - timedelta(days=offset)
        while day >= today and (len(used.get(day, [])) >= capacity or subject in used.get(day, [])):
            day -= timedelta(days=1)
        if day < today:
            unplaced.append({"subject": subject, "days_before_exam": offset})
            continue
        slot = len(used.setdefault(day, []))
        used[day].append(subject)
        start = datetime.combine(day, time(start_hour)) + timedelta(
            minutes=slot * (block_minutes + 10))
        sessions.append(Session(subject, start, block_minutes, (exam_day - day).days))
    return sorted(sessions, key=lambda s: s.start), unplaced
