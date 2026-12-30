#!/usr/bin/env python3
"""Installs, upgrades, breaks, restores and removes Nekyia on a machine with systemd.

Use: sudo python3 tools/install-test.py RELEASES [--busy] [--k3s | --port-used]

RELEASES is the folder that tools/make-test-releases.sh filled. Only for a throwaway machine. With
--k3s, k3s must run as a service with its Traefik. With --busy, other programs may change their own
files meanwhile, so only /etc, /usr/local and everything named after Nekyia is compared. With
--port-used, a program of the machine itself holds port 443, and Nekyia must refuse to install.
"""
import http.server
import json
import os
import pwd
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

RELEASES = os.path.abspath(sys.argv[1])
K3S = "--k3s" in sys.argv
BUSY = "--busy" in sys.argv
PORT_USED = "--port-used" in sys.argv
UNIT, PROGRAM = "/etc/systemd/system/nekyia.service", "/usr/local/bin/nekyia"
failed = []


def check(name, good, more=""):
    print(("ok    " if good else "WRONG ") + name + ("" if good else f": {str(more)[:1500]}"), flush=True)
    if not good:
        failed.append(name)


def run(*words, user=None, cwd="/", timeout=400):
    line = (["runuser", "-u", user, "--"] if user else []) + list(words)
    return subprocess.run(line, capture_output=True, text=True, timeout=timeout, cwd=cwd)


def nekyia(*words, user=None):
    done = run("nekyia", *words, "--json", user=user)
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"broken": done.stdout + done.stderr}


def confirmed(*words, user=None):
    preview = nekyia(*words, user=user)
    return nekyia(*words, "--confirm", preview["confirm"], user=user) if preview.get("confirm") else preview


def install(release="first", file=None):
    return run("sh", os.path.join(RELEASES, "install.sh"), "--file", file or os.path.join(RELEASES, release + ".release"))


def upgrade(release):
    return confirmed("upgrade", "--file", os.path.join(RELEASES, release + ".release"))


def wait(what, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return True
        time.sleep(0.2)
    return False


def get(host="app.home.example", path="/", timeout=5):
    request = urllib.request.Request(f"http://127.0.0.1{path}", headers={"Host": host})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return answer.status, answer.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()
    except OSError as error:
        return 0, str(error)


def version():
    return nekyia("status").get("version")


def active():
    return run("systemctl", "is-active", "nekyia").stdout.strip()


def machine():
    """What an installation could leave behind: the files of the system, users, groups and services."""
    found = {}
    for top in ("/etc", "/usr/local", "/var/lib", "/run", "/var/log/nekyia", "/opt", "/srv"):
        for folder, folders, files in os.walk(top):
            if any(folder.startswith(skip) for skip in ("/var/lib/rancher", "/var/lib/kubelet", "/var/lib/systemd", "/run/", "/var/lib/cni", "/var/lib/private", "/var/lib/docker", "/var/lib/containerd")):
                folders.clear()
                continue
            for name in folders + files:
                path = os.path.join(folder, name)
                # systemd-update-utmp and systemd-update-utmp-runlevel write there, also without Nekyia.
                if path == "/run/utmp":
                    continue
                try:
                    state = os.lstat(path)
                    if not os.path.isfile(path):
                        inside = ""
                    elif top in ("/opt", "/usr/local"):
                        # There can be thousands of large files, and a changed one has a new time.
                        inside = (state.st_size, state.st_mtime_ns)
                    else:
                        # The lists of users have copies that end in a dash, with the state before.
                        inside = open(path, "rb").read() if not path.endswith("-") and state.st_size < 1000000 else ""
                    if not BUSY or top in ("/etc", "/usr/local") or "nekyia" in path:
                        found[path] = (state.st_mode, state.st_uid, inside)
                except OSError:
                    pass
    return found


class Service(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(4)
        self.send_response(200)
        self.send_header("Content-Length", "5")
        self.end_headers()
        self.wfile.write(b"hello")

    def log_message(self, *_):
        pass


SERVICE = 18099
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", SERVICE), Service).serve_forever, daemon=True).start()
for name in ("agent", "stranger"):
    run("useradd", "--create-home", name)
before = machine()

# Refused before anything runs.
good = open(os.path.join(RELEASES, "first.release"), "rb").read()
damaged = os.path.join(RELEASES, "damaged.release")
for what, data in (("a changed program", good[:-9] + bytes([good[-9] ^ 1]) + good[-8:]), ("a changed version", good.replace(b"version 0.1.0", b"version 0.1.9", 1)),
                   ("a file that is cut off", good[:len(good) // 2]), ("a file without a signature", good.replace(b"signature ", b"signatur ", 1)), ("another file", b"#!/bin/sh\necho no\n"), ("an empty file", b"")):
    open(damaged, "wb").write(data)
    done = install(file=damaged)
    check(f"install.sh refuses {what}", done.returncode != 0 and "Nekyia was not installed" in done.stderr, done)
done = run("sh", os.path.join(RELEASES, "install.sh"), "--file", os.path.join(RELEASES, "first.release"), user="agent")
check("install.sh needs an administrator", done.returncode != 0 and "administrator" in done.stderr, done)
if not K3S:
    with socket.create_server(("0.0.0.0", 80)):
        done = install()
        check("a used port is found before anything changes", "PORT_IN_USE" in done.stdout and done.returncode != 0, done)
if PORT_USED:
    done = install()
    check("a program of the machine on port 443 is found, with the command that shows it", done.returncode != 0 and "PORT_IN_USE" in done.stdout and "port 443" in done.stdout and "sudo ss -ltnp 'sport = :443'" in done.stdout, done)
    check("nothing was installed", not os.path.exists(PROGRAM) and not os.path.exists(UNIT) and run("id", "nekyia").returncode != 0)
after = machine()
check("after all this, the machine is as before", after == before, [p for p in set(after) ^ set(before)] + [p for p in after if p in before and after[p] != before[p]])

if PORT_USED:
    print(f"{len(failed)} failed")
    sys.exit(1 if failed else 0)

done = install()
check("one command installs Nekyia", done.returncode == 0 and active() == "active", done)
check("the installation says what the agent may not have", "without a password" in done.stdout and "usermod" in done.stdout, done.stdout)
check("it says what comes next", "Next: sudo nekyia allow" in done.stdout, done.stdout)
check("it says when Traefik may be in the way", ("Traefik" in done.stdout) == K3S, done.stdout)
check("a second time, nothing changes", install().returncode == 0 and version() == "0.1.0")
listening = run("ss", "-Hltnp").stdout
check("a new Nekyia opens no port", "nekyia" not in listening, listening)
main_pid = run("systemctl", "show", "--property=MainPID", "--value", "nekyia").stdout.strip()
status = open(f"/proc/{main_pid}/status").read()
check("the service runs without the rights of an administrator", f"Uid:\t{pwd.getpwnam('nekyia').pw_uid}\t" in status and "CapEff:\t0000000000000400" in status and "NoNewPrivs:\t1" in status, status)
check("a user outside the group cannot use it", nekyia("status", user="stranger").get("code") == "NOT_ALLOWED", nekyia("status", user="stranger"))
run("usermod", "--append", "--groups", "nekyia", "agent")
check("a user of the group can", nekyia("status", user="agent").get("ok") is True, nekyia("status", user="agent"))
check("nobody else can read its data", run("ls", "/var/lib/nekyia", user="agent").returncode != 0 and run("ls", "/etc/nekyia/certificates", user="stranger").returncode != 0)
# Private keys. The agent is in the group of the socket, and that must not open them.
def agent_reads_keys():
    """Which of the ways to a private key work for an agent."""
    key = "/etc/nekyia/certificates/sigillum-1/privkey.pem"
    ways = {"cat": ("cat", key), "list": ("ls", "/etc/nekyia/certificates"), "list inside": ("ls", os.path.dirname(key)), "copy": ("cp", key, "/tmp/stolen"),
            "enter": ("sh", "-c", f"cd {os.path.dirname(key)} && cat privkey.pem"), "own key": ("cat", "/etc/nekyia/certificates/home.key"),
            "write": ("sh", "-c", "echo x > /etc/nekyia/certificates/x.key"), "memory": ("cat", f"/proc/{main_pid}/environ"), "group": ("sg", "nekyia-keys", "-c", f"cat {key}")}
    return [name for name, words in ways.items() if run(*words, user="agent").returncode == 0]


def group_members(name):
    return run("getent", "group", name).stdout.strip().split(":")[-1]


KEYS = "/etc/nekyia/certificates"
os.makedirs(KEYS + "/sigillum-1", exist_ok=True)
for chain, key, host in ((KEYS + "/sigillum-1/fullchain.pem", KEYS + "/sigillum-1/privkey.pem", "keys.home.example"), (KEYS + "/home.crt", KEYS + "/home.key", "own.home.example")):
    run("openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "2", "-subj", "/CN=test", "-keyout", key, "-out", chain,
        "-addext", f"subjectAltName=DNS:{host}", "-addext", "basicConstraints=critical,CA:FALSE")
    # The mode that a program for certificates gives. The group comes from the folder.
    os.chmod(key, 0o640)
check("the certificates folder is for the group nekyia-keys", run("stat", "-c", "%G %a", KEYS).stdout.strip() == "nekyia-keys 2750", run("stat", "-c", "%G %a", KEYS).stdout)
check("new keys get that group by themselves", run("stat", "-c", "%G", KEYS + "/sigillum-1/privkey.pem", KEYS + "/home.key").stdout.split() == ["nekyia-keys"] * 2, run("ls", "-lR", KEYS).stdout)
check("an agent cannot read a private key in any way", agent_reads_keys() == [], agent_reads_keys())
check("nobody is a member of the group for keys", run("getent", "group", "nekyia-keys").returncode == 0 and group_members("nekyia-keys") == "", run("getent", "group", "nekyia-keys").stdout)
check("Nekyia itself uses both certificates", wait(lambda: {n for c in nekyia("status").get("certificates", []) for n in c["names"]} == {"keys.home.example", "own.home.example"}), nekyia("status"))
for words in (("upgrade", "--file", "/x"), ("rollback",), ("uninstall",), ("backup", "/tmp"), ("restore", "/tmp"), ("install",)):
    answer = nekyia(*words, user="agent")
    check(f"an agent cannot run {words[0]}", answer.get("code") == "APPROVAL_NEEDED" and answer["next"][0]["action"].startswith("sudo nekyia " + words[0]), answer)

if K3S:
    # Nekyia gets no traffic before Traefik is off.
    check("the owner connects the cluster, and Traefik goes", confirmed("connect").get("changed") and nekyia("status")["cluster"] == "connected", nekyia("status"))
check("the owner allows names", confirmed("allow", "*.home.example").get("changed") and confirmed("allow", "old.example").get("changed"))
answer = confirmed("expose", "app.home.example", "--to", f"127.0.0.1:{SERVICE}", user="agent")
check("the agent exposes a service", answer.get("changed") and wait(lambda: get() == (200, "hello")), (answer, get()))

# Crashes.
for number in range(3):
    run("systemctl", "kill", "--signal=KILL", "nekyia")
    check(f"after crash {number + 1}, the system starts it with its routes", wait(lambda: get() == (200, "hello")), (active(), get()))
run("systemctl", "kill", "--signal=KILL", "nekyia")
time.sleep(4)
check("after the fourth crash in an hour, it stays off", active() == "failed" and get()[0] == 0, active())
answer = nekyia("status", user="agent")
check("the agent then learns what the owner can do", answer.get("code") == "SERVER_NOT_RUNNING" and answer["next"][0] == {"action": "sudo systemctl restart nekyia", "needs": "owner"}, answer)
run("systemctl", "reset-failed", "nekyia")
run("systemctl", "restart", "nekyia")
check("the owner starts it again", wait(lambda: get() == (200, "hello")))

# Upgrade.
preview = nekyia("upgrade", "--file", os.path.join(RELEASES, "second.release"))
check("an upgrade shows what it does first", preview.get("confirm") and "0.1.0" in str(preview) and "0.2.0" in str(preview) and version() == "0.1.0", preview)
slow = []
thread = threading.Thread(target=lambda: slow.append(get(path="/slow", timeout=20)))
thread.start()
time.sleep(1)
answer = upgrade("second")
thread.join()
check("the upgrade works", answer.get("changed") and version() == "0.2.0" and get() == (200, "hello"), answer)
check("a request that was running got its answer", slow == [(200, "hello")], slow)
check("the same version again changes nothing", upgrade("second").get("changed") is False)
answer = upgrade("first")
check("an older version is refused", answer.get("code") == "RELEASE_INVALID" and version() == "0.2.0", answer)
open(damaged, "wb").write(good.replace(b"version 0.1.0", b"version 0.4.0", 1))
answer = confirmed("upgrade", "--file", damaged)
check("a changed release is refused", answer.get("code") == "RELEASE_INVALID" and version() == "0.2.0", answer)
for release, what in (("ends", "ends, and destroys the names"), ("silent", "never answers"), ("forgets", "forgets the routes")):
    answer = upgrade(release)
    check(f"a version that {what} is taken back by itself", answer.get("code") == "UPGRADE_FAILED" and version() == "0.2.0" and get() == (200, "hello") and len(nekyia("status")["boundary"]) == 4, (answer, nekyia("status"), get()))
nekyia("pause")
check("during the emergency stop, there is no upgrade and no rollback", confirmed("rollback").get("code") == "CHANGES_PAUSED" and upgrade("ends").get("code") == "CHANGES_PAUSED")
run("systemctl", "restart", "nekyia")
check("a restart keeps the stop, and the traffic", wait(lambda: get() == (200, "hello")) and nekyia("status").get("paused"), nekyia("status"))
nekyia("resume")

check("the owner takes a name away", confirmed("disallow", "old.example").get("changed"))
# As if the folder were older than the group for keys.
shutil.chown(KEYS, "root", "nekyia")
os.chmod(KEYS, 0o2750)
answer = confirmed("rollback")
check("a change of the program gives the keys folder back to its group", run("stat", "-c", "%U %G %a", KEYS).stdout.strip() == "root nekyia-keys 2750", run("stat", "-c", "%U %G %a", KEYS).stdout)
main_pid = run("systemctl", "show", "--property=MainPID", "--value", "nekyia").stdout.strip()
check("after an upgrade and a rollback, an agent still cannot read a key, and Nekyia can", agent_reads_keys() == [] and len(nekyia("status")["certificates"]) == 2, (agent_reads_keys(), nekyia("status")))
check("rollback goes back to the version before", answer.get("changed") and version() == "0.1.0" and get() == (200, "hello"), answer)
check("a name that was taken away stays away", "old.example" not in json.dumps(nekyia("status")["boundary"]), nekyia("status"))
check("a second rollback goes forward again", confirmed("rollback").get("changed") and version() == "0.2.0")
log = open("/var/log/nekyia/system-changes.log").read()
check("every change is in the log, with its result", all(text in log for text in ('"action":"install"', '"action":"upgrade"', '"action":"rollback"', '"result":"done"', '"result":"failed: ')), log)
folder = os.stat("/var/log/nekyia")
check("the service cannot change that log either", folder.st_uid == 0 and folder.st_mode & 0o022 == 0 and run("sh", "-c", "echo x >> /var/log/nekyia/system-changes.log", user="nekyia").returncode != 0, oct(folder.st_mode))
check("the agent cannot change that log", run("sh", "-c", "echo x >> /var/log/nekyia/system-changes.log", user="agent").returncode != 0)

# Backup and restore.
place = os.path.join(RELEASES, "backups")
os.makedirs(place, exist_ok=True)
other = "/var/lib/nekyia/routes/other"
open(other, "w").close()
there = os.listdir(place)
for answer in (nekyia("backup", place), confirmed("rollback")):
    check("a file of another user in the data stops a copy", answer.get("ok") is False and other in answer.get("cause", ""), answer)
check("nothing changed then", version() == "0.2.0" and get() == (200, "hello") and os.listdir(place) == there, (there, os.listdir(place)))
os.remove(other)
answer = nekyia("backup", place)
saved = answer.get("effects", {}).get("target", "")
check("a backup is one folder", answer.get("changed") and os.path.isfile(saved + "/data/gateway.yaml"), answer)
text = run("grep", "-rlE", "PRIVATE KEY|\"token\"", saved).stdout
check("no key and no token is in it", text == "", text)
check("then the agent changes something", confirmed("remove", "app.home.example", user="agent").get("changed") and get()[0] == 404)
check("a folder that is no backup is refused", nekyia("restore", "/etc").get("code") == "BACKUP_FAILED" and active() == "active")
answer = confirmed("restore", saved)
check("a restore brings the routes back", answer.get("changed") and get() == (200, "hello"), (answer, get()))

if K3S:
    check("a restore keeps the cluster", wait(lambda: nekyia("status")["cluster"] == "connected"), nekyia("status"))

# Uninstall.
preview = nekyia("uninstall")
check("uninstall shows what it does first", preview.get("confirm") and active() == "active" and "Keeps" in str(preview), preview)
answer = confirmed("uninstall")
check("uninstall removes the program and the service", answer.get("changed") and not os.path.exists(PROGRAM) and not os.path.exists(UNIT) and get("app.home.example")[1] != "hello", answer)
if K3S:
    def kubectl(*words):
        return run("k3s", "kubectl", *words).stdout.strip()
    check("Traefik comes back", wait(lambda: kubectl("get", "deployment", "traefik", "-n", "kube-system", "-o", "jsonpath={.status.readyReplicas}") == "1", 180), kubectl("get", "pods", "-A"))
    check("Traefik answers again", wait(lambda: get("nobody.example")[1].startswith("404 page not found"), 60), get("nobody.example"))
    check("the account is gone from the cluster", wait(lambda: "nekyia" not in kubectl("get", "clusterroles,clusterrolebindings,gatewayclasses,namespaces", "-o", "name"), 90), kubectl("get", "clusterroles,clusterrolebindings,gatewayclasses,namespaces", "-o", "name"))
    check("the Gateway API stays", "httproutes" in kubectl("get", "crd", "-o", "name"))
check("the data stays", os.path.isfile("/var/lib/nekyia/gateway.yaml"))
if not K3S:
    check("a new installation uses the data again", install().returncode == 0 and wait(lambda: get() == (200, "hello")), get())
    answer = confirmed("uninstall", "--with-data")
    check("uninstall with the data", answer.get("changed"), answer)
    run("gpasswd", "--delete", "agent", "nekyia")
    after = machine()
    check("then the machine is as before the installation", after == before, sorted([p for p in set(after) ^ set(before)] + [p for p in after if p in before and after[p] != before[p]]))
if failed:
    print(run("journalctl", "--unit=nekyia", "--no-pager", "--lines=80").stdout)
print(f"{len(failed)} failed")
sys.exit(1 if failed else 0)
