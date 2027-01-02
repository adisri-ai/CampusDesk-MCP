from datetime import datetime, timedelta, timezone

from icalendar import Calendar, Event

from .domain import Exam, Session


def to_ics(owner: str, exams: list[Exam], sessions: list[Session]) -> str:
    """Times are 'floating', so they show as local time on any calendar."""
    calendar = Calendar()
    calendar.add("prodid", "-//CampusDesk//Study Plan//EN")
    calendar.add("version", "2.0")
    stamp = datetime.now(timezone.utc)

    def add(uid, summary, start, end=None):
        event = Event()
        event.add("uid", f"{uid}-{owner}@campusdesk")
        event.add("dtstamp", stamp)
        event.add("summary", summary)
        event.add("dtstart", start)
        if end:
            event.add("dtend", end)
        calendar.add_component(event)

    for e in exams:
        add(f"exam-{e.subject}-{e.day}".replace(" ", "_"), f"EXAM: {e.subject}", e.day,
            e.day + timedelta(days=1))
    for s in sessions:
        add(f"study-{s.subject}-{s.start:%Y%m%dT%H%M}".replace(" ", "_"),
            f"Study: {s.subject}", s.start, s.start + timedelta(minutes=s.minutes))
    return calendar.to_ical().decode()
