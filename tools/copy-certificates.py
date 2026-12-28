"""Copies the certificates of the official tests into the folder of Nekyia, as the folder NAMESPACE_NAME.

Use: python3 tools/copy-certificates.py FOLDER

Only for the throwaway cluster of tools/conformance.sh. It runs until it is stopped, and prints no key.
"""
import base64
import json
import os
import subprocess
import sys
import time

while True:
    done = subprocess.run(["k3s", "kubectl", "get", "secrets", "--all-namespaces", "--field-selector=type=kubernetes.io/tls", "-o", "json"], capture_output=True, text=True)
    for secret in json.loads(done.stdout)["items"] if done.returncode == 0 else []:
        if not secret["metadata"]["namespace"].startswith("gateway-conformance-"):
            continue
        folder = os.path.join(sys.argv[1], f"{secret['metadata']['namespace']}_{secret['metadata']['name']}")
        os.makedirs(folder, mode=0o700, exist_ok=True)
        for name in ("tls.crt", "tls.key"):
            path, new = os.path.join(folder, name), base64.b64decode(secret["data"][name])
            if not os.path.exists(path) or open(path, "rb").read() != new:
                with open(os.open(path + ".part", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as file:
                    file.write(new)
                os.replace(path + ".part", path)
    time.sleep(1)
