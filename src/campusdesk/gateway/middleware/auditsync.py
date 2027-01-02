"""After each tool call, copy new service events into the Merkle log."""
import logging

from campusdesk.common.errors import DomainError, NotFound
from campusdesk.common.security import Principal, Role, TokenService
from campusdesk.services.registry import service_names


def sync(ctx) -> None:
    tokens = TokenService(ctx.settings.secret(), 1)
    token = tokens.issue(Principal("auditsync", Role.SERVICE))
    for source in service_names():
        if source == "audit":
            continue
        while True:
            after = ctx.client.call("audit", "cursor", {"source": source}, token)
            try:
                events = ctx.client.call(source, "events", {"after": after}, token)
            except NotFound:
                break  # this service publishes no events
            if not events:
                break
            ctx.client.call("audit", "append", {"source": source, "events": events}, token)


class AuditSync:
    order = 10

    def __init__(self, ctx):
        self._ctx = ctx

    def process(self, operation, data):
        try:
            sync(self._ctx)
        except DomainError:
            # The change already happened; events stay queued for the next sync.
            logging.getLogger("campusdesk").exception("Audit sync failed")
        return data


def create(ctx) -> AuditSync:
    return AuditSync(ctx)
