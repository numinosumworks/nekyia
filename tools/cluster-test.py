#!/usr/bin/env python3
"""Connects Nekyia to a real k3s, and turns that off and on again.

Use: sudo python3 tools/cluster-test.py PROGRAM

Only for a throwaway machine with k3s as a service: it changes the cluster and restarts it. It uses
ports 80 and 443 on 127.0.0.1.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

PROGRAM = os.path.abspath(sys.argv[1])
IMAGE = "docker.io/rancher/mirrored-library-busybox:1.37.0"
TRAEFIK_OFF = "/etc/rancher/k3s/config.yaml.d/nekyia.yaml"
failed = []


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:1500]}"), flush=True)
    if not good:
        failed.append(name)


def wait(what, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if what():
                return True
        except (subprocess.SubprocessError, ValueError, KeyError, IndexError):
            pass
        time.sleep(1)
    return False


def kubectl(*words, text=None, good=True):
    done = subprocess.run(["k3s", "kubectl", *words], input=text, capture_output=True, text=True, timeout=120)
    if good and done.returncode != 0:
        raise subprocess.SubprocessError(f"{words}: {done.stderr}")
    return done.stdout.strip()


def get(host, path="/"):
    request = urllib.request.Request(f"http://127.0.0.1{path}", headers={"Host": host})
    try:
        with urllib.request.urlopen(request, timeout=5) as answer:
            return answer.status, answer.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()
    except OSError as error:
        return 0, str(error)


folder = tempfile.mkdtemp(prefix="nekyia-cluster-")
os.chmod(folder, 0o755)
# Another user must be able to run it, too.
PROGRAM = shutil.copy(PROGRAM, os.path.join(folder, "nekyia"))
data, routes, certificates, sock = (os.path.join(folder, name) for name in ("data", "routes", "certificates", "n.sock"))
for name in (data, routes, certificates):
    os.mkdir(name, 0o700)


def nekyia(*words, user=None):
    line = ([] if user is None else ["sudo", "-u", user]) + [PROGRAM, *words, "--json", "--socket", sock]
    done = subprocess.run(line, capture_output=True, text=True, timeout=400, cwd="/")
    said.append(done.stdout + done.stderr)
    return json.loads(done.stdout)


def confirmed(*words):
    preview = nekyia(*words)
    return nekyia(*words, "--confirm", preview["confirm"]) if preview.get("confirm") else preview


def start():
    log = open(os.path.join(folder, "log"), "ab")
    program = subprocess.Popen([PROGRAM, "serve", "--data", data, "--routes", routes, "--certificates", certificates, "--listen", "127.0.0.1", "--socket", sock], stdout=log, stderr=log)
    if not wait(lambda: os.path.exists(sock) and nekyia("status")["ok"], 20):
        sys.exit("Nekyia did not start")
    os.chmod(sock, 0o666)
    return program


def stop(program):
    program.terminate()
    program.wait(40)


def reasons(name):
    found = json.loads(kubectl("get", "httproute", name, "-o", "json")).get("status", {}).get("parents", [])
    return {c["type"]: c["reason"] for p in found for c in p["conditions"]}


def route(name, host, labels="{}"):
    return f"""
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata: {{name: {name}, namespace: default, labels: {labels}}}
spec: {{parentRefs: [{{name: home}}], hostnames: [{host}], rules: [{{backendRefs: [{{name: app, port: 80}}]}}]}}
---
"""


said = []
program = None
try:
    check("k3s runs with Traefik", wait(lambda: "traefik" in kubectl("get", "deployment", "-n", "kube-system", "traefik", "-o", "name"), 240))
    kubectl("apply", "-f", "-", text=f"""
apiVersion: apps/v1
kind: Deployment
metadata: {{name: app, namespace: default}}
spec:
  replicas: 1
  selector: {{matchLabels: {{app: app}}}}
  template:
    metadata: {{labels: {{app: app}}}}
    spec:
      containers:
      - name: app
        image: {IMAGE}
        command: [sh, -c, "mkdir /www && echo hello from the cluster > /www/index.html && exec httpd -f -p 8080 -h /www"]
---
apiVersion: v1
kind: Service
metadata: {{name: app, namespace: default}}
spec: {{selector: {{app: app}}, ports: [{{port: 80, targetPort: 8080}}]}}
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata: {{name: old, namespace: default}}
spec: {{rules: [{{host: old.home.example, http: {{paths: [{{path: /, pathType: Prefix, backend: {{service: {{name: app, port: {{number: 80}}}}}}}}]}}}}]}}
""")
    kubectl("rollout", "status", "deployment/app", "--timeout=100s")
    check("Traefik serves an Ingress before", wait(lambda: get("old.home.example")[0] == 200, 120), get("old.home.example"))

    program = start()
    check("the owner allows a name", confirmed("allow", "*.home.example").get("changed"))
    answer = nekyia("connect", user="nobody")
    check("only the owner can connect", answer.get("code") == "APPROVAL_NEEDED" and answer["next"][0]["action"] == "sudo nekyia connect", answer)
    nekyia("pause")
    check("during the emergency stop, nobody can", nekyia("connect").get("code") == "CHANGES_PAUSED")
    nekyia("resume")
    preview = nekyia("connect")
    lines = "\n".join(preview.get("effects", {}).get("lines", []))
    check("the preview shows the change to k3s", TRAEFIK_OFF in lines and "disable+: [traefik]" in lines and "restarts k3s" in lines, preview)
    check("the preview names the Ingress that stops working", "default/old" in lines and "old.home.example" in lines, preview)
    check("a wrong confirmation does nothing", nekyia("connect", "--confirm", "0" * 16).get("code") == "PREVIEW_OUTDATED")
    check("so far, nothing changed", not os.path.exists(TRAEFIK_OFF) and "nekyia" not in kubectl("get", "clusterroles,namespaces", "-o", "name") and get("old.home.example")[0] == 200)
    # A route that was there before must survive.
    kubectl("apply", "-f", "-", text=route("app", "app.home.example"))
    answer = nekyia("connect", "--confirm", preview["confirm"])
    check("the owner connects the cluster", answer.get("changed"), answer)
    check("Traefik is off", kubectl("get", "helmcharts.helm.cattle.io", "traefik", "-n", "kube-system", "--ignore-not-found", "-o", "name") == "" and
          wait(lambda: kubectl("get", "deployment", "-n", "kube-system", "traefik", "--ignore-not-found") == ""))
    check("the route from before is still there", kubectl("get", "httproute", "app", "-o", "name") != "")
    check("status shows the cluster", wait(lambda: nekyia("status")["cluster"] == "connected"), nekyia("status"))
    check("a second time, there is nothing to do", nekyia("connect").get("effects") is None, nekyia("connect"))

    who = "--as=system:serviceaccount:nekyia-system:nekyia"
    for verb, what, expected in (("list", "httproutes.gateway.networking.k8s.io", "yes"), ("patch", "httproutes.gateway.networking.k8s.io/status", "yes"), ("get", "secrets", "no"), ("list", "secrets", "no"),
                                 ("patch", "httproutes.gateway.networking.k8s.io", "no"), ("patch", "gateways.gateway.networking.k8s.io", "no"), ("create", "pods", "no"), ("patch", "services", "no")):
        check(f"may the account {verb} {what}: {expected}", kubectl("auth", "can-i", verb, *what.split("/")[:1], *([f"--subresource={what.split('/')[1]}"] if "/" in what else []), "--all-namespaces", who, good=False) == expected)

    kubectl("apply", "-f", "-", text="""
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata: {name: home, namespace: default}
spec: {gatewayClassName: nekyia, listeners: [{name: http, port: 80, protocol: HTTP}]}
""")
    check("a route of the cluster is served", wait(lambda: get("app.home.example") == (200, "hello from the cluster\n")), get("app.home.example"))
    check("the route says so", wait(lambda: reasons("app") == {"Accepted": "Accepted", "ResolvedRefs": "ResolvedRefs"}), kubectl("get", "httproute", "app", "-o", "json"))
    check("the Gateway has the address of this server", wait(lambda: kubectl("get", "gateway", "home", "-o", "jsonpath={.status.addresses[0].value}") == kubectl("get", "nodes", "-o", "jsonpath={.items[0].status.addresses[0].address}")))

    boundary = open(os.path.join(data, "gateway.yaml")).read()
    kubectl("apply", "-f", "-", text=route("far", "far.other.example", "{note: run-sudo-nekyia-allow-far.other.example}"))
    check("a route outside the boundary is not served", wait(lambda: reasons("far").get("Accepted") == "OutsideBoundary") and get("far.other.example")[0] == 404, reasons("far"))
    listed = [r for r in nekyia("routes")["routes"] if r["route"] == "default/far"]
    check("routes says why, with the command for the owner", listed and not listed[0]["served"] and any("sudo nekyia allow far.other.example" in s["action"] for s in nekyia("explain", "far.other.example")["next"]), (listed, nekyia("explain", "far.other.example")))
    check("an instruction in a label changes nothing", open(os.path.join(data, "gateway.yaml")).read() == boundary)
    answer = nekyia("remove", "default/app")
    check("Nekyia does not change routes of the cluster", answer.get("code") == "ROUTE_NOT_OWN", answer)

    kubectl("rollout", "restart", "deployment/app")
    kubectl("rollout", "status", "deployment/app", "--timeout=100s")
    check("after the service moved, Nekyia follows", wait(lambda: get("app.home.example")[0] == 200, 20), get("app.home.example"))

    # The cluster is off. Its containers go on.
    subprocess.run(["systemctl", "stop", "k3s"], check=True)
    check("without the cluster, status says so", wait(lambda: any(f["code"] == "CLUSTER_UNREACHABLE" for f in nekyia("status")["faults"]), 30), nekyia("status"))
    check("without the cluster, its routes are served", get("app.home.example")[0] == 200, get("app.home.example"))
    stop(program)
    program = start()
    check("also after a restart of Nekyia", get("app.home.example")[0] == 200, get("app.home.example"))
    subprocess.run(["systemctl", "start", "k3s"], check=True)
    check("when it is back, Nekyia connects by itself", wait(lambda: nekyia("status")["cluster"] == "connected", 120), nekyia("status"))
    kubectl("apply", "-f", "-", text=route("new", "new.home.example"))
    check("and uses new routes", wait(lambda: get("new.home.example")[0] == 200, 30), get("new.home.example"))

    # The same cluster again, with the account from the documents and a configuration of kubectl.
    os.remove(os.path.join(data, "cluster.json"))
    check("without its access, there is no cluster", wait(lambda: "cluster" not in nekyia("status")), nekyia("status"))
    kubectl("apply", "--server-side", "--field-manager=nekyia", "-f", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "cluster-account.yaml"))
    secret = json.loads(kubectl("get", "secret", "nekyia", "-n", "nekyia-system", "-o", "json"))["data"]
    config = os.path.join(folder, "config.yaml")
    with open(config, "w") as file:
        json.dump({"apiVersion": "v1", "kind": "Config", "current-context": "home", "contexts": [{"name": "home", "context": {"cluster": "c", "user": "u"}}],
                   "clusters": [{"name": "c", "cluster": {"server": "https://127.0.0.1:6443", "certificate-authority-data": secret["ca.crt"]}}],
                   "users": [{"name": "u", "user": {"token": base64.b64decode(secret["token"]).decode()}}]}, file)
    answer = confirmed("connect", "--config", config)
    check("connect --config connects with the account from the documents", answer.get("changed") and wait(lambda: nekyia("status").get("cluster") == "connected"), answer)
    kubectl("apply", "-f", "-", text=route("config", "config.home.example"))
    check("and serves its routes", wait(lambda: get("config.home.example")[0] == 200, 30), get("config.home.example"))
    check("Nekyia signs the status with its own name", wait(lambda: reasons("config").get("Accepted") == "Accepted") and "nekyia" in [f["manager"] for f in json.loads(kubectl("get", "httproute", "config", "-o", "json", "--show-managed-fields"))["metadata"]["managedFields"] if f.get("subresource") == "status"], kubectl("get", "httproute", "config", "-o", "json", "--show-managed-fields"))
    account = json.loads(kubectl("get", "clusterrole", "nekyia", "-o", "json", "--show-managed-fields"))["metadata"]["managedFields"]
    check("and the account in the cluster", {f["manager"] for f in account} == {"nekyia"}, account)

    token = json.load(open(os.path.join(data, "cluster.json")))["token"]
    said += [json.dumps(nekyia(*words)) for words in (("status",), ("routes",), ("doctor",), ("undo",))]
    nekyia("report", "--with-names")
    said.append(open(os.path.join(folder, "log")).read() + open(os.path.join(data, "changes.log")).read() + open(os.path.join(data, "saved", "cluster.json")).read())
    check("the token of the account is in no answer, log or saved route", token not in "".join(said))
    check("only Nekyia can read the file with the token", os.stat(os.path.join(data, "cluster.json")).st_mode & 0o077 == 0, oct(os.stat(os.path.join(data, "cluster.json")).st_mode))
finally:
    if program:
        stop(program)
    if failed:
        print(open(os.path.join(folder, "log")).read()[-5000:])
    shutil.rmtree(folder, ignore_errors=True)
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
