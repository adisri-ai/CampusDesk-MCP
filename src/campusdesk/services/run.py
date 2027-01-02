"""Run one service as its own process: python -m campusdesk.services.run NAME"""
import os
import sys
import threading

from campusdesk.common.config import Settings
from campusdesk.common.rpc import make_http_server
from campusdesk.services.registry import build_app


def main() -> None:
    server = make_http_server(build_app(sys.argv[1], Settings.load()))
    print(server.server_address[1], flush=True)

    def exit_with_parent():
        sys.stdin.read()  # returns at EOF, when the parent goes away
        os._exit(0)

    threading.Thread(target=exit_with_parent, daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    main()
