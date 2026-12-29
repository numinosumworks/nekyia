#!/usr/bin/env python3
"""Writes docs/tools.md from what the program itself says about its tools.

Use: python3 tools/make-docs.py PROGRAM [--check]

With --check, it changes nothing and fails when the file is not up to date.
"""
import json
import pathlib
import subprocess
import sys

FILE = pathlib.Path(__file__).parent.parent / "docs" / "tools.md"
OWNER = {
    "allow": "Allows a name, such as `*.home.example`. Shows a preview first",
    "disallow": "Takes a name away. Its routes are no longer served. Shows a preview first",
    "https": "Turns HTTPS with certificates from the folder on or off. Shows a preview first",
    "connect": "Reads routes from the k3s on this server, and turns its Traefik off. With `--config`, reads them from the cluster in that kubectl configuration instead, see [clusters](clusters.md). Shows a preview first",
    "resume": "Ends the emergency stop",
    "limit": "Sets how many changes agents can make in an hour",
    "install": "Makes Nekyia a service of the system. `install.sh` runs this",
    "upgrade": "Changes to the version in a signed release file, and back by itself when that one is not healthy. Shows a preview first",
    "rollback": "Goes back to the version before. Shows a preview first",
    "backup": "Copies names, routes, changes and logs into a new folder inside FOLDER, without secrets",
    "restore": "Puts such a copy back. Shows a preview first",
    "uninstall": "Removes Nekyia, and turns Traefik on again if Nekyia turned it off. Shows a preview first",
}


def usage(program, name):
    """The program says how a command is used when it is used wrongly."""
    done = subprocess.run([program, name, "--no-such-option"], capture_output=True, text=True)
    text = json.loads(done.stdout)["cause"]
    assert text.startswith("Use: "), text
    return text[5:].split(" [--socket")[0].split(" [--json")[0]


def tools(program):
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "docs", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ]
    done = subprocess.run([program, "mcp"], input="".join(json.dumps(m) + "\n" for m in messages), capture_output=True, text=True, timeout=30)
    return next(m["result"]["tools"] for m in map(json.loads, done.stdout.splitlines()) if m.get("id") == 2)


def text(program):
    lines = ["# Tools", "", "Made by `tools/make-docs.py` from the program. Do not change it by hand.", "",
             "Agents use the nine tools over MCP, with `nekyia mcp`, or as commands. With `--json`, a command answers with the same JSON as the tool. What each error code means is in [errors.md](errors.md).", "",
             "Changes happen in two steps: the first call shows what will happen and gives a value `confirm`. The same call with that value makes the change. Only `pause` works at once.", "", "## For agents", ""]
    for tool in tools(program):
        lines += [f"### `{tool['name']}`", "", tool["description"], "", "```text", usage(program, tool["name"]), "```", ""]
        fields = tool["inputSchema"].get("properties", {})
        if fields:
            lines += ["| Argument over MCP | Meaning |", "|---|---|"]
            needed = tool["inputSchema"].get("required", [])
            lines += [f"| `{name}`{' (needed)' if name in needed else ''} | {field.get('description', '')} |" for name, field in fields.items()] + [""]
    lines += ["## For the owner", "", "These need `sudo`, and no agent can use them. They are not in the list over MCP.", "", "| Command | What it does |", "|---|---|"]
    lines += [f"| `{usage(program, name)}` | {what} |".replace("on|off", "on\\|off") for name, what in OWNER.items()]
    return "\n".join(lines) + "\n"


new = text(sys.argv[1])
if "--check" in sys.argv:
    if not FILE.exists() or FILE.read_text() != new:
        sys.exit("docs/tools.md is not up to date. Run: python3 tools/make-docs.py target/nekyia")
    print("ok: docs/tools.md is up to date")
else:
    FILE.write_text(new)
