"""Discovers services: adding a package with app.create_app() is enough."""
import importlib
import pkgutil

from campusdesk import services
from campusdesk.common.config import Settings
from campusdesk.common.rpc import ServiceApp
from campusdesk.common.security import TokenService


def service_names() -> list[str]:
    return sorted(m.name for m in pkgutil.iter_modules(services.__path__) if m.ispkg)


def build_app(name: str, settings: Settings) -> ServiceApp:
    module = importlib.import_module(f"campusdesk.services.{name}.app")
    tokens = TokenService(settings.secret(), settings.token_ttl_minutes)
    return module.create_app(settings, tokens)


def build_all(settings: Settings) -> dict[str, ServiceApp]:
    return {name: build_app(name, settings) for name in service_names()}
