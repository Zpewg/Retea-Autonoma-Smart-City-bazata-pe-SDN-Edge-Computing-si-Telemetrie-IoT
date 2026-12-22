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


def raw_request(method, path, token, host="localhost", port=58000, body=None, timeout=10):
    payload = json.dumps(body) if body is not None else ""
    req = (
        f"{method} /api/v1{path} HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        f"X-Auth-Token: {token}\r\n"
        f"Content-Type: application/json\r\n"
        f"Content-Length: {len(payload)}\r\n"
        f"Connection: close\r\n\r\n{payload}"
    )
    s = socket.create_connection((host, port), timeout=timeout)
    s.sendall(req.encode())
    data = b""
    expected = None
    try:
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
            if b"\r\n\r\n" in data:
                head, _, body_bytes = data.partition(b"\r\n\r\n")
                if expected is None:
                    expected = 0
                    for line in head.decode(errors="replace").split("\r\n")[1:]:
                        if line.lower().startswith("content-length:"):
                            expected = int(line.split(":", 1)[1].strip())
                if len(body_bytes) >= expected:
                    break
    except socket.timeout:
        pass
    finally:
        s.close()
    head, _, body_bytes = data.partition(b"\r\n\r\n")
    return head.decode(errors="replace"), body_bytes.decode(errors="replace")


def _status(head):
    parts = head.split("\r\n")[0].split()
    return parts[1] if len(parts) > 1 else "?"


def api(c, method, path, body=None):
    """GET: încearcă requests, apoi citire brută. POST/PUT/DELETE: doar brut, o singură dată."""
    if c.token is None:
        c.login()
    for attempt in (1, 2):
        if method == "GET":
            try:
                r = c.request("GET", path)
                status, text = str(r.status_code), r.text
            except requests.exceptions.ConnectionError:
                head, text = raw_request("GET", path, c.token)
                status = _status(head)
        else:
            head, text = raw_request(method, path, c.token, body=body)
            status = _status(head)
        if status == "401" and attempt == 1:     # ticket expirat: nimic nu s-a executat
            c.login()
            continue
        break
    try:
        return status, json.loads(text)
    except ValueError:
        return status, text