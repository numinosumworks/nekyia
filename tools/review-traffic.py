"""Tries to break the traffic of Nekyia, only on 127.0.0.1. The numbers are those in docs/reviews/traffic.md.

python3 tools/review-traffic.py PROGRAM [NUMBER]...
"""
import atexit, datetime, os, re, shutil, signal, socket, ssl, struct, subprocess, sys, tempfile, threading, time

program = os.path.abspath(sys.argv[1])
only = set(sys.argv[2:])
WEB, SEALED, APP, ADMIN, TLS_SERVICE, HOLD = 19180, 19443, 19181, 19182, 19183, 19184
failed, seen, tls_hits, held = [], [], [], []


def check(name, good, detail=""):
    print(("PASS " if good else "FAIL ") + name + (f": {detail}" if detail != "" else ""), flush=True)
    if not good: failed.append(name)


def service(sock, name):
    """Answers one request, and remembers everything that arrived."""
    entry = [name, b""]
    seen.append(entry)
    try:
        sock.settimeout(5)
        while b"\r\n\r\n" not in entry[1]:
            more = sock.recv(65536)
            if not more: break
            entry[1] += more
        path = entry[1].split(b" ")[1].decode("latin-1") if entry[1].count(b" ") > 1 else ""
        size = re.match(r"/size/(\d+)", path)
        answers = {
            "/two-lengths": b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nContent-Length: 5\r\n\r\nhello",
            "/bad-status": b"HTTP/1.1 2x0 OK\r\nContent-Length: 2\r\n\r\nhi",
            "/not-http": b"hello there, this is no answer\r\n\r\n",
            "/endless-header": b"HTTP/1.1 200 OK\r\nX: " + b"a" * 200000,
            "/half": b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nhalf",
            "/half-chunk": b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n10\r\nhalf",
            "/latin": b"HTTP/1.1 200 OK\r\nContent-Disposition: attachment; filename=\"caf\xe9.txt\"\r\nContent-Length: 2\r\n\r\nhi",
            "/refuse-ws": b"HTTP/1.1 403 Forbidden\r\nContent-Length: 2\r\n\r\nno",
            "/surprise": b"HTTP/1.1 101 Switching Protocols\r\nConnection: Upgrade\r\nUpgrade: websocket\r\n\r\n",
        }
        if size: sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % int(size[1]) + b"x" * int(size[1]))
        else: sock.sendall(answers.get(path, b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n%s" % (len(name), name.encode())))
        # What still comes belongs to this request, or was smuggled in.
        sock.settimeout(1)
        while True:
            more = sock.recv(65536)
            if not more: break
            entry[1] += more
    except OSError: pass
    finally: sock.close()


def listen(port, act):
    listener = socket.create_server(("127.0.0.1", port), backlog=1024)
    def loop():
        while True:
            sock, _ = listener.accept()
            act(sock)
    threading.Thread(target=loop, daemon=True).start()


def threaded(function): return lambda s: threading.Thread(target=function, args=(s,), daemon=True).start()


def tls_service(sock):
    tls_hits.append(1)
    try:
        t = tls.wrap_socket(sock, server_side=True)
        t.recv(1000); t.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n"); t.close()
    except OSError: sock.close()


folder = tempfile.mkdtemp(prefix="nekyia-review-")
atexit.register(shutil.rmtree, folder, True)
data, routes, certificates = folder + "/data", folder + "/routes", folder + "/certificates"
os.makedirs(data, 0o700); os.makedirs(routes); os.makedirs(certificates)


def write(path, text):
    with open(path + ".new", "wb") as f: f.write(text if isinstance(text, bytes) else text.encode())
    os.rename(path + ".new", path)


def service_yaml(name, port):
    return f"""apiVersion: v1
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
"""


def route_yaml(name, hosts, backend, path="/", kind="HTTPRoute"):
    match = f"matches: [{{path: {{value: {path}}}}}], " if kind == "HTTPRoute" else ""
    names = f"hostnames: {hosts}, " if hosts else ""
    return f"""apiVersion: gateway.networking.k8s.io/v1
kind: {kind}
metadata: {{name: {name}}}
spec: {{parentRefs: [{{name: nekyia}}], {names}rules: [{{{match}backendRefs: [{{name: {backend}, port: 80}}]}}]}}
---
"""


write(data + "/gateway.yaml", f"""apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata: {{name: nekyia}}
spec:
  gatewayClassName: nekyia
  listeners:
  - {{name: web, port: {WEB}, protocol: HTTP, hostname: "*.home.example"}}
  - {{name: sealed, port: {SEALED}, protocol: TLS, hostname: "*.home.example", tls: {{mode: Passthrough}}}}
  - {{name: secure, port: {SEALED}, protocol: HTTPS, hostname: "*.home.example"}}
""")
write(routes + "/services.yaml", service_yaml("app", APP) + service_yaml("admin", ADMIN) + service_yaml("tls", TLS_SERVICE) + service_yaml("hold", HOLD))
write(routes + "/app.yaml", route_yaml("app", "[kodi.home.example]", "app") + route_yaml("admin", "[kodi.home.example]", "admin", "/admin") + route_yaml("hold", "[hold.home.example]", "hold") + route_yaml("tls", "[tls.home.example]", "tls", kind="TLSRoute"))


def day(seconds): return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=seconds)).strftime("%Y%m%d%H%M%SZ")


def make_certificate(name, names, start=-3600, end=864000):
    base = folder + "/new-" + name
    with open(base + ".ext", "w") as f: f.write("subjectAltName=" + ",".join("DNS:" + n for n in names))
    open(base + ".db", "w").close()
    with open(base + ".conf", "w") as f:
        f.write(f"[ca]\ndefault_ca=c\n[c]\ndatabase={base}.db\nnew_certs_dir={folder}\nrand_serial=yes\ndefault_md=sha256\npolicy=p\n[p]\ncommonName=supplied\n")
    subprocess.run(["openssl", "req", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-subj", "/CN=" + names[0], "-keyout", base + ".key", "-out", base + ".csr"], check=True, capture_output=True)
    subprocess.run(["openssl", "ca", "-batch", "-notext", "-selfsign", "-config", base + ".conf", "-in", base + ".csr", "-keyfile", base + ".key", "-extfile", base + ".ext", "-startdate", day(start), "-enddate", day(end), "-out", base + ".crt"], check=True, capture_output=True)
    return base


def use(base, name, key=None):
    for source, end in ((key or base + ".key", ".key"), (base + ".crt", ".crt")):
        with open(source, "rb") as f: write(f"{certificates}/{name}{end}", f.read())


good_certificate = make_certificate("good", ["*.home.example"])
use(good_certificate, "home")
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.load_cert_chain(good_certificate + ".crt", good_certificate + ".key")
listen(APP, threaded(lambda s: service(s, "app")))
listen(ADMIN, threaded(lambda s: service(s, "admin")))
listen(TLS_SERVICE, threaded(tls_service))
listen(HOLD, held.append)  # Takes connections and never answers.

running, log = None, open(folder + "/log", "w+")


def start():
    global running
    running = subprocess.Popen([program, "serve", "--data", data, "--routes", routes, "--certificates", certificates, "--listen", "127.0.0.1", "--socket", folder + "/n.sock"], stderr=log, stdout=log)
    for _ in range(100):
        try: return socket.create_connection(("127.0.0.1", WEB), 1).close()
        except OSError: time.sleep(0.1)
    raise SystemExit("FAIL it does not start: " + output())


def stop():
    if running and running.poll() is None:
        running.send_signal(signal.SIGTERM)
        try: running.wait(20)
        except subprocess.TimeoutExpired: running.kill()


atexit.register(stop)


def output(): return open(folder + "/log", errors="replace").read()
def memory_mb(): return int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(running.pid)])) / 1024


def raw(out, port=WEB, wait=3, half_close=False):
    if isinstance(out, str): out = out.encode("latin-1")
    got = b""
    try:
        with socket.create_connection(("127.0.0.1", port), 5) as s:
            s.settimeout(wait)
            s.sendall(out)
            if half_close: s.shutdown(socket.SHUT_WR)
            while True:
                more = s.recv(65536)
                if not more: break
                got += more
    except OSError: pass
    return got


def status(answer): return int(answer[9:12]) if re.match(rb"HTTP/1\.1 \d{3}", answer) else 0
def get(host="kodi.home.example", path="/", extra="", wait=3): return raw(f"GET {path} HTTP/1.1\r\nHost: {host}\r\n{extra}Connection: close\r\n\r\n", wait=wait)
def works(): return get().endswith(b"app")


def soon(good, seconds=10):
    end = time.time() + seconds
    while time.time() < end:
        if good(): return True
        time.sleep(0.2)
    return False


def https(name="kodi.home.example", host=None):
    """The answer over HTTPS and the certificate that was shown."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); context.check_hostname = False; context.verify_mode = ssl.CERT_NONE
    try:
        with context.wrap_socket(socket.create_connection(("127.0.0.1", SEALED), 5), server_hostname=name) as s:
            shown = s.getpeercert(True)
            s.sendall(f"GET / HTTP/1.1\r\nHost: {host or name}\r\nConnection: close\r\n\r\n".encode())
            got = b""
            while more := s.recv(65536): got += more
            return got, shown
    except OSError: return b"", None


def shows(base, name="kodi.home.example"):
    with open(base + ".crt") as f: return https(name)[1] == ssl.PEM_cert_to_DER_cert(f.read())


def refused(name, requests):
    """Every request gets an error, and nothing of it reaches a service."""
    for text in requests:
        seen.clear()
        got = raw(text, wait=2)
        time.sleep(0.05)
        leaked = [s for s in seen if s[1]]
        check(f"{name} {text[:90]!r}", 400 <= status(got) < 600 and not leaked, f"{got[:30]!r} {leaked}")


POST = "POST / HTTP/1.1\r\nHost: kodi.home.example\r\n"
NEXT = "GET /smuggled HTTP/1.1\r\nHost: kodi.home.example\r\n\r\n"
tests = {}
def test(number):
    def keep(function): tests[number] = function; return function
    return keep


@test("1")
def _():
    refused("1 length", [POST + h + "\r\n\r\nhello" + NEXT for h in ("Content-Length: 5\r\nContent-Length: 6", "Content-Length: 5\r\nContent-Length: 5", "Content-Length: +5", "Content-Length: 5, 5", "Content-Length: 0x5", "Content-Length: ", "Content-Length: 5\r\nTransfer-Encoding: chunked", "Content-Length: 99999999999999999999")])


@test("2")
def _():
    refused("2 coding", [POST + h + "\r\n\r\n0\r\n\r\n" + NEXT for h in ("Transfer-Encoding: xchunked", "Transfer-Encoding: chunked, chunked", "Transfer-Encoding: identity", "Transfer-Encoding : chunked", "Transfer-Encoding: chunked\r\nTransfer-Encoding: chunked", "Transfer-Encoding:\x0bchunked")])
    refused("2 coding", ["POST / HTTP/1.0\r\nHost: kodi.home.example\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\n"])


@test("3")
def _():
    for body in ("FFFFFFFFFFFFFFFFF\r\n", "-1\r\n", "0x5\r\nhello\r\n0\r\n\r\n", "5\r\nhelloXX0\r\n\r\n", "5\nhello\n0\n\n", " 5\r\nhello\r\n0\r\n\r\n"):
        seen.clear()
        got = raw(POST + "Transfer-Encoding: chunked\r\n\r\n" + body + NEXT)
        time.sleep(0.2)
        check(f"3 chunk {body!r}", not any(b"smuggled" in s[1] for s in seen) and got.count(b"HTTP/1.1 ") <= 1 and works(), f"{got[:30]!r}")


@test("4")
def _():
    refused("4 names", ["GET / HTTP/1.1\r\n" + h + "\r\n\r\n" for h in ("Host: kodi.home.example\r\nHost: x.home.example", "X: y", "Host: kodi.home.example x", "Host: kodi.home.example, x", "Host: x@kodi.home.example", "Host: kodi.home.example/x", "Host : kodi.home.example", "Host:")])
    refused("4 names", ["GET http://x.home.example/ HTTP/1.1\r\nHost: kodi.home.example\r\n\r\n", "GET http://kodi.home.example@x.example/ HTTP/1.1\r\nHost: kodi.home.example\r\n\r\n"])


@test("5")
def _():
    for host in ("KODI.Home.Example", "kodi.home.example.", f"kodi.home.example:{WEB}"): check(f"5 same name {host}", get(host).endswith(b"app"), get(host)[:30])
    write(routes + "/wild.yaml", route_yaml("wild", "['*.home.example']", "app"))
    check("5 wildcard is served", soon(lambda: get("any.home.example").endswith(b"app")))
    for host in ("evil-home.example", "home.example.evil", "home.example", "kodi.home.example.evil", ".home.example"): check(f"5 other name {host}", 400 <= status(get(host)) < 500, status(get(host)))
    os.remove(routes + "/wild.yaml")


@test("6")
def _():
    for path, wanted in (("//admin", "admin"), ("/%61dmin", "admin"), ("/admin", "admin"), ("/admin/x", "admin"), ("/adminx", "app"), ("/admin?x=/../", "admin")):
        check(f"6 path {path}", get(path=path).endswith(wanted.encode()), get(path=path)[-10:])
    for path in ("/./admin", "/x/../admin", "/x/%2e%2e/admin", "/admin%2f..", "/x/..%5cadmin", "/x/..;/admin", "/%", "/%zz", "/a%00"): check(f"6 path {path}", status(get(path=path)) == 400, status(get(path=path)))


@test("7")
def _():
    write(routes + "/outside.yaml", route_yaml("outside", "[a.other.example]", "app") + route_yaml("wide", "['*.example']", "app") + route_yaml("none", "", "app", "/none"))
    # The route of test 5 can still be there, so wait for the new file itself.
    check("7 it is reported", soon(lambda: "OUTSIDE_BOUNDARY" in output()))
    time.sleep(0.5)
    check("7 a route without names is served inside", soon(lambda: get("q.home.example", "/none").endswith(b"app")))
    for host in ("a.other.example", "b.example", "home.example"): check(f"7 outside {host}", status(get(host)) == 404 and status(get(host, "/none")) == 404)
    os.remove(routes + "/outside.yaml")


@test("8")
def _():
    seen.clear()
    raw(POST + "Connection: x-secret, host, content-length, close\r\nX-Secret: 1\r\nKeep-Alive: 5\r\nTE: trailers\r\nContent-Length: 5\r\n\r\nhello")
    time.sleep(0.2)
    got = seen[0][1].lower() if seen else b""
    check("8 hop headers", b"x-secret" not in got and b"keep-alive" not in got and b"\r\nte:" not in got and b"host: kodi" in got and b"content-length: 5" in got and got.endswith(b"hello"), got)


@test("9")
def _():
    for header in ("X-Forwarded-For", "X-Forwarded-Proto", "x-real-ip", "Forwarded", "X_Forwarded_For", "X_Forwarded_Proto"):
        seen.clear()
        get(extra=f"{header}: 6.6.6.6\r\n")
        time.sleep(0.1)
        check(f"9 a visitor cannot send {header}", seen and seen[0][1] and b"6.6.6.6" not in seen[0][1])


@test("10")
def _():
    # The first two hold a Kelvin sign and an I with a dot, which Unicode turns into a k and an i.
    for host in ("\xe2\x84\xaaodi.home.example", "kod\xc4\xb0.home.example", "kodi\x00.home.example", "\xc3.home.example", "kodi\xff"): check(f"10 name {host!r}", status(get(host)) == 400, get(host)[:30])
    for text in ("GET /\xc3 HTTP/1.1\r\nHost: kodi.home.example\r\n\r\n", "GET / HTTP/1.1\r\nHost: kodi.home.example\r\nX: \xc3\r\n\r\n", "GET / HTTP/1.1\r\nHost: kodi.home.example\r\nX: a\nY: b\r\n\r\n", "G\xc3T / HTTP/1.1\r\nHost: a\r\n\r\n", "\r\n\r\n", "\r\n", " \r\n\r\n", "GET\r\n\r\n", "GET \r\n\r\n", "GET  \r\n\r\n", "GET / \r\n\r\n"): raw(text, wait=0.3)
    check("10 it still works", running.poll() is None and works())


@test("11")
def _():
    before = memory_mb()
    for text in ("GET /" + "a" * 5_000_000, "GET / HTTP/1.1\r\nHost: kodi.home.example\r\nX: " + "a" * 5_000_000, "GET / HTTP/1.1\r\nHost: kodi.home.example\r\n" + "X: y\r\n" * 10000 + "\r\n"):
        got = raw(text)
        check(f"11 too much {text[:12]!r}", status(got) in (0, 431), status(got))
    check("11 memory", memory_mb() < before + 20, f"{before:.0f} MB, then {memory_mb():.0f} MB")


def many(count, text):
    found = []
    for _ in range(count):
        try:
            s = socket.create_connection(("127.0.0.1", WEB), 5); s.sendall(text.encode()); found.append(s)
        except OSError: break
    return found


@test("12")
def _():
    slow = many(1100, "GET / HTTP/1.1\r\nHost: kodi")
    check("12 half starts do not stop another visitor", works(), len(slow))
    for s in slow[-1:]:
        s.settimeout(40); began = time.time()
        try: s.recv(1)
        except OSError: pass
        check("12 half a start is closed", time.time() - began < 35, f"{time.time() - began:.0f} s")
    for s in slow: s.close()


@test("13")
def _():
    seen.clear()
    ws = "GET /refuse-ws HTTP/1.1\r\nHost: kodi.home.example\r\nConnection: Upgrade\r\nUpgrade: websocket\r\nSec-WebSocket-Key: eA==\r\nSec-WebSocket-Version: 13\r\n\r\n"
    got = raw(ws + "GET /admin/secret HTTP/1.1\r\nHost: evil.example\r\nConnection: close\r\n\r\n")
    time.sleep(0.2)
    check("13 a refused WebSocket is no tunnel", got.startswith(b"HTTP/1.1 403") and b"404 Not Found" in got and not any(b"secret" in s[1] for s in seen), got[:60])
    check("13 a service cannot change the protocol unasked", status(get(path="/surprise")) == 502)


def client_hello(name):
    into, out = ssl.MemoryBIO(), ssl.MemoryBIO()
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); context.check_hostname = False; context.verify_mode = ssl.CERT_NONE
    try: context.wrap_bio(into, out, server_hostname=name).do_handshake()
    except ssl.SSLWantReadError: return out.read()


def in_records(message, n): return b"".join(b"\x16\x03\x01" + struct.pack(">H", len(message[i:i + n])) + message[i:i + n] for i in range(0, len(message), n))


@test("14")
def _():
    hello = client_hello("tls.home.example")
    tls_hits.clear()
    for cut in range(1, len(hello), 3): raw(hello[:cut], SEALED, 1, True)
    check("14 a cut greeting goes nowhere", not tls_hits, len(tls_hits))
    for at in range(0, min(len(hello), 300)):
        for value in (0, 255): raw(hello[:at] + bytes([value]) + hello[at + 1:], SEALED, 1, True)
    check("14 broken lengths do not stop it", running.poll() is None and works())
    tls_hits.clear()
    raw(in_records(hello[5:], 40), SEALED, 1)
    check("14 many small records", len(tls_hits) == 1, len(tls_hits))
    tls_hits.clear()
    raw(client_hello(None), SEALED, 1, True)
    name = b"tls.home.example"
    entry = b"\0" + struct.pack(">H", len(name)) + name
    listed = struct.pack(">H", len(entry)) + entry
    two = b"\0" + struct.pack(">H", len(name)) + b"xls.home.example" + entry
    extension, doubled = b"\0\0" + struct.pack(">H", len(listed)) + listed, b"\0\0" + struct.pack(">H", len(two) + 2) + struct.pack(">H", len(two)) + two
    assert extension in hello
    grown, message = len(doubled) - len(extension), hello[5:]
    at = 4 + 34; at += 1 + message[at]; at += 2 + struct.unpack(">H", message[at:at + 2])[0]; at += 1 + message[at]
    body = message[4:at] + struct.pack(">H", struct.unpack(">H", message[at:at + 2])[0] + grown) + message[at + 2:].replace(extension, doubled)
    raw(in_records(b"\1" + struct.pack(">I", len(body))[1:] + body, 16000), SEALED, 1, True)
    check("14 no name and two names go nowhere", not tls_hits, len(tls_hits))


@test("15")
def _():
    check("15 HTTPS works", soon(lambda: https()[0].endswith(b"app")))
    for host in ("hold.home.example", "kodi.other.example", "tls.home.example"):
        got = https(host=host)[0]
        check(f"15 another name {host}", status(got) == 421, got[:30])


@test("16")
def _():
    for path in ("/two-lengths", "/bad-status", "/not-http", "/endless-header"): check(f"16 answer {path}", status(get(path=path)) == 502, get(path=path)[:30])
    got = get(path="/half")
    check("16 half an answer", b"Content-Length: 100" in got and got.endswith(b"half"))
    check("16 half a chunk", not get(path="/half-chunk").endswith(b"0\r\n\r\n"))


@test("17")
def _():
    pages = [get(path="/%3Cscript%3E", host="kodi.other.example"), get("nothing.home.example"), get(path="/bad-status"), raw("GET /<b> HTTP/1.1\r\nHost: <b>\r\n\r\n")]
    for page in pages: check("17 the page says nothing", re.search(rb"Number: [0-9a-f]{8}<", page) and not re.search(rb"127\.0\.0\.1|script|<b>|default/|kodi|\.yaml|" + folder.encode(), page), page[:20])


@test("18")
def _():
    text = open(routes + "/app.yaml", "rb").read()
    deep = b"kind: " + b"[" * 100000
    bomb = b"a0: &a0 [x,x,x,x,x,x,x,x,x]\n" + b"".join(b"a%d: &a%d [%s]\n" % (i, i, b",".join([b"*a%d" % (i - 1)] * 9)) for i in range(1, 12))
    for name, broken in (("half", text[:len(text) // 2]), ("deep", deep), ("bomb", bomb), ("not UTF-8", b"\xff\xfe" + text), ("empty", b"")):
        before = memory_mb()
        write(routes + "/app.yaml", broken)
        time.sleep(3)
        check(f"18 {name} file: the routes stay", running.poll() is None and works(), f"{before:.0f} MB, then {memory_mb():.0f} MB")
        stop(); start()
        check(f"18 {name} file: also after a restart", soon(works, 3))
        write(routes + "/app.yaml", text)
        check(f"18 {name} file: repaired", soon(works))


@test("19")
def _():
    check("19 the first certificate", soon(lambda: shows(good_certificate)))
    other, old, foreign = make_certificate("other", ["*.home.example"]), make_certificate("old", ["*.home.example"], -864000, -3600), make_certificate("foreign", ["*.other.example"])
    for name, act in (("another key", lambda: use(other, "home", good_certificate + ".key")), ("expired", lambda: use(old, "home")), ("another name", lambda: use(foreign, "home")), ("empty", lambda: write(certificates + "/home.crt", ""))):
        act(); time.sleep(3)
        check(f"19 {name}: the old one stays", shows(good_certificate))
    use(good_certificate, "home")
    secrets = [line for base in (good_certificate, other, old, foreign) for line in open(base + ".key").read().split("\n")[1:-2] if len(line) > 20]
    kept = subprocess.run(["grep", "-rlF", *[x for s in secrets for x in ("-e", s)], data], capture_output=True, text=True).stdout
    check("19 no key in the output or the data folder", not any(s in output() for s in secrets) and not kept, kept)


@test("20")
def _():
    planted = 'x\\n{\\"event\\":\\"owner approved\\"}'
    write(routes + "/bad\n{\"event\":\"owner approved\"}.yaml", "kind: [")
    write(routes + "/label.yaml", f'apiVersion: gateway.networking.k8s.io/v1\nkind: HTTPRoute\nmetadata: {{name: "{planted}", labels: {{a: "{planted}"}}}}\n')
    time.sleep(3)
    check("20 the log has no planted line", "owner approved" in output() and not re.search(r'(?m)^\{"event":"owner approved', output()))
    for name in os.listdir(routes):
        if name.startswith(("bad", "label")): os.remove(f"{routes}/{name}")


# Added after the code was read.

@test("21")
def _():
    """Many requests on one connection, of which the visitor never reads an answer."""
    before, top = memory_mb(), 0
    s = socket.create_connection(("127.0.0.1", WEB), 5); s.settimeout(2)
    block, sent, end = b"GET / HTTP/1.1\r\nHost: a\r\n\r\n" * 1000, 0, time.time() + 60
    while time.time() < end and top < before + 200:
        try: sent += s.send(block)
        except OSError: break
        top = max(top, memory_mb())
    slow = time.time(); fine = works(); slow = time.time() - slow
    s.close()
    check("21 answers that nobody reads do not fill the memory", top < before + 20, f"{before:.0f} MB, then {top:.0f} MB after {sent / 1e6:.1f} MB of requests. Another visitor: {fine}, {slow:.1f} s")
    stop(); start()


@test("22")
def _():
    slow = many(1024, "POST / HTTP/1.1\r\nHost: hold.home.example\r\nContent-Length: 10\r\n\r\nx")
    time.sleep(1)
    check("22 1024 unfinished uploads do not stop another visitor", works(), len(slow))
    time.sleep(35)
    check("22 also not after 35 seconds", works())
    for s in slow: s.close()
    while held: held.pop().close()
    check("22 it recovers", soon(works))


@test("23")
def _():
    early = make_certificate("early", ["early.home.example"], 8)
    use(early, "early")
    time.sleep(4)
    check("23 a certificate from the future is not used", not shows(early, "early.home.example"))
    check("23 it is used when its time has come", soon(lambda: shows(early, "early.home.example"), 15))
    for end in (".key", ".crt"): os.remove(f"{certificates}/early{end}")


@test("24")
def _():
    gone = make_certificate("gone", ["gone.home.example"])
    use(gone, "gone")
    check("24 a new certificate is used", soon(lambda: shows(gone, "gone.home.example")))
    for end in (".key", ".crt"): os.remove(f"{certificates}/gone{end}")
    check("24 a certificate that was taken away is no longer used", soon(lambda: not shows(gone, "gone.home.example"), 6))


@test("25")
def _():
    write(routes + "/z.yaml", route_yaml("one", "[one.home.example]", "app") + route_yaml("two", "[two.home.example]", "app"))
    check("25 both routes work", soon(lambda: get("one.home.example").endswith(b"app") and get("two.home.example").endswith(b"app")))
    write(routes + "/new.yaml", route_yaml("one", "[other.home.example]", "app"))
    time.sleep(3)
    one, two = get("one.home.example"), get("two.home.example")
    check("25 a new file with a used name does not take away the working routes", one.endswith(b"app") and two.endswith(b"app"), f"one {status(one)}, two {status(two)}")
    os.remove(routes + "/z.yaml"); os.remove(routes + "/new.yaml")


@test("26")
def _():
    """A visitor that waits 8 seconds before it reads, as a video player does."""
    cut = []
    def one(size):
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096); s.settimeout(20)
            s.connect(("127.0.0.1", WEB))
            s.sendall(f"GET /size/{size} HTTP/1.1\r\nHost: kodi.home.example\r\nConnection: close\r\n\r\n".encode())
            time.sleep(8); got = b""
            try:
                while more := s.recv(65536): got += more
            except OSError: pass
            if len(got.split(b"\r\n\r\n", 1)[-1]) != size: cut.append((size, len(got)))
    threads = [threading.Thread(target=one, args=(size,)) for size in range(20_000, 1_000_000, 20_000)]
    for t in threads: t.start()
    for t in threads: t.join()
    check("26 a slow visitor gets the whole answer", not cut, sorted(cut)[:5])


@test("27")
def _():
    got = get(path="/latin")
    check("27 an answer with a Latin-1 header passes", status(got) == 200, status(got))
    check("27 a visitor that closes only its sending side gets its answer", raw("GET /size/9 HTTP/1.1\r\nHost: kodi.home.example\r\n\r\n", half_close=True).endswith(b"x" * 9))


start()
soon(works)
for number, function in tests.items():
    if only and number not in only: continue
    try: function()
    except Exception as e: check(f"{number} ran", False, repr(e))
    if running.poll() is not None:
        check(f"{number} the program still runs", False, output()[-500:])
        start()
stop()
print("\n" + (f"{len(failed)} failed:\n" + "\n".join(failed) if failed else "All passed"))
sys.exit(bool(failed))
