import sys
from ptctl import Controller, api

SCOPE = "SCOPE_ROUTERE"
APPS = [
    {"appName": "IoT TCP", "id": "RDIXU047-9T5G-3I8H-DEQ7-9AFFUC7HI0KW"},
    {"appName": "IoT",     "id": "O4JPQT1G-MSF9-3962-BMJ7-240ZVVGI37J5"},
]

def politici(c):
    st, data = api(c, "GET", "/policy")
    return data.get("response", []) if isinstance(data, dict) else []

def lista(c):
    ps = politici(c)
    if not ps:
        print("(nicio politică)")
    for p in ps:
        print(p["policyName"], "|", p["policyActionProperty"]["relevanceLevel"],
              "|", p["policyScope"], "|", [a["appName"] for a in p["policyResource"]["applications"]])

def sterge(c):
    for p in politici(c):
        if p.get("policyScope") == SCOPE:
            print("DELETE", p["policyName"], "->", api(c, "DELETE", "/policy/" + p["id"]))

def creeaza(c, nivel):
    sterge(c)                      # un singur policy per scope
    body = {
        "policyName": "Alarma_" + nivel.replace("-", "_"),
        "actions": ["SET_PROPERTY"],
        "policyActionProperty": {"relevanceLevel": nivel},
        "policyResource": {"applications": APPS},
        "policyScope": SCOPE,
    }
    print("POST ->", api(c, "POST", "/policy", body))

c = Controller()
c.login()
cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
if cmd == "list":
    lista(c)
elif cmd == "delete":
    sterge(c)
    lista(c)
elif cmd == "create":
    creeaza(c, sys.argv[2])        # Business-Relevant | Business-Irrelevant | Default
    lista(c)