import requests
from ptctl import Controller, raw_request

c = Controller()
c.login()

for path in ["/policy/tag/association", "/policy/tag", "/policy"]:   # /policy nu e confirmat
    print("=== GET", path)
    try:
        r = c.request("GET", path)
        print(r.status_code)
        print(r.text[:1500])
    except requests.exceptions.ConnectionError:
        print("Răspuns HTTP malformat; citesc brut:")
        head, body = raw_request("GET", path, c.token)
        print(head)
        print(body[:1500])
    print()