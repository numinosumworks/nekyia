"""Tests that a visitor does not wait long when the machine of a service disappears. The service runs
in its own network, which is then cut. Only for Linux, as root.

python3 tools/lost-test.py PROGRAM
"""
import atexit, os, shutil, socket, subprocess, sys, tempfile, time

NET, WEB, SERVICE = "nekyia-lost", 18290, 18291
HERE, THERE = "10.213.7.1", "10.213.7.2"

if sys.argv[1] == "service":
    listener = socket.create_server((THERE, SERVICE), backlog=16)
    print("ready", flush=True)
    while True:
        sock, _ = listener.accept()
        if os.fork(): sock.close(); continue
        data = b""
        while more := sock.recv(65536):
            data += more
            while b"\r\n\r\n" in data:
                start, data = data.split(b"\r\n\r\n", 1)
                if b"/slow" in start: time.sleep(8)
                sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
        os._exit(0)

program = os.path.abspath(sys.argv[1])
failed = []


def check(name, good, detail=""):
    print(("PASS " if good else "FAIL ") + name + (f": {detail}" if detail != "" else ""), flush=True)
    if not good: failed.append(name)


def ip(*words, needed=True): subprocess.run(["ip", *words], check=needed, stderr=None if needed else subprocess.DEVNULL)


atexit.register(ip, "netns", "del", NET, needed=False)
ip("netns", "add", NET)
ip("link", "add", "nekyia-here", "type", "veth", "peer", "name", "there", "netns", NET)
ip("addr", "add", HERE + "/30", "dev", "nekyia-here"); ip("link", "set", "nekyia-here", "up")
ip("-n", NET, "addr", "add", THERE + "/30", "dev", "there"); ip("-n", NET, "link", "set", "there", "up")
service = subprocess.Popen(["ip", "netns", "exec", NET, sys.executable, os.path.abspath(__file__), "service"], stdout=subprocess.PIPE, start_new_session=True)
atexit.register(lambda: os.killpg(service.pid, 9))
service.stdout.readline()

folder = tempfile.mkdtemp(prefix="nekyia-lost-")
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
with open(routes + "/app.yaml", "w") as f: f.write(f"""apiVersion: v1
kind: Service
metadata: {{name: app}}
spec: {{ports: [{{port: 80}}]}}
---
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata: {{name: app, labels: {{kubernetes.io/service-name: app}}}}
ports: [{{port: {SERVICE}}}]
endpoints: [{{addresses: [{THERE}]}}]
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata: {{name: app}}
spec: {{parentRefs: [{{name: nekyia}}], hostnames: [app.home.example], rules: [{{backendRefs: [{{name: app, port: 80}}]}}]}}
""")
log = open(folder + "/log", "w+")
running = subprocess.Popen([program, "serve", "--data", data, "--routes", routes, "--certificates", certificates, "--listen", "127.0.0.1", "--socket", folder + "/nekyia.sock"], stderr=log, stdout=log)
atexit.register(running.kill)


def ask(s, path):
    """Returns the start of the answer, and how long it took."""
    at = time.time()
    s.sendall(f"GET {path} HTTP/1.1\r\nHost: app.home.example\r\n\r\n".encode())
    try: return s.recv(65536)[:12], time.time() - at
    except TimeoutError: return b"nothing", time.time() - at


for _ in range(100):
    try:
        s = socket.create_connection(("127.0.0.1", WEB), 40)
        if ask(s, "/")[0] == b"HTTP/1.1 200": break
    except OSError: pass
    time.sleep(0.1)
else:
    log.seek(0); print(log.read()); raise SystemExit("FAIL it does not start")

got, took = ask(s, "/slow")
check("a slow service on a used connection gets its time", got == b"HTTP/1.1 200" and took > 7, f"{got} after {took:.1f} s")
ask(s, "/")
ip("-n", NET, "link", "set", "there", "down")
got, took = ask(s, "/after")
check("when the machine is gone, the visitor soon knows", got == b"HTTP/1.1 502" and took < 15, f"{got} after {took:.1f} s")
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
