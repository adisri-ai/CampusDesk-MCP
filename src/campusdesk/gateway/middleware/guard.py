"""Mask PII and withhold injection text in every tool result. Fails closed."""


class Guard:
    order = 90

    def __init__(self, ctx):
        self._ctx = ctx

    def process(self, operation, data):
        return self._ctx.client.call("guard", "redact", {"data": data},
                                     self._ctx.session.token())


def create(ctx) -> Guard:
    return Guard(ctx)
