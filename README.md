# CampusDesk (Phases 1-2 of 4)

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

## Phase 2
Put files you want CampusDesk to read in `~/.campusdesk/inbox`. Tools cannot read elsewhere.
Files attached directly in chat bypass scanning and masking.

    python -m campusdesk.vault_cli init          # after login; passphrase cannot be recovered
    python -m campusdesk.vault_cli put FILE      # or ask Claude to store it
    python -m campusdesk.vault_cli get FILE      # decrypts into exports/

- Try: "Scan essay.pdf", "Submit hw.py for Assignment 1", "Export an audit checkpoint".
- Keep checkpoints somewhere off this computer. To compare, copy one into the inbox.
- Masked: emails, Indian-style mobile numbers, roll numbers like 22CS101 or 21B81A05C3
  (override with `CAMPUSDESK_ROLL_PATTERN`). Person names are NOT masked. Usernames are not
  masked, so do not use roll numbers as usernames.
- The scanner is heuristic: it can flag legitimate text (white text on a dark background,
  coursework about "system prompts", some emoji) and can miss cleverly worded attacks.
- Only vault records are encrypted at rest. Grades, schedules and the inbox are not.
- Back up `*.key`: losing them makes receipts unverifiable and masked values unrecoverable.

Data is in `~/.campusdesk`. See docs/ARCHITECTURE.md.
