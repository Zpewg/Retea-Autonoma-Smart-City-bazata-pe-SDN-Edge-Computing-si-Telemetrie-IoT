import json
from ptctl import Controller, api

APPS = [
    {"appName": "IoT TCP", "id": "RDIXU047-9T5G-3I8H-DEQ7-9AFFUC7HI0KW"},
    {"appName": "IoT",     "id": "O4JPQT1G-MSF9-3962-BMJ7-240ZVVGI37J5"},
]
BODY = {
    "policyName": "API_Test",
    "actions": ["SET_PROPERTY"],
    "policyActionProperty": {"relevanceLevel": "Business-Relevant"},
    "policyResource": {"applications": APPS},
    "policyScope": "SCOPE_ROUTERE",
}

def politici(c):
    st, data = api(c, "GET", "/policy")
    return data.get("response", []) if isinstance(data, dict) else []

def nume(c):
    return [p.get("policyName") for p in politici(c)]

c = Controller()
c.login()

# 0) eliberează scope-ul (o singură politică per scope)
for p in politici(c):
    if p.get("policyScope") == "SCOPE_ROUTERE":
        print("Șterg", p["policyName"], p["id"])
        for path in ("/policy/" + p["id"], "/policy?id=" + p["id"]):   # căi presupuse
            print("  DELETE", path, "->", api(c, "DELETE", path))
            if p["policyName"] not in nume(c):
                break
print("După curățare:", nume(c))

# 1) creare
input("\nEnter pentru POST...")
print("POST ->", api(c, "POST", "/policy", BODY))
print("Politici:", nume(c))

# 2) opțional: modificare nivel relevanță (testează dacă există PUT)
if input("\nÎncerc PUT cu nivel 'Default'? (d/n) ") == "d":
    p = next((x for x in politici(c) if x.get("policyName") == "API_Test"), None)
    if p:
        body = dict(BODY, id=p["id"], policyActionProperty={"relevanceLevel": "Default"})
        for path in ("/policy", "/policy/" + p["id"]):                    # căi presupuse
            print("  PUT", path, "->", api(c, "PUT", path, body))
        print("Nivel acum:", [x["policyActionProperty"] for x in politici(c)
                              if x.get("policyName") == "API_Test"])

# 3) curățenie
input("\nEnter pentru ștergerea politicii de test...")
for p in politici(c):
    if p.get("policyName") == "API_Test":
        print("DELETE ->", api(c, "DELETE", "/policy/" + p["id"]))
print("Final:", nume(c))