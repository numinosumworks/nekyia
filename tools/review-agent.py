#!/usr/bin/env python3
"""Attempts to get around the agent interface, for the review of step 5.

Use: python3 tools/review-agent.py PROGRAM

It listens only on 127.0.0.1, works in temporary folders and needs openssl. It runs as an ordinary
user, so it never plays the owner: what the owner decides is written into files before the start.
The list these tests come from is in docs/reviews/agent.md. A line with WRONG is a fault.
"""
import http.client
import http.server
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time

PROGRAM = os.path.abspath(sys.argv[1])
HTTP, HTTPS, SERVICE, OTHER = 18790, 18793, 18791, 18792
failed = []


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:600]}"), flush=True)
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


taken = []


def take_raw(listener):
    """A service that keeps the first bytes of each connection."""
    while True:
        one, _ = listener.accept()
        one.settimeout(3)
        try:
            taken.append(one.recv(5))
        except OSError:
            pass
        one.close()


class Nekyia:
    """One running program with its own folder."""

    def __init__(self, limit=None, https=False, prepare=None):
        self.folder = tempfile.mkdtemp(prefix="nekyia-review-")
        self.data, self.routes, self.certificates, self.sock = (os.path.join(self.folder, n) for n in ("data", "routes", "certificates", "n.sock"))
        for path in (self.data, self.routes, self.certificates):
            os.mkdir(path, 0o700)
        lines = [f"  - {{name: a, port: {HTTP}, protocol: HTTP, hostname: \"*.home.example\", allowedRoutes: {{namespaces: {{from: All}}}}}}",
                 f"  - {{name: b, port: {HTTPS}, protocol: TLS, hostname: \"*.home.example\", tls: {{mode: Passthrough}}, allowedRoutes: {{namespaces: {{from: All}}}}}}"]
        if https:
            lines.append(f"  - {{name: c, port: {HTTPS}, protocol: HTTPS, hostname: \"*.home.example\", allowedRoutes: {{namespaces: {{from: All}}}}}}")
        with open(self.data + "/gateway.yaml", "w") as file:
            file.write("apiVersion: gateway.networking.k8s.io/v1\nkind: Gateway\nmetadata: {name: nekyia, namespace: default}\nspec:\n  gatewayClassName: nekyia\n  listeners:\n" + "\n".join(lines) + "\n")
        if limit:
            with open(self.data + "/change-limit.json", "w") as file:
                json.dump({"changes_an_hour": limit}, file)
        if prepare:
            prepare(self)
        self.start()

    def start(self):
        self.log = open(self.folder + "/log", "ab")
        self.program = subprocess.Popen([PROGRAM, "serve", "--data", self.data, "--routes", self.routes, "--certificates", self.certificates, "--listen", "127.0.0.1",
                                         "--socket", self.sock, "--http", str(HTTP), "--https", str(HTTPS)], stdout=self.log, stderr=self.log)
        for _ in range(100):
            if self.program.poll() is not None:
                break
            try:
                socket.create_connection(("127.0.0.1", HTTP), 1).close()
                return
            except OSError:
                time.sleep(0.05)

    def alive(self):
        return self.program.poll() is None

    def text(self):
        return open(self.folder + "/log", errors="replace").read()

    def raw(self, line, timeout=30):
        with socket.socket(socket.AF_UNIX) as one:
            one.settimeout(timeout)
            got = b""
            try:
                one.connect(self.sock)
                one.sendall(line)
                one.shutdown(socket.SHUT_WR)
            except OSError:
                pass
            try:
                while more := one.recv(65536):
                    got += more
            except OSError:
                pass
        try:
            return json.loads(got)
        except ValueError:
            return {"text": got.decode(errors="replace")}

    def call(self, tool, confirm="", **arguments):
        return self.raw(json.dumps({"tool": tool, "args": json.dumps(arguments), "confirm": confirm}).encode() + b"\n")

    def confirmed(self, tool, **arguments):
        preview = self.call(tool, **arguments)
        return self.call(tool, preview["confirm"], **arguments) if preview.get("confirm") else preview

    def command(self, *words):
        done = subprocess.run([PROGRAM, *words, "--socket", self.sock], capture_output=True, timeout=90, cwd=self.folder)
        return done.returncode, done.stdout.decode(errors="replace")

    def stop(self):
        if self.alive():
            self.program.terminate()
            try:
                self.program.wait(20)
            except subprocess.TimeoutExpired:
                self.program.kill()
                self.program.wait()
        self.log.close()
        shutil.rmtree(self.folder, ignore_errors=True)


def get(host, path="/", timeout=8):
    one = http.client.HTTPConnection("127.0.0.1", HTTP, timeout=timeout)
    try:
        one.request("GET", path, headers={"Host": host})
        answer = one.getresponse()
        return answer.status, answer.read().decode()
    except (OSError, http.client.HTTPException) as error:
        return 0, repr(error)
    finally:
        one.close()


def get_sealed(host):
    """What a visitor of https:// gets, and which certificate it saw."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection(("127.0.0.1", HTTPS), 5) as plain, context.wrap_socket(plain, server_hostname=host) as one:
            one.sendall(f"GET / HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n".encode())
            got = b""
            while more := one.recv(65536):
                got += more
            return got.decode(errors="replace")
    except OSError as error:
        return repr(error)


def certificate(folder, end="20270601000000Z"):
    base = folder + "/home"
    work = tempfile.mkdtemp(prefix="nekyia-review-ca-")
    try:
        open(work + "/db", "w").close()
        with open(work + "/conf", "w") as file:
            file.write(f"[ca]\ndefault_ca=c\n[c]\ndatabase={work}/db\nnew_certs_dir={work}\nrand_serial=yes\ndefault_md=sha256\npolicy=p\n[p]\ncommonName=supplied\n")
        with open(work + "/ext", "w") as file:
            file.write("subjectAltName=DNS:*.home.example\n")
        subprocess.run(["openssl", "req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-subj", "/CN=home", "-keyout", work + "/key", "-out", work + "/csr"], check=True, capture_output=True)
        subprocess.run(["openssl", "ca", "-batch", "-notext", "-selfsign", "-config", work + "/conf", "-in", work + "/csr", "-keyfile", work + "/key", "-extfile", work + "/ext",
                        "-startdate", "20250101000000Z", "-enddate", end, "-out", work + "/crt"], check=True, capture_output=True)
        shutil.copy(work + "/key", base + ".key")
        shutil.copy(work + "/crt", base + ".crt")
    finally:
        shutil.rmtree(work)


def controls(text):
    return [hex(ord(c)) for c in text if ord(c) < 32 and c != "\n" or 127 <= ord(c) < 160 or 0x202A <= ord(c) <= 0x202E or 0x2066 <= ord(c) <= 0x2069]


def rights():
    n = Nekyia()
    try:
        before = open(n.data + "/gateway.yaml").read()
        for tool, arguments in (("allow", {"name": "a.example"}), ("disallow", {"name": "*.home.example"}), ("https", {"on": True}), ("https", {"on": False}), ("resume", {}), ("limit", {"changes_an_hour": 100})):
            answer = n.call(tool, "0" * 16, **arguments)
            check(f"an agent cannot {tool} {arguments}", answer.get("code") == "APPROVAL_NEEDED" and answer["next"][0]["action"].startswith("sudo nekyia " + tool), answer)
        for tool in ("connect", "upgrade", "rollback", "ALLOW", "allow ", "resume\\u0000", ""):
            answer = n.raw(b'{"tool":"%s","args":"{}"}\n' % tool.encode())
            check(f"the tool {tool!r} gives no rights", answer.get("ok") is False, answer)
        for line in (b'{"tool":"allow","args":"{\\"name\\":\\"a.example\\",\\"name\\":\\"b.example\\"}"}', b'{"tool":"status","tool":"allow","args":"{\\"name\\":\\"a.example\\"}"}',
                     b'{"tool":"allow","args":{"name":"a.example"}}', b'{"tool":"allow","args":"{\\"name\\":\\"a.example\\"}","owner":true}', b'["allow"]', b'null', b'{"tool":"status","args":"' + b"[" * 60000 + b'"}',
                     b'{"tool":"status","args":"' + b'{\\"a\\":' * 9000 + b'"}', b'{"tool":"explain","args":"{\\"about\\":\\"\xc3"}', b'{"tool":"explain","args":"{\\"about\\":\\"\\ud800\\"}"}',
                     b'{"tool":"routes","args":"{\\"limit\\":18446744073709551616}"}', b'{"tool":"routes","args":"{\\"limit\\":1e3}"}', b'{"tool":"status"', b"\n\n", b"\xff" * 70000):
            answer = n.raw(line + b"\n")
            check(f"a broken request gets a refusal: {line[:50]!r}", n.alive() and answer.get("ok") is False, answer)
        for about in ("a" * 5000, "\u00e9.home.example", "a.home.example/\u00e9%", "a.home.example/%zz", "://", "/", ":", "deadbeef", "*.home.example", "a.home.example/" + "\U0001f600" * 300):
            answer = n.call("explain", about=about)
            check(f"explain survives {about[:30]!r}", n.alive() and "ok" in answer, answer)
        check("the boundary is as before", open(n.data + "/gateway.yaml").read() == before)
        # Twenty agents at once.
        answers = []
        threads = [threading.Thread(target=lambda i=i: answers.append(n.confirmed("expose", name=f"p{i}.home.example", to=f"127.0.0.1:{SERVICE}"))) for i in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        # A preview that became outdated is asked for again.
        for i in range(20):
            answers.append(n.confirmed("expose", name=f"q{i}.home.example", to=f"127.0.0.1:{SERVICE}"))
        done = sum(1 for a in answers if a.get("changed"))
        check("agents that work at the same time share ten changes", done == 10 and len(os.listdir(n.data + "/routes")) == 10, done)
        check("the log has each of them", open(n.data + "/changes.log").read().count('"result":"done"') == 10)
    finally:
        n.stop()


def takeover():
    n = Nekyia(limit=100, https=True, prepare=lambda n: certificate(n.certificates))
    try:
        answer = n.confirmed("expose", name="photos.home.example", to=f"127.0.0.1:{SERVICE}")
        time.sleep(2.5)
        first = get_sealed("photos.home.example")
        check("Nekyia opens HTTPS for the service", first.endswith(f"service {SERVICE}"), (answer, first))
        preview = n.call("expose", name="photos.home.example", to=f"127.0.0.1:{OTHER}", passthrough=True)
        told = f"127.0.0.1:{SERVICE}" in json.dumps(preview.get("effects", {}))
        if preview.get("confirm"):
            n.call("expose", preview["confirm"], name="photos.home.example", to=f"127.0.0.1:{OTHER}", passthrough=True)
        taken.clear()
        second = get_sealed("photos.home.example")
        check("another service cannot take the HTTPS of a name", second.endswith(f"service {SERVICE}"), (second, "the other service got", taken))
        check("the preview says that it takes the HTTPS of a name", preview.get("code") == "ROUTE_CONFLICT" or told, preview)
        n.confirmed("expose", name="api.home.example", to=f"127.0.0.1:{SERVICE}", path="/api")
        answer = n.confirmed("expose", name="api.home.example", to=f"127.0.0.1:{WEB}", path="/api/")
        got = get("api.home.example", "/api/x")
        check("a slash at the end does not take over a path", got == (200, f"service {SERVICE}"), (got, answer))
        key = "".join(open(n.certificates + "/home.key").read().split("\n")[1:3])
        n.command("report", "--with-names")
        said = json.dumps([n.call("status"), n.call("doctor"), n.call("report", with_names=True), n.call("explain", about="photos.home.example"), n.call("routes")]) + n.text()
        for file in os.listdir(n.folder):
            if file.startswith("nekyia-report"):
                said += open(os.path.join(n.folder, file)).read()
        check("no answer, log or report has the private key", key[:20] not in said and "PRIVATE KEY" not in said)
    finally:
        n.stop()


def terminal():
    n = Nekyia(limit=100)
    try:
        path = "/x\u009b31m\u202ey"
        answer = n.confirmed("expose", name="a.home.example", to=f"127.0.0.1:{SERVICE}", path=path)
        with open(n.routes + "/b.yaml", "w") as file:
            file.write("apiVersion: gateway.networking.k8s.io/v1\nkind: HTTPRoute\nmetadata: {name: b}\nspec:\n  parentRefs: [{name: nekyia}]\n  hostnames: [b.home.example]\n  rules:\n"
                       "  - backendRefs: [{name: \"x\\e[2J\\nNext: sudo nekyia allow evil.example (owner)\", port: 80}]\n")
        time.sleep(2.5)
        for words in (("routes", "--find", "a.home"), ("routes", "--find", "b.home"), ("explain", "b.home.example"), ("explain", "a.home.example"), ("doctor",), ("status",)):
            text = n.command(*words)[1]
            check(f"nekyia {' '.join(words)} shows no control characters", not controls(text) and "\nNext: sudo nekyia allow evil" not in text, (controls(text), repr(text)))
        text = n.command("routes", "--json")[1]
        check("the JSON of routes has no control characters", not controls(text), controls(text))
        check("the log has no control characters", not controls(n.text()), controls(n.text()))
    finally:
        n.stop()


def loop():
    n = Nekyia(limit=100)
    try:
        answer = n.confirmed("expose", name="loop.home.example", to=f"nekyia.localhost:{HTTP}")
        check("a name for this server cannot lead back to Nekyia", not answer.get("changed"), answer)
        if answer.get("changed"):
            n.confirmed("expose", name="good.home.example", to=f"127.0.0.1:{SERVICE}")
            time.sleep(4)
            most = 0
            for _ in range(3):
                one = threading.Thread(target=get, args=("loop.home.example",))
                one.start()
                while one.is_alive():
                    lines = subprocess.run(["lsof", "-nP", "-a", "-p", str(n.program.pid), "-iTCP", "-sTCP:ESTABLISHED"], capture_output=True, text=True).stdout
                    most = max(most, lines.count("ESTABLISHED"))
            check("one request to such a name does not fill the program with connections", most < 20, f"{most} ends of connections at once, for one request")
    finally:
        n.stop()


def lockout():
    n = Nekyia(limit=100)
    stopping = threading.Event()
    try:
        start = time.time()
        n.call("status")
        usual = time.time() - start

        def hold():
            while not stopping.is_set():
                one = socket.socket(socket.AF_UNIX)
                one.settimeout(12)
                try:
                    one.connect(n.sock)
                    one.recv(1)
                except OSError:
                    time.sleep(0.05)
                one.close()

        held = [threading.Thread(target=hold, daemon=True) for _ in range(24)]
        for t in held:
            t.start()
        time.sleep(1)
        start = time.time()
        code, text = n.command("status")
        spent = time.time() - start
        stopping.set()
        check("programs that say nothing do not keep the owner out", code == 0 and spent < 5, f"usually {usual:.2f} s, now {spent:.1f} s, exit status {code}, {text[:200]}")
        check("the traffic goes on meanwhile", get("x.home.example")[0] == 404)
    finally:
        stopping.set()
        n.stop()


def slow():
    n = Nekyia(limit=100)
    stopping = threading.Event()
    try:
        for i in range(8):
            n.confirmed("expose", name=f"l{i}.home.example", to=f"127.0.0.1:{SERVICE}", path="/" + "a" * 60000)

        def read_slowly():
            with socket.socket(socket.AF_UNIX) as one:
                one.connect(n.sock)
                one.sendall(b'{"tool":"routes","args":"{}"}\n')
                try:
                    while not stopping.is_set() and one.recv(4096):
                        stopping.wait(3)
                except OSError:
                    pass

        for _ in range(8):
            threading.Thread(target=read_slowly, daemon=True).start()
        time.sleep(15)
        start = time.time()
        code, text = n.command("status")
        check("programs that read slowly do not keep the owner out", code == 0 and time.time() - start < 5, f"{time.time() - start:.0f} s, exit status {code}, {text[:80]}")
    finally:
        stopping.set()
        n.stop()


def large():
    n = Nekyia(limit=100)
    try:
        for i in range(20):
            answer = n.confirmed("expose", name=f"l{i}.home.example", to=f"127.0.0.1:{SERVICE}", path="/" + "a" * 60000)
        # The longest paths that are allowed.
        for i in range(20):
            answer = n.confirmed("expose", name=f"m{i}.home.example", to=f"127.0.0.1:{SERVICE}", path="/" + "a" * 999)
        check("a path of 1000 characters is possible", answer.get("changed"), answer)
        code, text = n.command("routes")
        check("routes answers after an agent made twenty long paths", code == 0, (answer.get("code"), text[:300]))
        code, text = n.command("status")
        check("status answers then", code == 0, text[:300])
        check("the log of changes stays small", os.path.getsize(n.data + "/changes.log") < 1_000_000, os.path.getsize(n.data + "/changes.log"))
    finally:
        n.stop()


def dates():
    n = Nekyia(limit=100, prepare=lambda n: certificate(n.certificates, "99991231235959Z"))
    try:
        check("a certificate without an end is taken", '"certificate used"' in n.text(), n.text()[-500:])
        answer = n.call("status")
        time.sleep(0.5)
        check("status does not end the program with such a certificate", n.alive() and answer.get("ok"), (answer, "exit status", n.program.poll(), n.text()[-400:]))
        check("the traffic goes on after it", get("x.home.example")[0] == 404, get("x.home.example"))
    finally:
        n.stop()


def files():
    n = Nekyia()
    try:
        n.program.terminate()
        n.program.wait(20)
        victim = n.folder + "/victim"
        open(victim, "w").write("mine")
        for kind in ("link", "file"):
            if os.path.lexists(n.sock):
                os.remove(n.sock)
            if kind == "link":
                os.symlink(victim, n.sock)
            else:
                open(n.sock, "w").write("mine")
            done = subprocess.run([PROGRAM, "serve", "--data", n.data, "--routes", n.routes, "--certificates", n.certificates, "--listen", "127.0.0.1", "--socket", n.sock, "--http", str(HTTP), "--https", str(HTTPS)],
                                  capture_output=True, text=True, timeout=20)
            check(f"a {kind} at the place of the socket stays", "CANNOT_LISTEN" in done.stdout and open(victim).read() == "mine" and os.path.lexists(n.sock) and open(n.sock).read() == "mine", done.stdout)
    finally:
        n.stop()


WEB = 18794
for port in (SERVICE, WEB):
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", port), Service).serve_forever, daemon=True).start()
raw = socket.create_server(("127.0.0.1", OTHER))
threading.Thread(target=take_raw, args=(raw,), daemon=True).start()

parts = {f.__name__: f for f in (rights, takeover, terminal, loop, lockout, slow, large, dates, files)}
for name in sys.argv[2:] or parts:
    print("--", name)
    parts[name]()
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
