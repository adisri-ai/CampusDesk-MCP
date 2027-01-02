"""Pure academic rules: no database, no transport."""
import math
from dataclasses import dataclass
from fractions import Fraction

from campusdesk.common.errors import ValidationError

LETTER_POINTS = {"O": 10, "A+": 9, "A": 8, "B+": 7, "B": 6, "C": 5, "P": 4, "F": 0}
MAX_POINT = 10


@dataclass(frozen=True)
class Course:
    semester: int
    code: str
    credits: float
    points: float


def to_points(grade: str | float) -> float:
    text = str(grade).strip().upper()
    if text in LETTER_POINTS:
        return float(LETTER_POINTS[text])
    try:
        value = float(text)
    except ValueError:
        raise ValidationError(f"Unknown grade {grade!r}.") from None
    if not 0 <= value <= MAX_POINT:
        raise ValidationError("Grade points must be between 0 and 10.")
    return value


def make_course(semester: int, code: str, credits: float, grade: str | float) -> Course:
    code = str(code).strip().upper()
    if not 1 <= semester <= 12 or not code or not 0 < credits <= 40:
        raise ValidationError("Need semester 1-12, a course code, and credits in (0, 40].")
    return Course(semester, code, float(credits), to_points(grade))


def gpa(courses: list[Course]) -> float | None:
    credits = sum(c.credits for c in courses)
    return sum(c.credits * c.points for c in courses) / credits if credits else None


def required_average(courses: list[Course], target: float, remaining_credits: float) -> dict:
    """Average grade point needed on the remaining credits to reach the target CGPA."""
    if not 0 <= target <= MAX_POINT or not remaining_credits > 0:
        raise ValidationError("Target must be 0-10 and remaining credits positive.")
    done = sum(c.credits for c in courses)
    earned = sum(c.credits * c.points for c in courses)
    needed = (target * (done + remaining_credits) - earned) / remaining_credits
    return {"required_grade_point": math.ceil(max(needed, 0) * 100 - 1e-9) / 100,
            "achievable": needed <= MAX_POINT + 1e-9,
            "best_possible_cgpa": round((earned + MAX_POINT * remaining_credits)
                                        / (done + remaining_credits), 2)}


def attendance_status(attended: int, held: int, minimum_pct: float = 75) -> dict:
    if not 0 <= attended <= held or not 0 < minimum_pct <= 100:
        raise ValidationError("Need 0 <= attended <= held and minimum in (0, 100].")
    minimum = Fraction(str(minimum_pct)) / 100  # exact: no float error at 75.00%
    can_miss, must_attend = 0, 0
    if attended >= minimum * held:
        can_miss = math.floor(attended / minimum - held)
    elif minimum == 1:
        must_attend = None  # 100% can no longer be reached
    else:
        must_attend = math.ceil((minimum * held - attended) / (1 - minimum))
    return {"attended": attended, "held": held, "minimum_pct": minimum_pct,
            "percentage": round(100 * attended / held, 2) if held else None,
            "can_miss": can_miss, "must_attend": must_attend}
