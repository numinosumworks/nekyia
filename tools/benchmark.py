"""Compares Nekyia with other gateways: size, start, memory, processor time, speed and delay.

python3 tools/benchmark.py PROGRAM OHA RESULT_FOLDER [ROUNDS]

Needs Linux with four processors, Docker, curl, openssl and sudo. It is made for a throwaway machine:
it changes three settings of the network, and removes containers named gateway and service. Every
gateway gets the same processor, the same service behind it and the same requests, one gateway at a
time, and the order changes with each round.
"""
import gzip, json, os, resource, shutil, socket, ssl, statistics, subprocess, sys, tempfile, threading, time

program, oha, out = (os.path.abspath(p) for p in sys.argv[1:4])
rounds = int(sys.argv[4]) if len(sys.argv) > 4 else 3
SECONDS, VISITORS, RATE, WAITING, MANY, BIG = 10, 64, 1000, 500, 500, 2 * 10**9
WEB, SECURE, SERVICE = 8080, 8443, 9000
GATEWAY_CPU, SERVICE_CPU, LOAD_CPUS = "0", "1", "2,3"
NAME = "app.home.example"
IMAGES = {
    "Traefik": "traefik:v3.8.3@sha256:1b619d8d1a5b81c0669c88bb131d09e8fbf578f5105e6d4bc516121ef7db0a09",
    "Caddy": "caddy:2.11.9@sha256:ba5419d52b77fc3e52d78418342ed27f009d9d36dbae790d12a5dfbbde1b4ab7",
    "nginx": "nginx:1.30.9@sha256:3365b0811db5367912f2591c660ec6b4ec3795f3a9e02f675104d1bd25bbb652",
    "HAProxy": "haproxy:3.5.2@sha256:23953a9b5c6125b6d593d95627e511734ca7007973c894f0a5931bb19a9c1455",
    "Envoy": "envoyproxy/envoy:distroless-v1.40.2@sha256:09ca6f2140a61ad8df11779a4a30d52b48433d444466328494f9188c9c35eded",
    "Nekyia": "debian:13-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979",
}
PROGRAMS = {"Traefik": "/usr/local/bin/traefik", "Caddy": "/usr/bin/caddy", "nginx": "/usr/sbin/nginx", "HAProxy": "/usr/local/sbin/haproxy", "Envoy": "/usr/local/bin/envoy"}

folder = tempfile.mkdtemp(prefix="benchmark-")
os.chmod(folder, 0o755)
os.makedirs(out, exist_ok=True)
resource.setrlimit(resource.RLIMIT_NOFILE, (resource.getrlimit(resource.RLIMIT_NOFILE)[1],) * 2)


def run(*args):
    done = subprocess.run(args, capture_output=True, text=True)
    if done.returncode: raise SystemExit(f"{' '.join(args)[:300]}\n{done.stdout[-2000:]}\n{done.stderr[-2000:]}")
    return done.stdout


def write(path, text):
    path = f"{folder}/{path}"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f: f.write(text)


def hosts(many): return [NAME] + [f"s{i}.home.example" for i in range(MANY if many else 0)]


def nginx_text(names):
    head = "worker_processes 1;\nevents { worker_connections 8192; }\nhttp {\n access_log off; server_names_hash_max_size 8192; keepalive_requests 1000000000;\n"
    head += f" upstream app {{ server 127.0.0.1:{SERVICE}; keepalive 128; keepalive_requests 1000000000; }}\n"
    return head + "".join(f""" server {{ listen 127.0.0.1:{WEB}; listen 127.0.0.1:{SECURE} ssl; server_name {n};
  ssl_certificate /c/cert.pem; ssl_certificate_key /c/key.pem;
  location / {{ proxy_pass http://app; proxy_http_version 1.1; proxy_set_header Connection ""; proxy_set_header Host $host; }} }}\n""" for n in names) + "}\n"


def haproxy_text(names):
    return f"""global
  nbthread 1
  maxconn 8192
defaults
  mode http
  timeout connect 5s
  timeout client 75s
  timeout server 75s
frontend web
  bind 127.0.0.1:{WEB}
  bind 127.0.0.1:{SECURE} ssl crt /c/both.pem alpn http/1.1
  use_backend %[req.hdr(host),field(1,:),lower,map(/c/hosts.map)]
""" + "".join(f"backend b{i}\n  server s 127.0.0.1:{SERVICE}\n" for i in range(len(names)))


def caddy_text(names):
    return "{\n admin off\n auto_https off\n servers {\n  protocols h1\n }\n}\n" + "".join(f"""http://{n}:{WEB} {{
 bind 127.0.0.1
 reverse_proxy 127.0.0.1:{SERVICE}
}}
https://{n}:{SECURE} {{
 bind 127.0.0.1
 tls /c/cert.pem /c/key.pem
 reverse_proxy 127.0.0.1:{SERVICE}
}}
""" for n in names)


def traefik_text(names):
    routers = {}
    for i, n in enumerate(names):
        routers[f"w{i}"] = {"rule": f"Host(`{n}`)", "entryPoints": ["web"], "service": "app"}
        routers[f"s{i}"] = {"rule": f"Host(`{n}`)", "entryPoints": ["secure"], "service": "app", "tls": {}}
    return json.dumps({"http": {"routers": routers, "services": {"app": {"loadBalancer": {"servers": [{"url": f"http://127.0.0.1:{SERVICE}"}]}}}},
                       "tls": {"certificates": [{"certFile": "/c/cert.pem", "keyFile": "/c/key.pem"}]}})


def envoy_text(names):
    api = "type.googleapis.com/envoy.extensions."
    def listener(port, more):
        manager = {"@type": api + "filters.network.http_connection_manager.v3.HttpConnectionManager", "stat_prefix": "web", "strip_any_host_port": True,
                   "http_filters": [{"name": "envoy.filters.http.router", "typed_config": {"@type": api + "filters.http.router.v3.Router"}}],
                   "route_config": {"virtual_hosts": [{"name": n, "domains": [n], "routes": [{"match": {"prefix": "/"}, "route": {"cluster": "app", "timeout": "0s"}}]} for n in names]}}
        return {"address": {"socket_address": {"address": "127.0.0.1", "port_value": port}}, "filter_chains": [{"filters": [{"name": "envoy.filters.network.http_connection_manager", "typed_config": manager}], **more}]}
    pair = {"certificate_chain": {"filename": "/c/cert.pem"}, "private_key": {"filename": "/c/key.pem"}}
    lock = {"transport_socket": {"name": "envoy.transport_sockets.tls", "typed_config": {"@type": api + "transport_sockets.tls.v3.DownstreamTlsContext", "common_tls_context": {"alpn_protocols": ["http/1.1"], "tls_certificates": [pair]}}}}
    return json.dumps({"static_resources": {"listeners": [listener(WEB, {}), listener(SECURE, lock)], "clusters": [
        {"name": "app", "type": "STATIC", "connect_timeout": "5s", "load_assignment": {"cluster_name": "app", "endpoints": [{"lb_endpoints": [{"endpoint": {"address": {"socket_address": {"address": "127.0.0.1", "port_value": SERVICE}}}}]}]}}]}})


def nekyia_files(place, names):
    write(f"{place}/data/gateway.yaml", f"""apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata: {{name: nekyia, namespace: default}}
spec:
  gatewayClassName: nekyia
  listeners:
  - {{name: web, port: {WEB}, protocol: HTTP, hostname: "*.home.example"}}
  - {{name: secure, port: {SECURE}, protocol: HTTPS, hostname: "*.home.example"}}
""")
    os.chmod(f"{folder}/{place}/data", 0o700)
    write(f"{place}/routes/app.yaml", f"""apiVersion: v1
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
""" + "".join(f"""---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata: {{name: r{i}, namespace: default}}
spec:
  parentRefs: [{{name: nekyia}}]
  hostnames: ["{n}"]
  rules: [{{backendRefs: [{{name: app, port: 80}}]}}]
""" for i, n in enumerate(names)))
    os.makedirs(f"{folder}/{place}/certificates")
    shutil.copy(f"{folder}/few/cert.pem", f"{folder}/{place}/certificates/home.crt")
    shutil.copy(f"{folder}/few/key.pem", f"{folder}/{place}/certificates/home.key")


def prepare():
    for place in ["few", "many"]: os.makedirs(f"{folder}/{place}")
    run("openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "2", "-subj", "/CN=home.example", "-addext", "subjectAltName=DNS:*.home.example", "-addext", "basicConstraints=critical,CA:FALSE",
        "-keyout", f"{folder}/few/key.pem", "-out", f"{folder}/few/cert.pem")
    # Without CA:FALSE, openssl makes a certificate that Nekyia refuses for a server.
    # A throwaway key: some gateways do not run as the user who made it.
    os.chmod(f"{folder}/few/key.pem", 0o644)
    for f in ["key.pem", "cert.pem"]: shutil.copy(f"{folder}/few/{f}", f"{folder}/many/{f}")
    for place, names in [("few", hosts(False)), ("many", hosts(True))]:
        write(f"{place}/both.pem", open(f"{folder}/few/cert.pem").read() + open(f"{folder}/few/key.pem").read())
        write(f"{place}/nginx.conf", nginx_text(names))
        write(f"{place}/haproxy.cfg", haproxy_text(names))
        write(f"{place}/hosts.map", "".join(f"{n} b{i}\n" for i, n in enumerate(names)))
        write(f"{place}/Caddyfile", caddy_text(names))
        write(f"{place}/traefik.yaml", traefik_text(names))
        write(f"{place}/envoy.json", envoy_text(names))
        nekyia_files(f"{place}/nekyia", names)
    write("service/nginx.conf", f"""worker_processes 1;
events {{ worker_connections 16384; }}
http {{ access_log off; sendfile on; keepalive_requests 1000000000;
 server {{ listen 127.0.0.1:{SERVICE} backlog=4096;
  location = / {{ default_type text/plain; return 200 "{'x' * 1024}"; }}
  location = /big {{ root /c; }} }} }}
""")
    with open(f"{folder}/service/big", "wb") as f: f.truncate(BIG)
    # Many short connections on one machine would use up its ports.
    run("sudo", "sysctl", "-w", "net.ipv4.ip_local_port_range=10240 65535", "net.ipv4.tcp_tw_reuse=1", "net.core.somaxconn=4096")
    for image in IMAGES.values(): run("docker", "pull", "--quiet", image)


COMMANDS = {
    "Traefik": [f"--entryPoints.web.address=127.0.0.1:{WEB}", f"--entryPoints.secure.address=127.0.0.1:{SECURE}", "--providers.file.filename=/c/traefik.yaml", "--global.checkNewVersion=false", "--global.sendAnonymousUsage=false"],
    "Caddy": ["caddy", "run", "--config", "/c/Caddyfile", "--adapter", "caddyfile"],
    "nginx": ["nginx", "-g", "daemon off;", "-c", "/c/nginx.conf"],
    "HAProxy": ["haproxy", "-W", "-db", "-f", "/c/haproxy.cfg"],
    "Envoy": ["-c", "/c/envoy.json", "--concurrency", "1", "--log-level", "warning"],
    "Nekyia": ["/program", "serve", "--data", "/c/nekyia/data", "--routes", "/c/nekyia/routes", "--certificates", "/c/nekyia/certificates", "--listen", "127.0.0.1", "--socket", "/tmp/nekyia.sock"],
}


def fetch():
    """Whether one request works."""
    try:
        with socket.create_connection(("127.0.0.1", WEB), 1) as s:
            s.settimeout(2)
            s.sendall(f"GET / HTTP/1.1\r\nHost: {NAME}\r\nConnection: close\r\n\r\n".encode())
            return s.recv(64).startswith(b"HTTP/1.1 200")
    except OSError: return False


class Gateway:
    def __init__(self, name, place="few"):
        self.name = name
        run("docker", "rm", "--force", "gateway")
        more = ["--user", f"{os.getuid()}:{os.getgid()}", "--volume", f"{program}:/program:ro"] if name == "Nekyia" else ["--user", "0:0"]
        run("docker", "create", "--name", "gateway", "--network", "host", "--cpuset-cpus", GATEWAY_CPU, "--memory", "1g", "--ulimit", "nofile=65536:65536",
            "--volume", f"{folder}/{place}:/c", *more, IMAGES[name], *COMMANDS[name])
        run("docker", "start", "gateway")
        end = time.time() + 30
        while not fetch():
            if time.time() > end:
                done = subprocess.run(["docker", "logs", "--tail", "40", "gateway"], capture_output=True, text=True)
                raise SystemExit(f"{name} does not answer\n{done.stdout}\n{done.stderr}")
            time.sleep(0.002)
        now = float(open("/proc/uptime").read().split()[0])
        pid = run("docker", "inspect", "--format", "{{.State.Pid}}", "gateway").strip()
        # When the process began, in seconds since the machine started. Right to about 0.01 seconds.
        began = int(open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[19]) / os.sysconf("SC_CLK_TCK")
        self.start_ms = (now - began) * 1000
        self.group = "/sys/fs/cgroup" + open(f"/proc/{pid}/cgroup").read().split("::")[1].strip()

    def cpu(self): return int(open(self.group + "/cpu.stat").read().split()[1])

    def memory(self):
        """What its processes use, in MB. Memory that they share counts once."""
        total = 0
        for pid in open(self.group + "/cgroup.procs").read().split():
            text = run("sudo", "cat", f"/proc/{pid}/smaps_rollup")
            total += int(next(l for l in text.splitlines() if l.startswith("Pss:")).split()[1])
        return total * 1024 / 1e6

    def stop(self): run("docker", "rm", "--force", "gateway")


def load(port, *more, seconds=SECONDS):
    scheme = "https" if port == SECURE else "http"
    text = run("taskset", "-c", LOAD_CPUS, oha, "--no-tui", "--output-format", "json", "--http-version", "1.1", "--insecure", "--no-pre-lookup", "-z", f"{seconds}s", "-w",
               "--connect-to", f"{NAME}:{port}:127.0.0.1:{port}", *more, f"{scheme}://{NAME}:{port}/")
    r = json.loads(text)
    codes = r["statusCodeDistribution"]
    good = codes.get("200", 0)
    return {"good": good, "bad": sum(codes.values()) - good + sum(r["errorDistribution"].values()), "each_second": good / r["summary"]["total"],
            "p50_ms": (r["latencyPercentiles"]["p50"] or 0) * 1000, "p99_ms": (r["latencyPercentiles"]["p99"] or 0) * 1000}


def big(port):
    scheme = "https" if port == SECURE else "http"
    text = run("taskset", "-c", LOAD_CPUS, "curl", "--silent", "--insecure", "--http1.1", "--output", "/dev/null", "--resolve", f"{NAME}:{port}:127.0.0.1",
               "--write-out", "%{size_download} %{time_total}", f"{scheme}://{NAME}:{port}/big")
    size, seconds = text.split()
    if int(float(size)) != BIG: raise SystemExit(f"only {size} bytes arrived")
    return BIG / float(seconds) / 1e6


def hold(gateway):
    """The memory with many visitors that wait after one request each."""
    trust = ssl._create_unverified_context()
    held = []
    for _ in range(WAITING):
        s = trust.wrap_socket(socket.create_connection(("127.0.0.1", SECURE), 5), server_hostname=NAME)
        s.sendall(f"GET / HTTP/1.1\r\nHost: {NAME}\r\n\r\n".encode())
        if not s.recv(4096).startswith(b"HTTP/1.1 200"): raise SystemExit(f"{gateway.name} refuses a visitor who waits")
        held.append(s)
    time.sleep(2)
    used = gateway.memory()
    for s in held: s.close()
    return used


def measured(gateway, work):
    """The result of `work`, the processor time of the gateway in µs, and its highest memory in MB."""
    peak, done = [0.0], threading.Event()
    def watch():
        while not done.is_set():
            peak[0] = max(peak[0], gateway.memory())
            done.wait(0.5)
    watcher = threading.Thread(target=watch)
    watcher.start()
    before = gateway.cpu()
    try: result = work()
    finally:
        done.set()
        watcher.join()
    return result, gateway.cpu() - before, peak[0]


def one_round(name):
    r = {}
    g = Gateway(name)
    r["start_ms"] = g.start_ms
    time.sleep(3)
    r["idle_mb"] = g.memory()
    r["waiting_mb"] = hold(g)
    for key, port, more in [("http", WEB, []), ("https", SECURE, []), ("http_new", WEB, ["--disable-keepalive"]), ("https_new", SECURE, ["--disable-keepalive"]), ("steady", WEB, ["-q", str(RATE), "--latency-correction"])]:
        load(port, "-c", "16", seconds=2)
        got, cpu, peak = measured(g, lambda: load(port, "-c", str(VISITORS), *more))
        for k, v in got.items(): r[f"{key}_{k}"] = v
        r[f"{key}_cpu_us"] = cpu / max(1, got["good"])
        r[f"{key}_peak_mb"] = peak
        time.sleep(1)
    for key, port in [("big_http", WEB), ("big_https", SECURE)]:
        speed, cpu, _ = measured(g, lambda: big(port))
        r[f"{key}_mb_s"], r[f"{key}_cpu_s_gb"] = speed, cpu / 1e6 / (BIG / 1e9)
    g.stop()
    g = Gateway(name, "many")
    time.sleep(2)
    r["many_mb"] = g.memory()
    got, cpu, _ = measured(g, lambda: load(WEB, "-c", str(VISITORS)))
    r["many_each_second"], r["many_bad"], r["many_cpu_us"] = got["each_second"], got["bad"], cpu / max(1, got["good"])
    g.stop()
    return r


def sizes(name):
    path = f"{folder}/program"
    if name == "Nekyia": shutil.copy(program, path)
    else:
        made = run("docker", "create", IMAGES[name]).strip()
        run("docker", "cp", "--follow-link", f"{made}:{PROGRAMS[name]}", path)
        run("docker", "rm", made)
    data = open(path, "rb").read()
    return {"program_mb": len(data) / 1e6, "packed_mb": len(gzip.compress(data, 9)) / 1e6, "image_mb": None if name == "Nekyia" else int(run("docker", "image", "inspect", "--format", "{{.Size}}", IMAGES[name])) / 1e6}


prepare()
run("docker", "run", "--detach", "--name", "service", "--network", "host", "--cpuset-cpus", SERVICE_CPU, "--ulimit", "nofile=65536:65536", "--volume", f"{folder}/service:/c:ro",
    IMAGES["nginx"], "nginx", "-g", "daemon off;", "-c", "/c/nginx.conf")
time.sleep(2)
names = list(IMAGES)
result = {"machine": run("lscpu"), "kernel": os.uname().release, "images": IMAGES, "rounds": rounds, "sizes": {n: sizes(n) for n in names}, "direct": [], "runs": {n: [] for n in names}}
# A setting that does not work shows here, and not after half an hour.
for name in names:
    for place in ["few", "many"]:
        g = Gateway(name, place)
        hold(g)
        for port in [WEB, SECURE]:
            if not load(port, "-c", "16", seconds=1)["good"]: raise SystemExit(f"{name} answers nothing on port {port}")
            big(port)
        g.stop()
    print(name, "works", flush=True)
for i in range(rounds):
    result["direct"].append({**load(SERVICE, "-c", str(VISITORS)), "new": load(SERVICE, "-c", str(VISITORS), "--disable-keepalive")["each_second"], "big_mb_s": big(SERVICE)})
    first = i * 2 % len(names)
    for name in names[first:] + names[:first]:
        got = one_round(name)
        result["runs"][name].append(got)
        print(i + 1, name, json.dumps({k: round(v, 2) for k, v in got.items()}), flush=True)
        with open(f"{out}/result.json", "w") as f: json.dump(result, f, indent=1)
run("docker", "rm", "--force", "service")


def middle(name, key): return statistics.median(r[key] for r in result["runs"][name])


ROWS = [("Program (MB)", "program_mb", 1), ("Program, packed with gzip (MB)", "packed_mb", 1), ("Its container image, unpacked (MB)", "image_mb", 0),
        ("Start until the first answer (ms)", "start_ms", 0), ("Memory, idle (MB)", "idle_mb", 1), (f"Memory, {WAITING} visitors waiting on HTTPS (MB)", "waiting_mb", 1),
        ("Highest memory under load, HTTPS (MB)", "https_peak_mb", 1), (f"Memory, idle, {MANY + 1} routes (MB)", "many_mb", 1),
        ("HTTP (requests/s)", "http_each_second", 0), ("HTTPS (requests/s)", "https_each_second", 0), (f"HTTP, {MANY + 1} routes (requests/s)", "many_each_second", 0),
        ("HTTP, new connection each time (requests/s)", "http_new_each_second", 0), ("HTTPS, new connection each time (requests/s)", "https_new_each_second", 0),
        ("Processor time, HTTP (µs/request)", "http_cpu_us", 0), ("Processor time, HTTPS (µs/request)", "https_cpu_us", 0),
        (f"Delay at {RATE} requests/s, half of all below (ms)", "steady_p50_ms", 2), (f"Delay at {RATE} requests/s, 99% below (ms)", "steady_p99_ms", 2),
        ("Large download, HTTP (MB/s)", "big_http_mb_s", 0), ("Large download, HTTPS (MB/s)", "big_https_mb_s", 0),
        ("Processor time, HTTPS download (s/GB)", "big_https_cpu_s_gb", 2)]
order = ["Nekyia"] + [n for n in names if n != "Nekyia"]
lines = ["| | " + " | ".join(order) + " |", "|---|" + "---:|" * len(order)]
for label, key, digits in ROWS:
    values = [result["sizes"][n][key] if key in result["sizes"][n] else middle(n, key) for n in order]
    lines.append(f"| {label} | " + " | ".join("–" if v is None else f"{v:,.{digits}f}" for v in values) + " |")
direct = [statistics.median(d[k] for d in result["direct"]) for k in ["each_second", "new", "big_mb_s"]]
lines += ["", "Directly to the service: {:,.0f} requests/s, {:,.0f} with a new connection each time, {:,.0f} MB/s.".format(*direct)]
bad = {f"{n} {k[:-4]}": sum(r[k] for r in result["runs"][n]) for n in order for k in result["runs"][n][0] if k.endswith("_bad")}
lines += ["", "Requests without a good answer: " + (", ".join(f"{k} {v}" for k, v in bad.items() if v) or "none") + "."]
with open(f"{out}/table.md", "w") as f: f.write("\n".join(lines) + "\n")
print("\n".join(lines))
