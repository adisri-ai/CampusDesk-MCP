import pytest

from campusdesk.common.errors import AuthError, Forbidden
from campusdesk.common.security import Principal, Role, TokenService

from .conftest import PASSWORD

COURSE = {"semester": 1, "code": "CS1", "credits": 4, "grade": "A"}


def test_login_required(client):
    with pytest.raises(AuthError):
        client.call("academic", "summary", {})


def test_students_are_isolated(client, login):
    alice, bob = login("alice"), login("bob")
    client.call("academic", "record_course", COURSE, alice)
    with pytest.raises(Forbidden):
        client.call("academic", "summary", {"student": "alice"}, bob)
    assert client.call("academic", "summary", {}, bob)["cgpa"] is None


def test_faculty_rules(client, login):
    faculty = login("prof", "faculty")
    student = login("alice")
    with pytest.raises(Forbidden):
        login("mallory", "faculty")
    with pytest.raises(Forbidden):
        client.call("academic", "events", {}, student)
    client.call("academic", "record_course", {**COURSE, "student": "alice"}, faculty)
    event = client.call("academic", "events", {}, faculty)[0]
    assert event["type"] == "grade.recorded" and event["payload"]["actor"] == "prof"


def test_tampered_and_expired_tokens_rejected():
    user = Principal("a", Role.STUDENT)
    good = TokenService("x" * 40, 5)
    for token in (good.issue(user) + "x", TokenService("x" * 40, -1).issue(user)):
        with pytest.raises(AuthError):
            good.verify(token)


def test_lockout(client, login):
    login("alice")
    for _ in range(5):
        with pytest.raises(AuthError):
            client.call("identity", "login", {"username": "alice", "password": "wrong"})
    with pytest.raises(AuthError, match="Too many"):
        client.call("identity", "login", {"username": "alice", "password": PASSWORD})


def test_service_identity_reads_events_but_is_not_a_user(client, settings):
    tokens = TokenService(settings.secret(), 1)
    service = tokens.issue(Principal("audit", Role.SERVICE))
    assert client.call("academic", "events", {}, service) == []
    with pytest.raises(Forbidden):
        client.call("academic", "summary", {"student": "a"}, service)
