"""Tests that every request gets its own answer when Nekyia uses a connection to a service again, and
that it does so only for the same visitor. Only on 127.0.0.1.

python3 tools/reuse-test.py PROGRAM
"""
import atexit, os, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time

program = os.path.abspath(sys.argv[1])
WEB, SERVICE = 18090, 18091
failed = []
lock = threading.Lock()
seen = []  # (number of the connection, path, start of the request)
ended = {}  # When the other side closed a connection.


def check(name, good, detail=""):
    print(("PASS " if good else "FAIL ") + name + (f": {detail}" if detail != "" else ""), flush=True)
    if not good: failed.append(name)


def answer(path, extra=b""):
    body = path.encode()
    return b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n%s\r\n%s" % (len(body), extra, body)


def service(sock, number):
    """Answers with the path that was asked for, and keeps the connection."""
    data, count = b"", 0
    try:
        while True:
            while b"\r\n\r\n" not in data:
                got = sock.recv(65536)
                if not got: return
                data += got
            start, data = data.split(b"\r\n\r\n", 1)
            path = start.split(b" ")[1].decode()
            length = re.search(rb"(?mi)^content-length: (\d+)\r?$", start)
            left = int(length[1]) if length else 0
            while len(data) < left: data += sock.recv(65536)
            data = data[left:]
            count += 1
            with lock: seen.append((number, path, start.decode("latin-1")))
            POISON = answer("/poison")
            if path.startswith("/drop") and count > 1: return
            if path.startswith("/half") and count > 1:
                sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Le"); return
            if path.startswith("/extra-now"): sock.sendall(answer(path) + POISON)
            elif path.startswith("/extra-later"):
                sock.sendall(answer(path)); time.sleep(0.2); sock.sendall(POISON)
            elif path.startswith("/says-close"): sock.sendall(answer(path, b"Connection: close\r\n"))
            elif path.startswith("/old"): sock.sendall(answer(path).replace(b"HTTP/1.1", b"HTTP/1.0"))
            elif path.startswith("/both"): sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 3\r\nTransfer-Encoding: chunked\r\n\r\n3\r\nabc\r\n0\r\n\r\n")
            elif path.startswith("/empty"): sock.sendall(b"HTTP/1.1 204 No Content\r\n\r\n")
            elif path.startswith("/early"): sock.sendall(b"HTTP/1.1 103 Early Hints\r\nLink: </a>\r\n\r\n" + answer(path))
            elif path.startswith("/chunks"): sock.sendall(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n%x\r\n%s\r\n0\r\n\r\n" % (len(path), path.encode()))
            elif path.startswith("/big"): sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 50000000\r\n\r\n"); [sock.sendall(b"B" * 100000) for _ in range(500)]
            elif path.startswith("/slow"): time.sleep(0.6); sock.sendall(answer(path))
            else: sock.sendall(answer(path))
            if path.startswith("/then-close"): return
            if b"\r\nConnection: close" in start: return
    except OSError: pass
    finally:
        ended[number] = time.time()
        sock.close()


def listen():
    listener = socket.create_server(("127.0.0.1", SERVICE), backlog=512)
    number = 0
    while True:
        sock, _ = listener.accept()
        number += 1
        threading.Thread(target=service, args=(sock, number), daemon=True).start()


threading.Thread(target=listen, daemon=True).start()
folder = tempfile.mkdtemp(prefix="nekyia-reuse-")
atexit.register(shutil.rmtree, folder, True)
data, routes, certificates = (folder + n for n in ("/data", "/routes", "/certificates"))
os.makedirs(data, 0o700); os.makedirs(routes); os.makedirs(certificates)
open(data + "/gateway.yaml", "w").write(f"""apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata: {{name: nekyia, namespace: default}}
spec:
  gatewayClassName: nekyia
  listeners:
  - {{name: web, port: {WEB}, protocol: HTTP, hostname: "*.home.example"}}
""")
open(routes + "/app.yaml", "w").write(f"""apiVersion: v1
kind: Service
metadata: {{name: app, namespace: default}}
spec: {{ports: [{{port: 80, targetPort: {SERVICE}}}]}}
---
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata: {{name: app, namespace: default, labels: {{kubernetes.io/service-name: app}}}}
addressType: IPv4
ports: [{{port: {SERVICE}}}]
endpoints: [{{addresses: [127.0.0.1]}}]
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata: {{name: app, namespace: default}}
spec:
  parentRefs: [{{name: nekyia}}]
  hostnames: ["app.home.example"]
  rules: [{{backendRefs: [{{name: app, port: 80}}]}}]
""")
log = open(folder + "/log", "w+")
running = subprocess.Popen([program, "serve", "--data", data, "--routes", routes, "--certificates", certificates, "--listen", "127.0.0.1", "--socket", folder + "/nekyia.sock"], stderr=log, stdout=log)


def stop():
    if running.poll() is None:
        running.send_signal(signal.SIGTERM)
        try: running.wait(20)
        except subprocess.TimeoutExpired: running.kill()


atexit.register(stop)


class Visitor:
    """One visitor, that keeps its connection for the next request."""
    def __init__(self): self.sock = None

    def leave(self):
        if self.sock: self.sock.close()
        self.sock = None

    def ask(self, path, method="GET", extra="", body=b""):
        """Returns everything that came until the answer was complete."""
        for _ in range(2):
            is_new = self.sock is None
            if is_new: self.sock = socket.create_connection(("127.0.0.1", WEB), 5); self.sock.settimeout(8)
            got = b""
            try:
                self.sock.sendall(f"{method} {path} HTTP/1.1\r\nHost: app.home.example\r\n{extra}\r\n".encode() + body)
                while not self.is_whole(got, method):
                    more = self.sock.recv(65536)
                    if not more: self.leave(); break
                    got += more
            except OSError: self.leave()
            # Nekyia may have closed the connection after the last answer.
            if got or is_new: return got

    @staticmethod
    def is_whole(got, method):
        start, end, rest = got.partition(b"\r\n\r\n")
        if not end: return False
        if start.startswith(b"HTTP/1.1 103"): return Visitor.is_whole(rest, method)
        if method == "HEAD" or start.startswith(b"HTTP/1.1 204"): return True
        length = re.search(rb"(?mi)^content-length: (\d+)\r?$", start)
        if length: return len(rest) >= int(length[1])
        return b"chunked" in start.lower() and rest.endswith(b"0\r\n\r\n")


home = Visitor()
ask = home.ask


def ask_alone(path, method="GET", extra="", body=b""):
    """One visitor with its own connection. Returns the whole answer."""
    with socket.create_connection(("127.0.0.1", WEB), 5) as s:
        s.settimeout(8)
        s.sendall(f"{method} {path} HTTP/1.1\r\nHost: app.home.example\r\n{extra}Connection: close\r\n\r\n".encode() + body)
        got = b""
        try:
            while more := s.recv(65536): got += more
        except OSError: pass
        return got


def is_for(got, path): return got.startswith(b"HTTP/1.1 200") and got.endswith(b"\r\n\r\n" + path.encode())
def used(path): return [n for n, p, _ in seen if p == path]


def fresh():
    """Waits until Nekyia has closed every silent connection."""
    time.sleep(5.2)


for _ in range(100):
    try:
        if ask("/start").startswith(b"HTTP/1.1 200"): break
    except OSError: pass
    time.sleep(0.1)
else:
    print(open(folder + "/log").read()); raise SystemExit("FAIL it does not start")

a, b = ask("/a"), ask("/b")
check("two requests get their own answers", is_for(a, "/a") and is_for(b, "/b"))
check("the second one uses the same connection", used("/a") == used("/b"), f"{used('/a')} {used('/b')}")
others = [ask_alone(f"/other{i}") for i in range(20)]
ask("/c")
check("another visitor never gets that connection", all(is_for(got, f"/other{i}") for i, got in enumerate(others)) and len({used(f"/other{i}")[0] for i in range(20)} | {used("/a")[0]}) == 21)
check("and it stays for the first one", used("/c") == used("/a"))
home.leave(); time.sleep(0.5)
check("when the visitor leaves, its connection to the service ends", used("/a")[0] in ended)
ask("/chunks1"); ask("/after-chunks")
check("also after an answer in chunks", used("/chunks1") == used("/after-chunks"))

for kind in ("/extra-now", "/extra-later", "/says-close", "/old", "/both", "/empty", "/early", "/then-close"):
    ask(kind); time.sleep(0.5)
    got = ask("/after" + kind)
    check(f"a new connection after {kind}", is_for(got, "/after" + kind) and used(kind)[-1] != used("/after" + kind)[-1] and b"poison" not in got)

# Without a pause, the extra answer can arrive while the next request waits.
wrong = 0
for i in range(200):
    ask("/extra-now"); wrong += not is_for(ask(f"/next{i}"), f"/next{i}")
check("an extra answer never reaches the next request", wrong == 0, f"{wrong} of 200")

for name, method, extra, body in (("POST", "POST", "Content-Length: 2\r\n", b"hi"), ("DELETE", "DELETE", "", b""), ("HEAD", "HEAD", "", b""), ("GET with data", "GET", "Content-Length: 2\r\n", b"hi"), ("NTLM", "GET", "Authorization: NTLM abc\r\n", b"")):
    path = "/alone-" + name.replace(" ", "-")
    ask("/before"); ask(path, method, extra, body); ask("/behind")
    start = [s for _, p, s in seen if p == path]
    check(f"{name} gets a connection of its own", len(start) == 1 and "Connection: close" in start[0] and used(path)[0] not in (used("/before")[-1], used("/behind")[-1]))

ask("/before"); got = ask("/drop")
check("a request on a dead connection is sent once more", is_for(got, "/drop") and len(used("/drop")) == 2 and len(set(used("/drop"))) == 2)
ask("/before"); got = ask("/half")
check("but not after a part of the answer", got.startswith(b"HTTP/1.1 502") and len(used("/half")) == 1)

with socket.create_connection(("127.0.0.1", WEB), 5) as s:
    s.sendall(b"GET /big HTTP/1.1\r\nHost: app.home.example\r\n\r\n"); s.recv(1000)
time.sleep(0.5)
got = ask("/after-big")
check("a visitor that leaves takes the connection along", is_for(got, "/after-big") and used("/big")[0] != used("/after-big")[0])
with socket.create_connection(("127.0.0.1", WEB), 5) as s:
    s.sendall(b"GET /slow-left HTTP/1.1\r\nHost: app.home.example\r\n\r\n"); time.sleep(0.2)
got = ask("/after-left")
check("also when it leaves before the answer", is_for(got, "/after-left") and used("/slow-left")[0] != used("/after-left")[0])

ask("/silent"); at, number = time.time(), used("/silent")[-1]
fresh()
check("a silent connection is closed after about 4 seconds", number in ended and 3 < ended[number] - at < 5.1, f"{ended.get(number, 0) - at:.1f} s")

wrong, total = [], 0
def visitor(v):
    global total
    me = Visitor()
    for i in range(60):
        path = ("/v", "/chunks", "/extra-now", "/says-close", "/drop", "/then-close")[(v + i) % 6] + f"-{v}-{i}"
        got = me.ask(path)
        good = path.encode() in got and got.count(b"HTTP/1.1") == 1 and b"poison" not in got
        with lock:
            total += 1
            if not good: wrong.append((path, got[:80]))
threads = [threading.Thread(target=visitor, args=(v,)) for v in range(16)]
for t in threads: t.start()
for t in threads: t.join()
check("16 visitors at once, with services that misbehave", not wrong and total == 960, f"{len(wrong)} wrong of {total} {wrong[:2]}")
check("it still runs", running.poll() is None)
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
