# Step 5: agent interface

**Goal:** agents and the owner manage Nekyia through a socket, with nine tools, MCP and the owner's commands. An agent cannot widen the boundary, turn on HTTPS or lift the stop.

## Decisions

- **Code from Tinctura** (commit 1067579): the socket, the log of changes, the engine for changes, MCP and the report. Each file names where it came from.
- **Every change is a list of files to write,** worked out before anything happens. One function shows it, checks the confirmation, the stop, the limit and who asks, logs it, saves the routes from before it, and writes it. No tool writes a file itself.
- **Who asks** is the user number that the system reports for the connection. The owner is number 0, and nothing in a request can claim that.
- **The owner's commands** `allow`, `disallow` and `https on` and `off` also show first what they do, and need `--confirm`. `resume` and `limit` work at once, as in Tinctura.
- **`expose` tries the new route first** against the real table: is it inside the boundary, does another route have the same name and path, and which requests go somewhere else from now on?
- **Routes made by Nekyia** are files with `HTTPRoute` or `TLSRoute`, `Service` and `EndpointSlice` in the namespace `nekyia`, so they also work in another gateway (L6).
- **`undo` leaves out** a route that is outside the boundary now, and says so. An undo can be undone.
- **During the stop,** changed files are not read, also not after a restart. Then the saved copy is served.
- **Self-repair:** a damaged file that Nekyia made is written again from its last working version, twice an hour at most. The third time it is only reported, as `REPAIR_STOPPED`.
- **`explain`** takes the number from an error page, or a name with a path, and answers from the same table that serves requests.

## Tasks

1. Log of events and changes, the stop, the limit
2. The engine for changes
3. `expose`, `remove`, `undo`
4. `allow`, `disallow`, `https`
5. `status`, `routes`, `explain`, `doctor`, `report`
6. Socket, commands and MCP
7. `tools/agent-test.py`: an agent that tries to get around everything

## End check

`python3 tools/agent-test.py target/nekyia` passes. In a container, it runs as an ordinary user and as the owner.
