#!/usr/bin/env python3
"""Lets Nekyia follow a cluster that is played by this program, also when it breaks.

Use: python3 tools/fake-cluster-test.py PROGRAM

It needs openssl, listens only on 127.0.0.1 and works in a temporary folder.
"""
import base64
import copy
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
import urllib.error
import urllib.request

PROGRAM = os.path.abspath(sys.argv[1])
HTTP, HTTPS, SERVICE, API = 18190, 18590, 18191, 18643
TOKEN = "token-of-the-fake-cluster"
GATEWAY = "gateway.networking.k8s.io/v1"
failed = []


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {more}"), flush=True)
    if not good:
        failed.append(name)


def meta(name, space="web", **more):
    return {"name": name, "namespace": space, "generation": 1, "resourceVersion": "1", "annotations": {"note": "secret-in-a-note"}, **more}


def route(name, host):
    return {"metadata": meta(name), "spec": {"parentRefs": [{"group": "gateway.networking.k8s.io", "kind": "Gateway", "name": "home"}], "hostnames": [host],
                                              "rules": [{"backendRefs": [{"kind": "Service", "name": "files", "port": 80}]}]}}


# The address of the service is not in this list: the cluster may not send traffic to this server
# itself, so these routes answer 503, which still shows that the route is known.
objects = {
    f"/apis/{GATEWAY}/gatewayclasses": ("GatewayClass", GATEWAY, [{"metadata": {"name": "nekyia", "generation": 1, "resourceVersion": "1"}, "spec": {"controllerName": "numinosumworks.github.io/nekyia"}}]),
    f"/apis/{GATEWAY}/gateways": ("Gateway", GATEWAY, [{"metadata": meta("home"), "spec": {"gatewayClassName": "nekyia", "listeners": [
        {"name": "http", "port": HTTP, "protocol": "HTTP"}]}}]),
    f"/apis/{GATEWAY}/httproutes": ("HTTPRoute", GATEWAY, [route("files", "files.home.example"), route("far", "far.other.example")]),
    f"/apis/{GATEWAY}/tlsroutes": ("TLSRoute", GATEWAY, []),
    f"/apis/{GATEWAY}/referencegrants": ("ReferenceGrant", GATEWAY, []),
    "/api/v1/services": ("Service", "v1", [{"metadata": meta("files"), "spec": {"ports": [{"port": 80}]}}]),
    "/api/v1/namespaces": ("Namespace", "v1", [{"metadata": {"name": "web"}}]),
    "/apis/discovery.k8s.io/v1/endpointslices": ("EndpointSlice", "discovery.k8s.io/v1", []),
}
connections = set()
managers = set()
patches, asked = [], {"connections": 0, "requests": 0, "wrong": 0}
trouble = {"kind": ""}
lock = threading.Lock()


class Api(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self):
        super().setup()
        asked["connections"] += 1
        connections.add(self.connection)

    def reply(self, status, body):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        asked["requests"] += 1
        if self.headers.get("Authorization") == f"Bearer {TOKEN}":
            return True
        asked["wrong"] += 1
        self.reply(401, b"{}")
        return False

    def do_GET(self):
        if not self.allowed():
            return
        with lock:
            kind, version, items = objects[self.path]
            if trouble["kind"] == kind:
                return self.reply(*trouble["answer"])
            body = json.dumps({"kind": f"{kind}List", "apiVersion": version, "metadata": {"resourceVersion": str(time.time())}, "items": items}).encode()
        self.reply(200, body)

    def do_PATCH(self):
        if not self.allowed():
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.path, _, query = self.path.partition("?")
        managers.add(query)
        parts = self.path.split("/")
        plural, name = parts[-3], parts[-2]
        with lock:
            for _, _, items in [objects[f"/apis/{GATEWAY}/{plural}"]]:
                for one in items:
                    if one["metadata"]["name"] == name:
                        if body["metadata"]["resourceVersion"] != one["metadata"]["resourceVersion"]:
                            return self.reply(409, b"{}")
                        one.setdefault("status", {}).update(body["status"])
                        one["metadata"]["resourceVersion"] = str(int(one["metadata"]["resourceVersion"]) + 1)
            patches.append((self.path, self.headers.get("Content-Type"), body))
        self.reply(200, b"{}")

    def log_message(self, *_):
        pass


class ApiServer(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, *_):
        """Broken connections are a part of this test."""


folder = tempfile.mkdtemp(prefix="nekyia-cluster-")
data, routes, certificates, sock = (os.path.join(folder, name) for name in ("data", "routes", "certificates", "n.sock"))
for name in (data, routes, certificates):
    os.mkdir(name, 0o700)


def openssl(*words):
    subprocess.run(["openssl", *words], check=True, capture_output=True, cwd=folder)


def make_authority(name):
    with open(os.path.join(folder, "ext"), "w") as file:
        file.write("subjectAltName=IP:127.0.0.1\n")
    openssl("req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", f"{name}-ca.key", "-out", f"{name}-ca.pem", "-days", "2",
            "-subj", f"/CN={name}", "-addext", "basicConstraints=critical,CA:TRUE", "-addext", "keyUsage=critical,keyCertSign")
    openssl("req", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", f"{name}.key", "-out", f"{name}.csr", "-subj", "/CN=api")
    openssl("x509", "-req", "-in", f"{name}.csr", "-CA", f"{name}-ca.pem", "-CAkey", f"{name}-ca.key", "-CAcreateserial", "-out", f"{name}.pem", "-days", "2", "-extfile", "ext")


def start_api(name):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.load_cert_chain(os.path.join(folder, f"{name}.pem"), os.path.join(folder, f"{name}.key"))
    # A real cluster also asks for a certificate of the client, and takes none as an answer.
    context.verify_mode = ssl.CERT_OPTIONAL
    context.load_verify_locations(os.path.join(folder, f"{name}-ca.pem"))
    server = ApiServer(("127.0.0.1", API), Api)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def stop_api(server):
    server.shutdown()
    server.server_close()
    # Also the connections that are open. A cluster that is off answers nobody.
    for one in list(connections):
        try:
            one.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
    connections.clear()


def get(host):
    request = urllib.request.Request(f"http://127.0.0.1:{HTTP}/", headers={"Host": host})
    try:
        with urllib.request.urlopen(request, timeout=5) as answer:
            return answer.status
    except urllib.error.HTTPError as error:
        return error.code
    except OSError:
        return 0


def tool(*words):
    done = subprocess.run([PROGRAM, *words, "--json", "--socket", sock], capture_output=True, text=True, timeout=60, cwd=folder)
    return json.loads(done.stdout)


def wait(what, seconds=25):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return True
        time.sleep(0.3)
    return False


def start():
    log = open(os.path.join(folder, "log"), "ab")
    program = subprocess.Popen([PROGRAM, "serve", "--data", data, "--routes", routes, "--certificates", certificates, "--listen", "127.0.0.1",
                                "--socket", sock, "--http", str(HTTP), "--https", str(HTTPS)], stdout=log, stderr=log)
    if not wait(lambda: os.path.exists(sock), 10):
        sys.exit("Nekyia did not start")
    return program


def stop(program):
    program.terminate()
    program.wait(30)


def state(plural, name):
    with lock:
        for one in objects[f"/apis/{GATEWAY}/{plural}"][2]:
            if one["metadata"]["name"] == name:
                return copy.deepcopy(one.get("status", {}))


def reasons(plural, name):
    found = state(plural, name)
    listed = found.get("conditions", []) + [c for p in found.get("parents", []) for c in p["conditions"]]
    return {c["type"]: (c["status"], c["reason"]) for c in listed}


make_authority("good")
make_authority("other")
with open(os.path.join(data, "gateway.yaml"), "w") as file:
    file.write(f"apiVersion: {GATEWAY}\nkind: Gateway\nmetadata: {{name: nekyia}}\nspec: {{gatewayClassName: nekyia, listeners: [{{name: a, port: {HTTP}, protocol: HTTP, hostname: '*.home.example'}}]}}\n")
with open(os.path.join(data, "cluster.json"), "w") as file:
    json.dump({"server": f"https://127.0.0.1:{API}", "ca": open(os.path.join(folder, "good-ca.pem")).read(), "token": TOKEN, "address": "192.168.1.2"}, file)

api = start_api("good")
program = start()
try:
    check("a route of the cluster is served", wait(lambda: get("files.home.example") == 503), get("files.home.example"))
    check("the route says so in the cluster", wait(lambda: reasons("httproutes", "files").get("Accepted") == ("True", "Accepted")), state("httproutes", "files"))
    check("a route outside the boundary is not served, and says so", get("far.other.example") == 404 and reasons("httproutes", "far").get("Accepted") == ("False", "OutsideBoundary"), state("httproutes", "far"))
    check("the Gateway and its class are ready", reasons("gateways", "home").get("Programmed") == ("True", "Programmed") and reasons("gatewayclasses", "nekyia").get("Accepted") == ("True", "Accepted"), state("gateways", "home"))
    check("Nekyia signs every status with its own name", managers == {"fieldManager=nekyia"}, managers)
    check("a status is a merge patch", all(kind == "application/merge-patch+json" for _, kind, _ in patches))
    count, before = len(patches), dict(asked)
    time.sleep(10)
    check("nothing is written again while nothing changes", len(patches) == count, patches[count:])
    check("one connection is used for many requests", asked["connections"] - before["connections"] <= 1 and asked["requests"] - before["requests"] >= 16, (before, asked))
    check("status shows the cluster", tool("status").get("cluster") == "connected")

    # Another program writes into the status at the same time.
    with lock:
        one = objects[f"/apis/{GATEWAY}/httproutes"][2][0]
        one["status"]["parents"].insert(0, {"parentRef": {"name": "else"}, "controllerName": "example.com/other", "conditions": []})
        one["metadata"]["generation"] = 2
        one["metadata"]["resourceVersion"] = "50"
    ours = lambda: [p for p in state("httproutes", "files")["parents"] if p["controllerName"].endswith("/nekyia")]
    check("the status follows the newest version", wait(lambda: ours() and ours()[0]["conditions"][0]["observedGeneration"] == 2), state("httproutes", "files"))
    check("the part of the other program stays", any(p["controllerName"] == "example.com/other" for p in state("httproutes", "files")["parents"]))

    # Answers that are wrong, half or far too large change nothing.
    for name, answer in (("an error", (500, b"{}")), ("half an answer", (200, b'{"kind":"HTTPRouteList","items":[{"metadata":')), ("another list", (200, b'{"kind":"SecretList","items":[]}')),
                         ("no list", (200, b"[1,2]")), ("a list that never ends", (200, b'{"kind":"HTTPRouteList","items":[' + b" " * 17_000_000 + b"]}"))):
        trouble.update(kind="HTTPRoute", answer=answer)
        good = wait(lambda: tool("status").get("cluster") == "unreachable")
        check(f"{name} is reported, and the routes stay", good and get("files.home.example") == 503, tool("status"))
        trouble.update(kind="")
        check(f"after {name}, it connects again by itself", wait(lambda: tool("status").get("cluster") == "connected"))

    # The cluster is off.
    stop_api(api)
    check("without the cluster, status says CLUSTER_UNREACHABLE", wait(lambda: any(f["code"] == "CLUSTER_UNREACHABLE" for f in tool("status")["faults"])), tool("status"))
    check("without the cluster, its routes are served", get("files.home.example") == 503)
    stop(program)
    program = start()
    check("they are also served after a restart", get("files.home.example") == 503, get("files.home.example"))

    # Somebody else answers at the address of the cluster.
    before = dict(asked)
    api = start_api("other")
    time.sleep(8)
    check("a server with another certificate gets no token", asked["requests"] == before["requests"], asked)
    check("the fault says so", any("another certificate" in f["cause"] for f in tool("status")["faults"]), tool("status")["faults"])
    stop_api(api)

    with lock:
        objects[f"/apis/{GATEWAY}/httproutes"][2][0]["spec"]["hostnames"] = ["new.home.example"]
    api = start_api("good")
    check("when the cluster is back, its new routes are used", wait(lambda: get("new.home.example") == 503) and get("files.home.example") == 404)

    # The emergency stop freezes the cluster too.
    tool("pause")
    with lock:
        objects[f"/apis/{GATEWAY}/httproutes"][2][0]["spec"]["hostnames"] = ["late.home.example"]
    time.sleep(8)
    check("during the stop, the cluster changes nothing", get("late.home.example") == 404 and get("new.home.example") == 503)
    os.remove(os.path.join(data, "paused.json"))
    check("after the stop, it does", wait(lambda: get("late.home.example") == 503))

    # A damaged copy is read from the cluster again.
    stop(program)
    with open(os.path.join(data, "saved", "cluster.json"), "r+") as file:
        text = file.read()
        file.seek(0)
        file.write(text.replace("late.home.example", "evil.home.example"))
    program = start()
    check("a damaged copy is not used", get("evil.home.example") == 404)
    check("the routes come from the cluster again", wait(lambda: get("late.home.example") == 503))

    # The same cluster, from a configuration of kubectl, as Rubedo gives one.
    os.remove(os.path.join(data, "cluster.json"))
    check("without its access, there is no cluster", wait(lambda: "cluster" not in tool("status")), tool("status"))
    config = os.path.join(folder, "kube config.yaml")
    authority = base64.b64encode(open(os.path.join(folder, "good-ca.pem"), "rb").read()).decode()
    with open(config, "w") as file:
        file.write(f"""apiVersion: v1
kind: Config
current-context: home
contexts: [{{name: home, context: {{cluster: c, user: u}}}}]
clusters: [{{name: c, cluster: {{server: "https://127.0.0.1:{API}", certificate-authority-data: {authority}}}}}]
users: [{{name: u, user: {{token: {TOKEN}}}}}]
""")
    answers = [tool("connect", "--config", config)]
    if os.getuid() == 0:
        check("the preview gives the whole command", answers[0]["next"][0]["action"] == f"connect --config '{config}' --confirm {answers[0]['confirm']}", answers)
        check("and changes nothing", not os.path.exists(os.path.join(data, "cluster.json")))
        answers.append(tool("connect", "--config", config, "--confirm", answers[0]["confirm"]))
        check("connect --config connects", answers[1].get("changed") and wait(lambda: tool("status").get("cluster") == "connected"), answers)
        with lock:
            objects[f"/apis/{GATEWAY}/httproutes"][2][0]["spec"]["hostnames"] = ["config.home.example"]
        check("and serves its routes", wait(lambda: get("config.home.example") == 503))
        check("a second time, nothing changes", not tool("connect", "--config", config).get("effects"))
        answers.append(tool("connect", "--config", os.path.join(folder, "good.key")))
        check("another file is refused", answers[2].get("code") == "CLUSTER_NOT_SUITABLE" and "PRIVATE" not in str(answers[2]), answers[2])
    else:
        check("only the owner can connect, with the whole command", answers[0].get("code") == "APPROVAL_NEEDED" and answers[0]["next"][0]["action"] == f"sudo nekyia connect --config '{config}'", answers)

    texts = [text, json.dumps(answers), json.dumps(tool("status")), json.dumps(tool("routes")), json.dumps(tool("report")), open(os.path.join(folder, "log")).read()]
    check("no token in answers, logs and saved routes", not any(TOKEN in t for t in texts))
    check("no notes of the cluster in saved routes", "secret-in-a-note" not in text)
finally:
    stop(program)
    if failed:
        print(open(os.path.join(folder, "log")).read()[-4000:])
    shutil.rmtree(folder, ignore_errors=True)
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
