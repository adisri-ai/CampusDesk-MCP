"""Vault commands that need the passphrase. Run in a terminal, never through chat."""
import argparse
import getpass
import sys

from campusdesk.common.config import Settings
from campusdesk.common.crypto import unb64
from campusdesk.common.errors import DomainError
from campusdesk.common.rpc import LocalClient
from campusdesk.common.session import SessionStore
from campusdesk.gateway.exports import write_export
from campusdesk.services.registry import build_app


def main() -> int:
    parser = argparse.ArgumentParser(prog="campusdesk.vault_cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="create your vault")
    commands.add_parser("list")
    commands.add_parser("put", help="encrypt an inbox file").add_argument("file")
    commands.add_parser("get", help="decrypt into exports/").add_argument("file")
    args = parser.parse_args()

    settings = Settings.load()
    client = LocalClient({"vault": build_app("vault", settings)})
    token = SessionStore(settings).token()

    def call(op, **params):
        return client.call("vault", op, params, token)

    try:
        if args.command == "init":
            first = getpass.getpass("Vault passphrase (12+, cannot be recovered): ")
            if first != getpass.getpass("Repeat: "):
                raise DomainError("Passphrases do not match.")
            call("init", passphrase=first)
            print("Vault created.")
        elif args.command == "list":
            print(*(r["file"] for r in call("list")), sep="\n")
        elif args.command == "put":
            print(call("put", file=args.file)["note"])
        else:
            data = call("open", name=args.file, passphrase=getpass.getpass("Passphrase: "))
            print("Decrypted to", write_export(settings, args.file, unb64(data["data"])))
    except DomainError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
