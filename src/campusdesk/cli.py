"""Account commands, so passwords never pass through the chat."""
import argparse
import getpass
import json
import sys

from campusdesk.common.config import Settings
from campusdesk.common.errors import DomainError
from campusdesk.common.rpc import LocalClient
from campusdesk.common.session import SessionStore
from campusdesk.services.registry import build_app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="campusdesk")
    commands = parser.add_subparsers(dest="command", required=True)
    register = commands.add_parser("register", help="create an account")
    register.add_argument("username")
    register.add_argument("--role", choices=["student", "faculty"], default="student")
    commands.add_parser("login", help="start a session").add_argument("username")
    commands.add_parser("logout")
    commands.add_parser("whoami")
    commands.add_parser("config", help="print Claude Desktop configuration")
    args = parser.parse_args(argv)

    settings = Settings.load()
    session = SessionStore(settings)
    try:
        if args.command == "config":
            print(json.dumps({"mcpServers": {"campusdesk": {
                "command": sys.executable, "args": ["-m", "campusdesk.gateway"],
                "env": {"CAMPUSDESK_HOME": str(settings.home),
                        "CAMPUSDESK_TOKEN_TTL": str(settings.token_ttl_minutes)}}}}, indent=2))
            return 0
        if args.command == "logout":
            session.clear()
            print("Logged out.")
            return 0
        client = LocalClient({"identity": build_app("identity", settings)})
        if args.command == "register":
            password = getpass.getpass("New password (10+ characters): ")
            if password != getpass.getpass("Repeat password: "):
                raise DomainError("Passwords do not match.")
            params = {"username": args.username, "password": password, "role": args.role}
            # A faculty session authorises creating further faculty accounts.
            token = session.token() if args.role == "faculty" else None
            client.call("identity", "register", params, token)
            print(f"Created {args.role} account {args.username}.")
        elif args.command == "login":
            params = {"username": args.username, "password": getpass.getpass()}
            result = client.call("identity", "login", params)
            session.save(result["token"])
            print(f"Logged in as {args.username} ({result['role']}) "
                  f"for {settings.token_ttl_minutes} minutes.")
        else:
            user = client.call("identity", "whoami", {}, session.token())
            print(f"{user['username']} ({user['role']})")
    except DomainError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
