"""Drives the throwaway test: python3 run.py PROGRAM GIGABYTES WEBSOCKET_SECONDS"""
import atexit, base64, hashlib, os, socket, ssl, struct, subprocess, sys, tempfile, threading, time

program, size, ws_seconds = sys.argv[1], int(float(sys.argv[2]) * 10**9), int(sys.argv[3])
PIECE = os.urandom(1 << 20)
LISTEN, HTTP, TLS = 18080, 18081, 18082

def head(sock):
    data = b""
    while b"\r\n\r\n" not in data:
        got = sock.recv(65536)
        if not got: raise EOFError(data)
        data += got
    return data.split(b"\r\n\r\n", 1)

def pieces(total):
    while total > 0:
        n = min(total, len(PIECE))
        yield PIECE[:n]
        total -= n

def digest(total):
    h = hashlib.blake2b()
    for p in pieces(total): h.update(p)
    return h.hexdigest()

def exactly(sock, n, rest=b""):
    while len(rest) < n:
        got = sock.recv(65536)
        if not got: raise EOFError
        rest += got
    return rest[:n], rest[n:]

def read_frame(sock, rest):
    start, rest = exactly(sock, 2, rest)
    n = start[1] & 127
    if n == 126:
        more, rest = exactly(sock, 2, rest); n = struct.unpack(">H", more)[0]
    mask = b""
    if start[1] & 128: mask, rest = exactly(sock, 4, rest)
    body, rest = exactly(sock, n, rest)
    if mask: body = bytes(b ^ mask[i % 4] for i, b in enumerate(body))
    return body, rest

def frame(body, masked):
    n = len(body)
    size_part = bytes([n | (128 if masked else 0)]) if n < 126 else bytes([126 | (128 if masked else 0)]) + struct.pack(">H", n)
    if not masked: return b"\x81" + size_part + body
    mask = os.urandom(4)
    return b"\x81" + size_part + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(body))

def serve(sock):
    start, rest = head(sock)
    line = start.split(b"\r\n")[0]
    if line.startswith(b"GET /down"):
        sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % size)
        for p in pieces(size): sock.sendall(p)
    elif line.startswith(b"PUT /up"):
        h, n = hashlib.blake2b(rest), len(rest)
        while n < size:
            got = sock.recv(1 << 20)
            if not got: break
            h.update(got); n += len(got)
        body = h.hexdigest().encode()
        sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % len(body) + body)
    else:
        key = [l.split(b":", 1)[1].strip() for l in start.split(b"\r\n") if l.lower().startswith(b"sec-websocket-key:")][0]
        accept = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
        sock.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + accept + b"\r\n\r\n")
        try:
            while True:
                body, rest = read_frame(sock, rest)
                sock.sendall(frame(body, False))
        except (EOFError, OSError): pass
    sock.close()

def listen(port, answer):
    s = socket.create_server(("127.0.0.1", port))
    def loop():
        while True:
            c, _ = s.accept()
            threading.Thread(target=answer, args=(c,), daemon=True).start()
    threading.Thread(target=loop, daemon=True).start()

def peak():
    try:
        with open(f"/proc/{gateway.pid}/status") as f:
            return [int(l.split()[1]) / 1024 for l in f if l.startswith("VmHWM")][0]
    except FileNotFoundError:
        return float(subprocess.check_output(["ps", "-o", "rss=", "-p", str(gateway.pid)])) / 1024

work = tempfile.mkdtemp()
subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes", "-days", "2", "-subj", "/CN=photos.home.example",
                "-addext", "subjectAltName=DNS:photos.home.example", "-keyout", f"{work}/key.pem", "-out", f"{work}/cert.pem"], check=True, stderr=subprocess.DEVNULL)
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(f"{work}/cert.pem", f"{work}/key.pem")
def serve_tls(sock):
    s = ctx.wrap_socket(sock, server_side=True); head(s)
    s.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 6\r\n\r\nopened"); s.close()

listen(HTTP, serve); listen(TLS, serve_tls)
log = open(f"{work}/log", "w+")
gateway = subprocess.Popen([program, f"127.0.0.1:{LISTEN}", f"127.0.0.1:{HTTP}", f"127.0.0.1:{TLS}"], stderr=log)
atexit.register(gateway.kill); time.sleep(1); assert gateway.poll() is None, "port in use"
to_gateway = lambda: socket.create_connection(("127.0.0.1", LISTEN))
results = {}

def websocket():
    s = to_gateway()
    s.sendall(b"GET /ws HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n")
    start, rest = head(s)
    assert b" 101 " in start.split(b"\r\n")[0] and b"s3pPLMBiTxaQ9kYGzzhZRbK+xOo=" in start
    began, n = time.time(), 0
    while time.time() - began < ws_seconds:
        body = b"message %d " % n + os.urandom(200 * (n % 5))
        s.sendall(frame(body, True))
        got, rest = read_frame(s, rest)
        assert got == body, "changed message"
        n += 1
        time.sleep(1)
    results["websocket"] = f"{time.time() - began:.0f} s, {n} messages, all unchanged"

ws = threading.Thread(target=websocket); ws.start()

began = time.time(); want = digest(size)
began = time.time(); s = to_gateway(); s.sendall(b"GET /down HTTP/1.1\r\nHost: x\r\n\r\n")
start, rest = head(s); h, n = hashlib.blake2b(rest), len(rest)
while n < size:
    got = s.recv(1 << 20)
    if not got: break
    h.update(got); n += len(got)
assert (n, h.hexdigest()) == (size, want), "the download differs"
results["download"] = f"{n} bytes, checksum correct, {time.time() - began:.1f} s, peak {peak():.1f} MB"

began = time.time(); s = to_gateway(); s.sendall(b"PUT /up HTTP/1.1\r\nHost: x\r\nContent-Length: %d\r\n\r\n" % size)
try:
    for p in pieces(size): s.sendall(p)
except OSError:
    log.seek(0); print(log.read()); raise
start, rest = head(s); body, _ = exactly(s, 128, rest)
assert body.decode() == want, "the upload differs"
results["upload"] = f"{size} bytes, checksum correct, {time.time() - began:.1f} s, peak {peak():.1f} MB"

client = ssl.create_default_context(cafile=f"{work}/cert.pem")
t = client.wrap_socket(to_gateway(), server_hostname="photos.home.example")
t.sendall(b"GET / HTTP/1.1\r\nHost: photos.home.example\r\n\r\n")
start, body = head(t); body, _ = exactly(t, 6, body); assert body == b"opened"
log.seek(0); assert "name photos.home.example" in log.read()
results["name"] = "photos.home.example read, and the service's own certificate reached the client"

ws.join()
for k in ("download", "upload", "websocket", "name"): print(f"{k}: {results[k]}", flush=True)
print(f"peak memory: {peak():.1f} MB")
assert gateway.poll() is None and peak() < 64
gateway.kill()
print("PASS")
