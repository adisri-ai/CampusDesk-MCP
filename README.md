# CampusDesk (Phase 1 of 4)

Needs Python 3.11+.

    python -m venv .venv
    source .venv/bin/activate          # Windows: .venv\Scripts\activate
    pip install -e ".[dev]"
    pytest

## Create an account (in your terminal, never in chat)
    python -m campusdesk.cli register asha
    python -m campusdesk.cli login asha
Faculty: add `--role faculty`. Create the first faculty account yourself; later ones need
a faculty login. Sessions last 60 minutes (`CAMPUSDESK_TOKEN_TTL`).

## MCP Inspector (needs Node.js)
    npx @modelcontextprotocol/inspector /full/path/to/.venv/bin/python -m campusdesk.gateway

## Claude Desktop
1. `python -m campusdesk.cli config`
2. In Claude Desktop: Settings > Desktop app > Manage (next to Extensions) >
   Local MCP servers > Edit config. Merge the printed `mcpServers` entry.
3. Quit Claude Desktop fully and reopen it.

## Try
- "I have 32 of 45 classes in DBMS. Where do I stand?"
- "What do I need over 60 remaining credits to reach 8.5 CGPA?"
- "Add my OS exam on 2027-02-10 and export a study calendar."

Data is in `~/.campusdesk` (not encrypted until Phase 2). See docs/ARCHITECTURE.md.
