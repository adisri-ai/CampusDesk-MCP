import pytest

from campusdesk.common.config import Settings
from campusdesk.common.rpc import LocalClient
from campusdesk.services.registry import build_all

PASSWORD = "correct-horse-battery"


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("CAMPUSDESK_HOME", str(tmp_path))
    return Settings.load()


@pytest.fixture
def client(settings):
    return LocalClient(build_all(settings))


@pytest.fixture
def login(client):
    def make(name, role="student", token=None):
        creds = {"username": name, "password": PASSWORD}
        client.call("identity", "register", {**creds, "role": role}, token)
        return client.call("identity", "login", creds)["token"]
    return make
