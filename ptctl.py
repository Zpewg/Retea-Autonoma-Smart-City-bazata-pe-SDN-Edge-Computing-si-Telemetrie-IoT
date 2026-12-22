import json
import os
import socket

import requests

BASE = os.environ.get("PT_BASE", "http://localhost:58000/api/v1")
USER = os.environ.get("PT_USER", "admin")
PWD = os.environ["PT_PASS"]          # parola vine din mediu, nu din cod


class Controller:
    def __init__(self):
        self.s = requests.Session()
        self.token = None

    def login(self):
        r = self.s.post(f"{BASE}/ticket", json={"username": USER, "password": PWD}, timeout=10)
        r.raise_for_status()
        self.token = r.json()["response"]["serviceTicket"]
        self.s.headers["X-Auth-Token"] = self.token

    def request(self, method, path, **kw):
        if self.token is None:
            self.login()
        r = self.s.request(method, BASE + path, timeout=10, **kw)
        if r.status_code == 401:      # ticket expirat: reautentificare o singură dată
            self.login()
            r = self.s.request(method, BASE + path, timeout=10, **kw)
        return r


def raw_request(method, path, token, host="localhost", port=58000, body=None):
    """Cerere trimisă direct pe socket, pentru răspunsuri cu antet HTTP stricat.
    Întoarce (antet, corp) fără nicio parsare HTTP."""
    payload = json.dumps(body) if body is not None else ""
    req = (
        f"{method} /api/v1{path} HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        f"X-Auth-Token: {token}\r\n"
        f"Content-Type: application/json\r\n"
        f"Content-Length: {len(payload)}\r\n"
        f"Connection: close\r\n\r\n{payload}"
    )
    s = socket.create_connection((host, port), timeout=10)
    s.sendall(req.encode())
    data = b""
    try:
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
    except socket.timeout:
        pass
    s.close()
    head, _, body_bytes = data.partition(b"\r\n\r\n")
    return head.decode(errors="replace"), body_bytes.decode(errors="replace")