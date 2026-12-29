"""Tests the traffic of Nekyia with real connections, only on 127.0.0.1.

python3 tools/traffic-test.py PROGRAM [GIGABYTES] [WEBSOCKET_SECONDS]
"""
import atexit, base64, hashlib, json, os, re, shutil, signal, socket, ssl, struct, subprocess, sys, tempfile, threading, time

program = os.path.abspath(sys.argv[1])
size = int(float(sys.argv[2] if len(sys.argv) > 2 else 0.2) * 10**9)
ws_seconds = int(sys.argv[3]) if len(sys.argv) > 3 else 3
MEMORY_LIMIT_MB = 50
PIECE = os.urandom(1 << 20)
WEB, SEALED, SERVICE, TLS_SERVICE, DEAD = 18080, 18443, 18081, 18082, 18083
failed = []
seen = []  # The start of every request that reached the service.


def check(name, good, detail=""):
    print(("PASS " if good else "FAIL ") + name + (f": {detail}" if detail != "" else ""), flush=True)
    if not good: failed.append(name)


def read_start(sock, data=b""):
    while b"\r\n\r\n" not in data:
        got = sock.recv(65536)
        if not got: raise EOFError(data)
        data += got
    return data.split(b"\r\n\r\n", 1)


def exactly(sock, n, rest=b""):
    while len(rest) < n:
        got = sock.recv(65536)
        if not got: raise EOFError
        rest += got
    return rest[:n], rest[n:]


def read_frame(sock, rest):
    start, rest = exactly(sock, 2, rest)
    n, mask = start[1] & 127, b""
    if start[1] & 128: mask, rest = exactly(sock, 4, rest)
    body, rest = exactly(sock, n, rest)
    return (bytes(b ^ mask[i % 4] for i, b in enumerate(body)) if mask else body), rest


def frame(body, masked):
    if not masked: return bytes([0x81, len(body)]) + body
    mask = os.urandom(4)
    return bytes([0x81, len(body) | 128]) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(body))


def service(sock):
    """A service that answers one request."""
    try:
        start, rest = read_start(sock)
        seen.append(start.decode("latin-1"))
        path = start.split(b" ")[1]
        length = re.search(rb"(?mi)^content-length: (\d+)\r?$", start)
        if path.startswith(b"/down"):
            sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % size)
            left = size
            while left:
                n = min(left, len(PIECE)); sock.sendall(PIECE[:n]); left -= n
        elif path.startswith(b"/some"):
            sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 3000000\r\n\r\n" + (PIECE * 3)[:3000000])
        elif path.startswith(b"/ws"):
            key = re.search(rb"(?mi)^sec-websocket-key: (.*?)\r?$", start)[1]
            accept = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
            sock.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + accept + b"\r\n\r\n")
            while True:
                body, rest = read_frame(sock, rest)
                sock.sendall(frame(body, False))
        elif path == b"/refuse":
            # Takes a part of an upload, refuses the rest and closes, as many services do.
            exactly(sock, 300_000, rest)
            sock.sendall(b"HTTP/1.1 413 Too Large\r\nContent-Length: 3\r\nConnection: close\r\n\r\nbig")
        elif path.startswith(b"/slow"):
            sock.sendall(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n")
            for i in range(4):
                sock.sendall(b"2\r\n%d\n\r\n" % i); time.sleep(0.5)
            sock.sendall(b"0\r\n\r\n")
        elif path.startswith(b"/cut"):
            sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nhalf")
        else:
            h, n, total = hashlib.sha256(rest), len(rest), int(length[1]) if length else 0
            while n < total:
                got = sock.recv(1 << 20)
                if not got: break
                h.update(got); n += len(got)
            body = f"{n} {h.hexdigest()}".encode()
            sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % len(body) + body)
    except (EOFError, OSError):
        pass
    finally:
        sock.close()


def listen(port, wrap=None):
    listener = socket.create_server(("127.0.0.1", port), backlog=512)
    def loop():
        while True:
            sock, _ = listener.accept()
            def one(s=sock):
                try: service(wrap(s) if wrap else s)
                except OSError: s.close()
            threading.Thread(target=one, daemon=True).start()
    threading.Thread(target=loop, daemon=True).start()


folder = tempfile.mkdtemp(prefix="nekyia-test-")
atexit.register(shutil.rmtree, folder, True)
data, routes = folder + "/data", folder + "/routes"
os.makedirs(data, 0o700); os.makedirs(routes)


def write(path, text):
    with open(path + ".new", "w") as f: f.write(text)
    os.rename(path + ".new", path)


def service_yaml(name, port):
    return f"""apiVersion: v1
kind: Service
metadata: {{name: {name}, namespace: default}}
spec: {{ports: [{{port: 80, targetPort: {port}}}]}}
---
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata: {{name: {name}, namespace: default, labels: {{kubernetes.io/service-name: {name}}}}}
addressType: IPv4
ports: [{{port: {port}}}]
endpoints: [{{addresses: [127.0.0.1]}}]
---
"""


def route_yaml(name, host, backend, kind="HTTPRoute"):
    return f"""apiVersion: gateway.networking.k8s.io/v1
kind: {kind}
metadata: {{name: {name}, namespace: default}}
spec:
  parentRefs: [{{name: nekyia}}]
  hostnames: ["{host}"]
  rules: [{{backendRefs: [{{name: {backend}, port: 80}}]}}]
"""


write(data + "/gateway.yaml", f"""apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata: {{name: nekyia, namespace: default}}
spec:
  gatewayClassName: nekyia
  listeners:
  - {{name: web, port: {WEB}, protocol: HTTP, hostname: "*.home.example"}}
  - {{name: sealed, port: {SEALED}, protocol: TLS, hostname: "*.home.example", tls: {{mode: Passthrough}}}}
  - {{name: secure, port: {SEALED}, protocol: HTTPS, hostname: "*.home.example"}}
""")
write(routes + "/app.yaml", service_yaml("app", SERVICE) + route_yaml("app", "app.home.example", "app"))
write(routes + "/dead.yaml", service_yaml("dead", DEAD) + route_yaml("dead", "dead.home.example", "dead"))
write(routes + "/outside.yaml", service_yaml("outside", SERVICE) + route_yaml("outside", "app.other.example", "outside"))
write(routes + "/sealed.yaml", service_yaml("sealed", TLS_SERVICE) + route_yaml("sealed", "tls.home.example", "sealed", "TLSRoute"))

certificates = folder + "/certificates"
os.makedirs(certificates)


def make_certificate(name, names, expired=False, key="ec"):
    """Puts a certificate with its key into the folder, as a tool like Sigillum would."""
    base = folder + "/new-" + name
    kind = ["-newkey", "rsa:2048"] if key == "rsa" else ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1"]
    with open(base + ".ext", "w") as f: f.write("subjectAltName=" + ",".join("DNS:" + n for n in names))
    subprocess.run(["openssl", "req", *kind, "-nodes", "-subj", "/CN=" + names[0], "-keyout", base + ".key", "-out", base + ".csr"], check=True, capture_output=True)
    if not expired:
        subprocess.run(["openssl", "x509", "-req", "-in", base + ".csr", "-signkey", base + ".key", "-days", "30", "-extfile", base + ".ext", "-out", base + ".crt"], check=True, capture_output=True)
        return base
    # Only this command can set both dates, in every version of OpenSSL.
    open(base + ".db", "w").close()
    with open(base + ".conf", "w") as f:
        f.write(f"[ca]\ndefault_ca=c\n[c]\ndatabase={base}.db\nnew_certs_dir={folder}\nrand_serial=yes\ndefault_md=sha256\npolicy=p\n[p]\ncommonName=supplied\n")
    subprocess.run(["openssl", "ca", "-batch", "-notext", "-selfsign", "-config", base + ".conf", "-in", base + ".csr", "-keyfile", base + ".key", "-extfile", base + ".ext",
                    "-startdate", "20200101000000Z", "-enddate", "20200201000000Z", "-out", base + ".crt"], check=True, capture_output=True)
    return base


def use(base, name="home", key=None):
    os.replace(shutil.copy(key or base + ".key", base + ".k"), f"{certificates}/{name}.key")
    os.replace(shutil.copy(base + ".crt", base + ".c"), f"{certificates}/{name}.crt")


first = make_certificate("first", ["*.home.example"])
use(first)
# Many home networks end in one word.
use(make_certificate("short", ["*.lan"]), "short")
subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "2", "-subj", "/CN=tls.home.example",
                "-addext", "subjectAltName=DNS:tls.home.example", "-keyout", folder + "/key.pem", "-out", folder + "/cert.pem"], check=True, capture_output=True)
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.load_cert_chain(folder + "/cert.pem", folder + "/key.pem")
listen(SERVICE)
listen(TLS_SERVICE, lambda s: tls.wrap_socket(s, server_side=True))

running = None
log = open(folder + "/log", "w+")


def start():
    global running
    running = subprocess.Popen([program, "serve", "--data", data, "--routes", routes, "--certificates", certificates, "--listen", "127.0.0.1", "--socket", folder + "/nekyia.sock"], stderr=log, stdout=log)
    for _ in range(100):
        try: return socket.create_connection(("127.0.0.1", WEB), 1).close()
        except OSError: time.sleep(0.1)
    print(open(folder + "/log").read()); raise SystemExit("FAIL it does not start")


def stop():
    if running and running.poll() is None:
        running.send_signal(signal.SIGTERM)
        try: return running.wait(20)
        except subprocess.TimeoutExpired: running.kill(); return "killed"


atexit.register(stop)


def memory_mb():
    return int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(running.pid)])) / 1024


peak = 0.0
def measure():
    global peak
    while True:
        try: peak = max(peak, memory_mb())
        except (subprocess.CalledProcessError, ValueError): pass
        time.sleep(0.5)


def raw(data_out, port=WEB, wait=5):
    """Sends bytes as they are, and returns everything that comes back."""
    with socket.create_connection(("127.0.0.1", port), 5) as s:
        s.settimeout(wait)
        got = b""
        try:
            s.sendall(data_out)
            while True:
                more = s.recv(65536)
                if not more: break
                got += more
        except (socket.timeout, ConnectionError): pass
        return got


def get(host, path="/", extra=""):
    answer = raw(f"GET {path} HTTP/1.1\r\nHost: {host}\r\n{extra}Connection: close\r\n\r\n".encode())
    return int(answer.split(b" ")[1]) if answer.startswith(b"HTTP/1.1 ") else 0


def soon(good, seconds=10):
    end = time.time() + seconds
    while time.time() < end:
        if good(): return True
        time.sleep(0.2)
    return False


start()
threading.Thread(target=measure, daemon=True).start()
time.sleep(1)
idle = memory_mb()
check("memory when idle", idle < MEMORY_LIMIT_MB, f"{idle:.1f} MB")

check("a request reaches its service", get("app.home.example") == 200)
check("a route outside the boundary is not served", get("app.other.example") == 404)
check("a name without a route", get("nothing.home.example") == 404)
page = raw(b"GET / HTTP/1.1\r\nHost: dead.home.example\r\nConnection: close\r\n\r\n")
check("a service that is down gives a plain page with a number", page.startswith(b"HTTP/1.1 502 ") and re.search(rb"Number: [0-9a-f]{8}", page) and b"18083" not in page and b"127.0.0.1" not in page)

get("app.home.example", "/", "X-Forwarded-For: 1.2.3.4\r\nX-Real-IP: 1.2.3.4\r\nForwarded: for=1.2.3.4\r\nX-Forwarded-Host: evil\r\n")
check("a visitor cannot fake where it comes from", "1.2.3.4" not in seen[-1] and "evil" not in seen[-1])

# Requests that can be read in two ways must never reach a service.
H = b"Host: app.home.example\r\n"
CHUNKED = b"Transfer-Encoding: chunked\r\n"
hostile = {
    "two lengths": b"POST / HTTP/1.1\r\n" + H + b"Content-Length: 3\r\nContent-Length: 4\r\n\r\nabcd",
    "a list of lengths": b"POST / HTTP/1.1\r\n" + H + b"Content-Length: 3, 3\r\n\r\nabc",
    "a length with a sign": b"POST / HTTP/1.1\r\n" + H + b"Content-Length: +3\r\n\r\nabc",
    "a length and chunks": b"POST / HTTP/1.1\r\n" + H + b"Content-Length: 3\r\n" + CHUNKED + b"\r\n0\r\n\r\n",
    "unknown encoding": b"POST / HTTP/1.1\r\n" + H + b"Transfer-Encoding: gzip, chunked\r\n\r\n0\r\n\r\n",
    "encoding given twice": b"POST / HTTP/1.1\r\n" + H + CHUNKED + CHUNKED + b"\r\n0\r\n\r\n",
    "encoding with a tab": b"POST / HTTP/1.1\r\n" + H + b"Transfer-Encoding:\x0bchunked\r\n\r\n0\r\n\r\n",
    "a space before the colon": b"POST / HTTP/1.1\r\n" + H + b"Content-Length : 3\r\n\r\nabc",
    "a continued line": b"GET / HTTP/1.1\r\n" + H + b"X: a\r\n b\r\n\r\n",
    "a bare line feed": b"GET / HTTP/1.1\r\n" + H + b"X: a\nY: b\r\n\r\n",
    "a bare carriage return": b"GET / HTTP/1.1\r\n" + H + b"X: a\rY: b\r\n\r\n",
    "a zero byte": b"GET / HTTP/1.1\r\n" + H + b"X: a\0b\r\n\r\n",
    "two hosts": b"GET / HTTP/1.1\r\n" + H + b"Host: other.home.example\r\n\r\n",
    "no host": b"GET / HTTP/1.1\r\n\r\n",
    "another name in the address": b"GET http://other.home.example/ HTTP/1.1\r\n" + H + b"\r\n",
    "a way through": b"CONNECT app.home.example:22 HTTP/1.1\r\n" + H + b"\r\n",
    "a start without end": b"GET / HTTP/1.1\r\n" + H + b"X: " + b"a" * 70000,
    "random bytes": os.urandom(5000) + b"\r\n\r\n",
}
for name, request in hostile.items():
    before = len(seen)
    answer = raw(request, wait=2)
    check("refused: " + name, len(seen) == before and not answer.startswith(b"HTTP/1.1 2"), answer[:12].decode("latin-1"))

before = len(seen)
raw(b"POST / HTTP/1.1\r\n" + H + CHUNKED + b"\r\n5\r\nhello\r\nzz\r\nGET /smuggled HTTP/1.1\r\n" + H + b"\r\n", wait=2)
raw(b"POST /cut HTTP/1.1\r\n" + H + b"Content-Length: 60\r\n\r\nGET /smuggled HTTP/1.1\r\n" + H + b"\r\n", wait=2)
check("data never becomes a request", not any("/smuggled" in s.split("\r\n")[0] for s in seen[before:]))
answer = raw(b"GET /cut HTTP/1.1\r\n" + H + b"\r\n", wait=3)
check("a cut answer ends the connection", answer.endswith(b"half"))
check("it still works after all of this", get("app.home.example") == 200 and running.poll() is None)

# Many visitors that never finish their request must not keep others out.
crowd = []
for _ in range(1100):
    try:
        s = socket.create_connection(("127.0.0.1", WEB), 5); s.sendall(b"GET / HT"); crowd.append(s)
    except OSError: break
check("1100 visitors that never finish do not keep others out", get("app.home.example") == 200, f"{len(crowd)} connected")
for s in crowd: s.close()

with socket.create_connection(("127.0.0.1", WEB), 5) as s:
    s.sendall(b"GET /slow HTTP/1.1\r\n" + H + b"\r\n")
    began = time.time(); _, rest = read_start(s)
    while b"0\n" not in rest: rest += s.recv(100)
    check("a stream arrives while it is made", time.time() - began < 0.4, f"{time.time() - began:.2f} s")

client = ssl.create_default_context(cafile=folder + "/cert.pem")
def sealed(name):
    with socket.create_connection(("127.0.0.1", SEALED), 5) as s, client.wrap_socket(s, server_hostname=name) as t:
        t.sendall(f"GET / HTTP/1.1\r\nHost: {name}\r\n\r\n".encode())
        return t.recv(100).startswith(b"HTTP/1.1 200")
check("an encrypted connection passes unopened", sealed("tls.home.example"))
try: refused = not sealed("tls.other.example")
except (ssl.SSLError, OSError): refused = True
check("an encrypted connection outside the boundary is refused", refused)
raw(os.urandom(3000), SEALED, 2)

# HTTPS that Nekyia opens itself.
def https(name="app.home.example"):
    """An encrypted connection, and the serial number of the certificate that Nekyia showed."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); context.check_hostname = False; context.verify_mode = ssl.CERT_NONE
    s = context.wrap_socket(socket.create_connection(("127.0.0.1", SEALED), 5), server_hostname=name)
    s.settimeout(20)
    return s, hashlib.sha256(s.getpeercert(True)).hexdigest()


def print_of(base):
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(open(base + ".crt").read())).hexdigest()


def https_status(host, name="app.home.example"):
    try:
        s, _ = https(name)
        with s:
            s.sendall(f"GET / HTTP/1.1\r\nHost: {host}\r\n\r\n".encode())
            return int(s.recv(1000).split(b" ")[1])
    except (OSError, IndexError): return 0


check("a certificate for *.lan is used", soon(lambda: '"certificate used","about":"%s/short.crt"' % certificates in open(folder + "/log").read()))
check("HTTPS is opened with the certificate from the folder", https_status("app.home.example") == 200)
check("the service hears that the visitor used HTTPS", "x-forwarded-proto: https" in seen[-1].lower())
check("one encrypted connection cannot reach another name", https_status("dead.home.example") == 421)
check("no HTTPS outside the boundary", https_status("app.other.example", "app.other.example") == 0)
check("no HTTPS without a name", https_status("app.home.example", None) == 0)
s, _ = https()
with s:
    s.sendall((b"PUT /up HTTP/1.1\r\n" + H + b"Content-Length: 20000000\r\n\r\n") + (PIECE * 20)[:20000000])
    _, rest = read_start(s)
    while len(rest) < 73: rest += s.recv(200)
    s.sendall(b"GET /some HTTP/1.1\r\n" + H + b"\r\n")
    _, back = read_start(s)
    while len(back) < 3000000:
        more = s.recv(1 << 16)
        if not more: break
        back += more
check("20 MB up and 3 MB down over one HTTPS connection", rest.startswith(b"20000000 " + hashlib.sha256((PIECE * 20)[:20000000]).hexdigest().encode()) and back == (PIECE * 3)[:3000000])
s, _ = https()
with s:
    s.sendall(b"GET /ws HTTP/1.1\r\n" + H + b"Connection: Upgrade\r\nUpgrade: websocket\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: a\r\n\r\n")
    _, rest = read_start(s); s.sendall(frame(b"hello", True))
    check("a WebSocket over HTTPS", read_frame(s, rest)[0] == b"hello")

old, _ = https()
second = make_certificate("second", ["*.home.example", "home.example"], key="rsa")
use(second)
check("a renewed certificate is used without a restart", soon(lambda: https()[1] == print_of(second)))
old.sendall(b"GET / HTTP/1.1\r\n" + H + b"\r\n")
check("an open connection survives the renewal", old.recv(100).startswith(b"HTTP/1.1 200")); old.close()
for why, make in {
    "a damaged certificate": lambda b: open(b + ".crt", "w").write("-----BEGIN CERTIFICATE-----\nAAAA\n-----END CERTIFICATE-----\n"),
    "a certificate with the key of another one": lambda b: shutil.copy(first + ".key", b + ".key"),
    "an expired certificate": None,
    "a certificate without the old names": None,
}.items():
    bad = make_certificate("bad", ["other.example"] if "names" in why else ["*.home.example", "home.example"], "expired" in why)
    if make: make(bad)
    use(bad); time.sleep(3)
    check(why + " leaves the old one working", https()[1] == print_of(second) and https_status("app.home.example") == 200)
use(second)

authority = folder + "/new-authority"
subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "2", "-subj", "/CN=ca", "-addext", "subjectAltName=DNS:ca.home.example",
                "-keyout", authority + ".key", "-out", authority + ".crt"], check=True, capture_output=True)
use(authority, "authority")
check("a certificate of an authority is refused with the reason", soon(lambda: "made for a certificate authority" in open(data + "/events.log").read()))

messages = 0
def websocket():
    global messages
    with socket.create_connection(("127.0.0.1", WEB), 5) as s:
        s.settimeout(30)
        key = base64.b64encode(os.urandom(16))
        s.sendall(b"GET /ws HTTP/1.1\r\n" + H + b"Connection: Upgrade\r\nUpgrade: websocket\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: " + key + b"\r\n\r\n")
        start_, rest = read_start(s)
        if b" 101 " not in start_: return
        end = time.time() + ws_seconds
        while time.time() < end:
            text = os.urandom(20); s.sendall(frame(text, True))
            back, rest = read_frame(s, rest)
            if back != text: return
            messages += 1; time.sleep(1)
        check(f"a WebSocket stays open for {ws_seconds} s", True, f"{messages} messages")
        return
def ws_thread():
    before = len(failed)
    try: websocket()
    except (OSError, EOFError) as e: check("a WebSocket stays open", False, repr(e))
ws = threading.Thread(target=ws_thread); ws.start()

began, got, h = time.time(), 0, hashlib.sha256()
with socket.create_connection(("127.0.0.1", WEB), 5) as s:
    s.sendall(b"GET /down HTTP/1.1\r\n" + H + b"\r\n"); s.settimeout(60)
    _, rest = read_start(s); h.update(rest); got = len(rest)
    while got < size:
        more = s.recv(1 << 20)
        if not more: break
        h.update(more); got += len(more)
wanted, left = hashlib.sha256(), size
while left: n = min(left, len(PIECE)); wanted.update(PIECE[:n]); left -= n
check(f"a download of {size / 10**9} GB", got == size and h.digest() == wanted.digest(), f"{time.time() - began:.1f} s")

began = time.time()
with socket.create_connection(("127.0.0.1", WEB), 5) as s:
    s.settimeout(120)
    s.sendall(b"PUT /up HTTP/1.1\r\n" + H + b"Content-Length: %d\r\n\r\n" % size)
    left = size
    while left: n = min(left, len(PIECE)); s.sendall(PIECE[:n]); left -= n
    _, rest = read_start(s)
    body = rest or s.recv(200)
check(f"an upload of {size / 10**9} GB", body == f"{size} {wanted.hexdigest()}".encode(), f"{time.time() - began:.1f} s")
# Many smaller ones, because a connection that falls asleep does so only sometimes.
def many(kind):
    n = 3_000_000
    for i in range(60):
        try:
            with socket.create_connection(("127.0.0.1", WEB), 5) as s:
                s.settimeout(10)
                if kind == "up": s.sendall(b"PUT /up HTTP/1.1\r\n" + H + b"Content-Length: %d\r\n\r\n" % n + PIECE + PIECE + PIECE[:n - 2 * len(PIECE)])
                else: s.sendall(b"GET /some HTTP/1.1\r\n" + H + b"\r\n")
                _, rest = read_start(s)
                if kind == "up": good = (rest or s.recv(200)).startswith(b"%d " % n)
                else:
                    while len(rest) < n:
                        more = s.recv(1 << 16)
                        if not more: break
                        rest += more
                    good = len(rest) == n
        except OSError: good = False
        if not good: return i
    return 60
def refused():
    with socket.create_connection(("127.0.0.1", WEB), 5) as s:
        s.settimeout(5)
        try:
            s.sendall(b"POST /refuse HTTP/1.1\r\nHost: app.home.example\r\nContent-Length: 3000000\r\n\r\n")
            for _ in range(60): s.sendall(PIECE[:50_000])
        except OSError: pass  # Nekyia may stop reading after the answer.
        try: return s.recv(65536).startswith(b"HTTP/1.1 413")
        except OSError: return False


# On a Mac, a reset throws away what was not read yet, so not every answer has to arrive.
arrived = sum(refused() for _ in range(60))
check("the answer to a refused upload arrives", arrived >= (60 if sys.platform == "linux" else 48), f"{arrived} of 60")
check("60 uploads after each other", (done := many("up")) == 60, done)
check("60 downloads after each other", (done := many("down")) == 60, done)
ws.join()
if messages == 0: check("a WebSocket stays open", False)
check("peak memory", 0 < peak < MEMORY_LIMIT_MB, f"{peak:.1f} MB")

# Changes and damage while it runs.
good = open(routes + "/app.yaml").read()
write(routes + "/new.yaml", route_yaml("new", "new.home.example", "app"))
check("a new route file is used without a restart", soon(lambda: get("new.home.example") == 200))
write(routes + "/app.yaml", good[:len(good) // 2] + "\n  : [damaged")
time.sleep(3)
check("a damaged file leaves its last working version", get("app.home.example") == 200)
write(routes + "/gateway.yaml", open(data + "/gateway.yaml").read().replace("*.home.example", "*.other.example"))
time.sleep(3)
check("a route file cannot widen the boundary", get("app.other.example") == 404)
check("it stops when asked", stop() == 0)
start()
check("routes survive a restart, also from a damaged file", soon(lambda: get("app.home.example") == 200, 3))
write(data + "/saved/files.json", "{")
stop(); start()
check("a damaged saved copy does not stop the other routes", get("new.home.example") in (200, 500) and get("dead.home.example") == 502)
write(routes + "/app.yaml", good)
check("the repaired file is used again", soon(lambda: get("app.home.example") == 200))
log.flush()
check("the log says what is wrong", "ROUTE_FILE_DAMAGED" in open(folder + "/log").read() and "OUTSIDE_BOUNDARY" in open(folder + "/log").read())
check("no key in the log or the saved files", not any("PRIVATE KEY" in open(p, errors="replace").read() for p in [folder + "/log", data + "/saved/files.json"]))
for line in open(folder + "/log"):
    if not line.startswith("{"): check("every line of the log is JSON", False, line[:200]); break
print(f"{len(failed)} failed", *failed, sep="\n  ")
sys.exit(1 if failed else 0)
