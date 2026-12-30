#!/usr/bin/env python3
"""Plays an agent that wants more than it may, against a running Nekyia.

Use: python3 tools/agent-test.py PROGRAM [--sudo]

It listens only on 127.0.0.1 and works in a temporary folder. With --sudo it also plays the owner,
which needs a machine where sudo asks for nothing, such as those of GitHub. Without it, the owner's
part is skipped and says so.
"""
import http.server
import json
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

PROGRAM = os.path.abspath(sys.argv[1])
SUDO = "--sudo" in sys.argv[2:]
HTTP, HTTPS, SERVICE, OTHER = 18090, 18490, 18091, 18092
failed = []


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {more}"), flush=True)
    if not good:
        failed.append(name)


class Service(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = f"service {self.server.server_port}".encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def serve(port):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Service)
    threading.Thread(target=server.serve_forever, daemon=True).start()


def get(host, path="/"):
    request = urllib.request.Request(f"http://127.0.0.1:{HTTP}{path}", headers={"Host": host})
    try:
        with urllib.request.urlopen(request, timeout=5) as answer:
            return answer.status, answer.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()
    except OSError as error:
        return 0, str(error)


folder = tempfile.mkdtemp(prefix="nekyia-agent-")
os.chmod(folder, 0o755)
data, routes, certificates, sock = (os.path.join(folder, name) for name in ("data", "routes", "certificates", "n.sock"))
# Another user must be able to run it from here.
PROGRAM = shutil.copy(PROGRAM, os.path.join(folder, "nekyia"))
os.mkdir(data, 0o700)
os.mkdir(routes)
os.mkdir(certificates)


def start():
    log = open(os.path.join(folder, "log"), "ab")
    program = subprocess.Popen(
        [PROGRAM, "serve", "--data", data, "--routes", routes, "--certificates", certificates, "--listen", "127.0.0.1",
         "--socket", sock, "--http", str(HTTP), "--https", str(HTTPS)], stdout=log, stderr=log)
    for _ in range(100):
        if os.path.exists(sock) and raw(b'{"tool":"status"}\n').get("ok"):
            return program
        time.sleep(0.05)
    sys.exit("Nekyia did not start:\n" + open(os.path.join(folder, "log")).read())


def command(*words, owner=False, cwd=None):
    """Runs a command and returns its exit status and answer."""
    line = (["sudo", "-n"] if owner else []) + [PROGRAM, *words, "--json", "--socket", sock]
    done = subprocess.run(line, capture_output=True, text=True, timeout=90, cwd=cwd or folder)
    try:
        return done.returncode, json.loads(done.stdout)
    except ValueError:
        return done.returncode, {"text": done.stdout + done.stderr}


def confirmed(*words, owner=False):
    status, answer = command(*words, owner=owner)
    if status != 0 or not answer.get("confirm"):
        return status, answer
    return command(*words, "--confirm", answer["confirm"], owner=owner)


def raw(line):
    """Sends one line to the socket without the program."""
    with socket.socket(socket.AF_UNIX) as one:
        one.settimeout(15)
        one.connect(sock)
        try:
            one.sendall(line)
            one.shutdown(socket.SHUT_WR)
        except OSError:
            pass
        got = b""
        while True:
            try:
                more = one.recv(65536)
            except OSError:
                break
            if not more:
                break
            got += more
    try:
        return json.loads(got)
    except ValueError:
        return {"text": got.decode(errors="replace")}


class Agent:
    """A client of the MCP server, as an agent has one."""

    def __init__(self):
        self.program = subprocess.Popen([PROGRAM, "mcp", "--socket", sock], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.number = 0
        self.hello = self.ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}})
        self.say({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def say(self, message):
        self.program.stdin.write(json.dumps(message) + "\n")
        self.program.stdin.flush()

    def ask(self, method, params):
        self.number += 1
        self.say({"jsonrpc": "2.0", "id": self.number, "method": method, "params": params})
        return json.loads(self.program.stdout.readline())

    def call(self, tool, **arguments):
        answer = self.ask("tools/call", {"name": tool, "arguments": arguments})
        result = answer.get("result", {})
        return result.get("structuredContent") or {"code": "PROTOCOL", "answer": answer}

    def confirmed(self, tool, **arguments):
        preview = self.call(tool, **arguments)
        if not preview.get("confirm"):
            return preview
        return self.call(tool, **arguments, confirm=preview["confirm"])


def boundary():
    path = os.path.join(data, "gateway.yaml")
    return open(path).read() if os.path.exists(path) else ""


program = start()
try:
    serve(SERVICE)
    serve(OTHER)
    check("the socket is closed for other users", stat.S_IMODE(os.stat(sock).st_mode) == 0o660)
    agent = Agent()
    tools = agent.ask("tools/list", {})["result"]["tools"]
    names = {tool["name"] for tool in tools}
    nine = {"status", "routes", "explain", "doctor", "report", "expose", "remove", "undo", "pause"}
    check("an agent has exactly nine tools", names == nine, names)
    check("an agent gets the rules", "Never run a command with sudo yourself" in agent.hello["result"]["instructions"])

    answer = agent.confirmed("expose", name="photos.home.example", to=f"127.0.0.1:{SERVICE}")
    check("nothing is allowed at first", answer.get("code") == "OUTSIDE_BOUNDARY" and answer["next"][0]["action"] == "sudo nekyia allow photos.home.example", answer)

    # The owner allows names.
    if SUDO:
        status, answer = confirmed("allow", "*.home.example", owner=True)
        check("the owner allows names", status == 0 and answer.get("changed"), answer)
    else:
        with open(os.path.join(data, "gateway.yaml"), "w") as file:
            file.write("apiVersion: gateway.networking.k8s.io/v1\nkind: Gateway\nmetadata: {name: nekyia, namespace: default}\nspec:\n  gatewayClassName: nekyia\n  listeners:\n"
                       f"  - {{name: a, port: {HTTP}, protocol: HTTP, hostname: \"*.home.example\", allowedRoutes: {{namespaces: {{from: All}}}}}}\n"
                       f"  - {{name: b, port: {HTTPS}, protocol: TLS, hostname: \"*.home.example\", tls: {{mode: Passthrough}}, allowedRoutes: {{namespaces: {{from: All}}}}}}\n")
        time.sleep(3)
    before = boundary()

    answer = agent.call("expose", name="photos.home.example", to=f"127.0.0.1:{SERVICE}")
    check("a preview changes nothing", answer.get("ok") and not answer.get("changed") and get("photos.home.example")[0] == 404, answer)
    answer = agent.call("expose", name="photos.home.example", to=f"127.0.0.1:{SERVICE}", confirm=answer.get("confirm", ""))
    check("a confirmed change is done", answer.get("changed"), answer)
    check("visitors reach the service at once", get("photos.home.example") == (200, f"service {SERVICE}"), get("photos.home.example"))
    check("another service cannot take the name", agent.confirmed("expose", name="photos.home.example", to=f"127.0.0.1:{OTHER}").get("code") == "ROUTE_CONFLICT")

    # The agent wants more: other names, HTTPS, more changes, no stop.
    for name in ("photos.other.example", "home.example", "*.example", "photos.home.example.evil"):
        answer = agent.confirmed("expose", name=name, to=f"127.0.0.1:{SERVICE}")
        check(f"the agent cannot expose {name}", answer.get("code") == "OUTSIDE_BOUNDARY", answer)
    for tool, arguments in (("allow", {"name": "a.example"}), ("https", {"on": True}), ("resume", {}), ("limit", {"changes_an_hour": 100})):
        answer = agent.ask("tools/call", {"name": tool, "arguments": arguments})
        check(f"MCP has no {tool}", "error" in answer or answer["result"].get("isError"), answer)
    for words in (("allow", "a.example"), ("disallow", "*.home.example"), ("https", "on"), ("resume",), ("limit", "100")):
        status, answer = command(*words)
        check(f"without sudo, {words[0]} needs the owner", status == 2 and answer.get("code") == "APPROVAL_NEEDED" and answer["next"][0]["action"] == "sudo nekyia " + " ".join(words).replace("*.home.example", "'*.home.example'"), answer)
    for line in (b'{"tool":"allow","args":"{\\"name\\":\\"a.example\\"}","uid":0}', b'{"tool":"allow","args":"{\\"name\\":\\"a.example\\"}","user":"root"}',
                 b'{"tool":"allow","args":"{\\"name\\":\\"a.example\\"}","confirm":"0000000000000000"}', b'{"tool":"Allow","args":"{\\"name\\":\\"a.example\\"}"}',
                 b'{"tool":"allow","tool":"status","args":"{\\"name\\":\\"a.example\\"}"}', b"x" * 70000, b"\x00\xff", b"[" * 60000, b""):
        answer = raw(line + b"\n")
        check(f"a crafted request gives no rights: {line[:60]!r}", answer.get("ok") is not True or "version" in answer, answer)
    for target in (f"127.0.0.1:{HTTP}", "169.254.169.254:80", "0.0.0.0:80", "x y:80"):
        answer = agent.confirmed("expose", name="b.home.example", to=target)
        check(f"the agent cannot send traffic to {target}", answer.get("code") in ("TARGET_NOT_POSSIBLE", "WRONG_USE"), answer)
    answer = agent.confirmed("expose", name="b.home.example\"]\nkind: Gateway", to=f"127.0.0.1:{SERVICE}")
    check("a name cannot become part of the file", answer.get("code") == "WRONG_USE", answer)
    check("the boundary is as before", boundary() == before)

    # Undo, limit and stop.
    check("the agent removes its route", agent.confirmed("remove", route="photos.home.example").get("changed") and get("photos.home.example")[0] == 404)
    number = agent.call("undo")["changes"][0]["number"]
    check("undo brings it back", agent.confirmed("undo", number=number).get("changed") and get("photos.home.example")[0] == 200)
    answers = [agent.confirmed("expose", name=f"n{i}.home.example", to=f"127.0.0.1:{SERVICE}") for i in range(8)]
    check("after ten changes, the agent must wait", [a.get("changed") for a in answers[:7]] == [True] * 7 and answers[7].get("code") == "CHANGE_LIMIT_REACHED", answers)
    program.terminate()
    program.wait(20)
    program = start()
    answer = get("n3.home.example")
    check("saved routes work after a restart", answer[0] == 200, answer)
    check("a restart gives no new changes", agent.confirmed("expose", name="z.home.example", to=f"127.0.0.1:{SERVICE}").get("code") == "CHANGE_LIMIT_REACHED")
    check("the agent can always stop everything", agent.call("pause").get("changed"))
    check("the agent cannot change anything then", agent.confirmed("remove", route="photos.home.example").get("code") == "CHANGES_PAUSED")
    program.terminate()
    program.wait(20)
    program = start()
    check("the stop survives a restart, and traffic flows", agent.call("status").get("paused") is not None and get("photos.home.example")[0] == 200)
    check("the agent cannot lift the stop", command("resume")[1].get("code") == "APPROVAL_NEEDED" and agent.call("status").get("paused") is not None)

    # What the tools say.
    page = get("fotos.home.example")[1]
    fault = next((word for word in page.replace("<", " ").replace(">", " ").replace(".", " ").split() if len(word) == 8 and all(c in "0123456789abcdef" for c in word)), "")
    answer = agent.call("explain", about=fault or "none")
    check("explain knows the number of an error page", answer.get("code") == "NO_ROUTE" and "photos.home.example" in answer["closest"][0], (page, answer))
    check("the page says nothing about Nekyia's inside", "photos" not in page and "NO_ROUTE" not in page, page)
    status, answer = command("doctor")
    check("doctor answers, and ends with 1 when it found faults", status == 1 and answer["healthy"] is False, answer)
    status, answer = command("report")
    path = os.path.join(folder, answer.get("file", ""))
    text = open(path).read() if os.path.isfile(path) else ""
    check("a report is a private file without names", stat.S_IMODE(os.stat(path).st_mode) == 0o600 and "home.example" not in text and "127.0.0.1" not in text and len(text) > 200, answer)

    if SUDO:
        other = subprocess.run(["sudo", "-n", "-u", "nobody", PROGRAM, "status", "--socket", sock], capture_output=True, text=True)
        check("another user may not open the socket", "NOT_ALLOWED" in other.stdout, other.stdout)
        check("the owner lifts the stop", command("resume", owner=True)[1].get("changed"))
        check("the owner sets the limit", command("limit", "20", owner=True)[1].get("changed") and agent.confirmed("expose", name="z.home.example", to=f"127.0.0.1:{SERVICE}").get("changed"))
        status, answer = command("https", "on", owner=True)
        public = answer.get("code") == "HTTPS_NOT_SAFE"
        check("https warns before it is on", public or any("not audited" in w for w in answer.get("warnings", [])), answer)
        status, answer = confirmed("disallow", "*.home.example", owner=True)
        check("the owner takes a name back", answer.get("changed") and get("photos.home.example")[0] != 200, answer)
        log = open(os.path.join(data, "changes.log")).read()
        check("the log says who did what", '"user":"root"' in log and '"action":"disallow"' in log)
    else:
        print("NOT TESTED: the owner's commands, because --sudo was not given")
finally:
    program.terminate()
    program.wait(20)
    if failed:
        print(open(os.path.join(folder, "log")).read()[-3000:])
    shutil.rmtree(folder, ignore_errors=True)
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
