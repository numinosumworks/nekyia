"""Tests from the review in docs/reviews/reuse-connections.md, by an agent that did not write the code.
Only on 127.0.0.1.

python3 tools/review-reuse.py PROGRAM
"""
import atexit, http.server, os, shutil, signal, socket, subprocess, sys, tempfile, threading, time

program = os.path.abspath(sys.argv[1])
WEB, FIRST, SECOND, SINGLE = 18190, 18191, 18192, 18193
failed, lock = [], threading.Lock()
is_open = set()  # The connections that Nekyia has to the services.


def check(name, good, detail=""):
    print(("PASS " if good else "FAIL ") + name + (f": {detail}" if detail != "" else ""), flush=True)
    if not good: failed.append(name)


def answer(body): return b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n%s" % (len(body), body)


def service(sock, name):
    """Answers with its own name and the path, and keeps the connection."""
    with lock: is_open.add(sock)
    data, count = b"", 0
    try:
        while True:
            while b"\r\n\r\n" not in data:
                got = sock.recv(65536)
                if not got: return
                data += got
            start, data = data.split(b"\r\n\r\n", 1)
            path = start.split(b" ")[1]
            count += 1
            if path == b"/drop" and count > 1: return
            if path == b"/upload":
                # Takes a part, refuses the rest and closes, as many services do.
                taken = len(data)
                while taken < 300_000:
                    got = sock.recv(65536)
                    if not got: return
                    taken += len(got)
                sock.sendall(b"HTTP/1.1 413 Too Large\r\nContent-Length: 3\r\nConnection: close\r\n\r\nbig")
                return
            if path.startswith(b"/slow"): time.sleep(1)
            sock.sendall(answer(name + path))
    except OSError: pass
    finally:
        with lock: is_open.discard(sock)
        sock.close()


def listen(port, name):
    listener = socket.create_server(("127.0.0.1", port), backlog=1024)
    def loop():
        while True:
            sock, _ = listener.accept()
            threading.Thread(target=service, args=(sock, name), daemon=True).start()
    threading.Thread(target=loop, daemon=True).start()


class Single(http.server.BaseHTTPRequestHandler):
    """Python's own server without threads takes the next connection only after this one ends."""
    protocol_version = "HTTP/1.1"
    def do_GET(self): self.wfile.write(answer(b"single" + self.path.encode()))
    def log_message(self, *_): pass


listen(FIRST, b"first"); listen(SECOND, b"second")
threading.Thread(target=http.server.HTTPServer(("127.0.0.1", SINGLE), Single).serve_forever, daemon=True).start()
folder = tempfile.mkdtemp(prefix="nekyia-review-reuse-")
atexit.register(shutil.rmtree, folder, True)
data, routes, certificates = (folder + n for n in ("/data", "/routes", "/certificates"))
os.makedirs(data, 0o700); os.makedirs(routes); os.makedirs(certificates)
with open(data + "/gateway.yaml", "w") as f: f.write(f"""apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata: {{name: nekyia}}
spec:
  gatewayClassName: nekyia
  listeners: [{{name: web, port: {WEB}, protocol: HTTP, hostname: "*.home.example"}}]
""")
with open(routes + "/services.yaml", "w") as f:
    for name, port in (("first", FIRST), ("second", SECOND), ("single", SINGLE)): f.write(f"""apiVersion: v1
kind: Service
metadata: {{name: {name}}}
spec: {{ports: [{{port: 80}}]}}
---
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata: {{name: {name}, labels: {{kubernetes.io/service-name: {name}}}}}
ports: [{{port: {port}}}]
endpoints: [{{addresses: [127.0.0.1]}}]
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata: {{name: {name}}}
spec: {{parentRefs: [{{name: nekyia}}], hostnames: [{name}.home.example], rules: [{{backendRefs: [{{name: {name}, port: 80}}]}}]}}
---
""")
log = open(folder + "/log", "w+")
running = subprocess.Popen([program, "serve", "--data", data, "--routes", routes, "--certificates", certificates, "--listen", "127.0.0.1", "--socket", folder + "/nekyia.sock"], stderr=log, stdout=log)


def stop():
    if running.poll() is None:
        running.send_signal(signal.SIGTERM)
        try: running.wait(20)
        except subprocess.TimeoutExpired: running.kill()


atexit.register(stop)


def ask(path, host="first", method="GET", size=0):
    """One visitor with its own connection. Returns what it got."""
    got = b""
    with socket.create_connection(("127.0.0.1", WEB), 5) as s:
        s.settimeout(5)
        length = f"Content-Length: {size}\r\n" if size else ""
        try:
            s.sendall(f"{method} {path} HTTP/1.1\r\nHost: {host}.home.example\r\n{length}Connection: close\r\n\r\n".encode())
            for _ in range(size // 50_000): s.sendall(b"x" * 50_000)
        except OSError: pass  # Nekyia may stop reading after the answer.
        try:
            while more := s.recv(65536): got += more
        except OSError: pass
    return got


for _ in range(100):
    try:
        if ask("/start").startswith(b"HTTP/1.1 200"): break
    except OSError: pass
    time.sleep(0.1)
else:
    log.seek(0); print(log.read()); raise SystemExit("FAIL it does not start")

wrong = 0
for i in range(200):
    host = ("first", "second")[i % 2]
    wrong += not ask(f"/{i}", host).endswith(f"\r\n\r\n{host}/{i}".encode())
check("a request never uses the connection of another service", wrong == 0, f"{wrong} of 200")

# The rules changed after the review: a connection is only used again for the same visitor.
wrong = 0
with socket.create_connection(("127.0.0.1", WEB), 5) as s:
    s.settimeout(5)
    for i in range(200):
        host = ("first", "second")[i // 2 % 2]
        s.sendall(f"GET /{i} HTTP/1.1\r\nHost: {host}.home.example\r\n\r\n".encode())
        got, want = b"", f"\r\n\r\n{host}/{i}".encode()
        while not got.endswith(want) and (more := s.recv(65536)): got += more
        wrong += got.count(b"HTTP/1.1") != 1 or not got.endswith(want)
check("also when one visitor asks for both services in turn", wrong == 0, f"{wrong} of 200")

socks = [socket.create_connection(("127.0.0.1", WEB), 5) for _ in range(200)]
for s in socks: s.sendall(b"GET /slow HTTP/1.1\r\nHost: first.home.example\r\n\r\n")
for s in socks: s.settimeout(5); s.recv(65536)
time.sleep(0.2)
with lock: left = len(is_open)
check("each visitor keeps at most one connection", 0 < left <= 200, left)
for s in socks: s.close()
time.sleep(0.5)
with lock: left = len(is_open)
check("and none stays when the visitors left", left == 0, left)

# Without a second try by the test itself, which would hide a lost answer.
lost = 0
for _ in range(20):
    with socket.create_connection(("127.0.0.1", WEB), 5) as s:
        s.settimeout(5)
        for path in ("/before", "/drop"):
            s.sendall(f"GET {path} HTTP/1.1\r\nHost: first.home.example\r\n\r\n".encode())
            got = s.recv(65536)
        lost += not got.endswith(b"first/drop")
check("a request on a dead connection is sent once more", lost == 0, f"{lost} of 20 lost")

with socket.create_connection(("127.0.0.1", WEB), 5) as s:
    s.settimeout(5); s.sendall(b"GET /one HTTP/1.1\r\nHost: single.home.example\r\n\r\n"); s.recv(65536)
    at = time.time(); got = ask("/two", "single"); took = time.time() - at
check("a silent visitor does not keep a service that takes one connection at a time", got.endswith(b"single/two") and took < 2, f"{took:.1f} s")

# On a Mac, the reset after the answer sometimes comes first, so not all of them have to arrive.
good = sum(ask("/upload", method="POST", size=3_000_000).startswith(b"HTTP/1.1 413") for _ in range(60))
check("the answer to an upload arrives when the service then closes", good >= 48, f"{good} of 60")

check("it still runs", running.poll() is None)
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
