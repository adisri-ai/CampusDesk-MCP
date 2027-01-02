from datetime import date, timedelta

import pytest

from campusdesk.common.errors import ValidationError
from campusdesk.services.academic import domain
from campusdesk.services.scheduler.domain import Exam, plan

TODAY = date(2027, 1, 4)


def test_gpa_is_credit_weighted():
    courses = [domain.make_course(1, "a", 4, "O"), domain.make_course(1, "b", 2, "B+")]
    assert domain.gpa(courses) == pytest.approx(9.0)
    assert domain.gpa([]) is None


def test_required_average():
    courses = [domain.make_course(1, "a", 20, 8)]
    assert domain.required_average(courses, 8.5, 20)["required_grade_point"] == 9.0
    assert not domain.required_average(courses, 9.5, 20)["achievable"]


@pytest.mark.parametrize("attended,held,can_miss,must", [
    (30, 40, 0, 0), (36, 40, 8, 0), (20, 40, 0, 40), (0, 0, 0, 0)])
def test_attendance_boundaries(attended, held, can_miss, must):
    result = domain.attendance_status(attended, held, 75)
    assert (result["can_miss"], result["must_attend"]) == (can_miss, must)


def test_hundred_percent_unreachable():
    assert domain.attendance_status(9, 10, 100)["must_attend"] is None


@pytest.mark.parametrize("grade", ["Z", "11", "nan", -1])
def test_bad_grades_rejected(grade):
    with pytest.raises(ValidationError):
        domain.to_points(grade)


def test_plan_respects_capacity_and_exam_dates():
    exams = [Exam(s, TODAY + timedelta(days=10), 5) for s in ("OS", "DBMS", "CN")]
    sessions, _ = plan(exams, TODAY, daily_minutes=100, block_minutes=50)
    days = [s.start.date() for s in sessions]
    assert sessions and max(days.count(d) for d in days) <= 2
    assert all(TODAY <= d < TODAY + timedelta(days=10) for d in days)


def test_plan_reports_what_does_not_fit():
    exams = [Exam(s, TODAY + timedelta(days=1)) for s in ("A", "B")]
    sessions, unplaced = plan(exams, TODAY, daily_minutes=50, block_minutes=50)
    assert len(sessions) == 1 and len(unplaced) == 1
