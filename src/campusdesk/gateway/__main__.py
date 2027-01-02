from campusdesk.common.config import Settings

from .launcher import ServiceCluster
from .server import build_server


def main() -> None:
    settings = Settings.load()
    settings.secret()  # create before the services start
    with ServiceCluster() as client:
        build_server(client, settings).run()  # stdio


if __name__ == "__main__":
    main()
