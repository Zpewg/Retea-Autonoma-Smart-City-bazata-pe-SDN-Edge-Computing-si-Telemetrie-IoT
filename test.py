import json
import requests

BASE = "http://localhost:58000/api/v1"
USER = "admin"            # contul creat la prima autentificare în controller
PWD  = "Parola123!"

# 1) ticket
r = requests.post(BASE + "/ticket", json={"username": USER, "password": PWD}, timeout=10)
print("TICKET:", r.status_code)
print(json.dumps(r.json(), indent=2))

body = r.json()
# Schema exactă a răspunsului n-am văzut-o. În stil APIC-EM, ticketul e de obicei
# la response.serviceTicket; adaptează după ce vezi tipărit mai sus.
token = (body.get("response", {}) or {}).get("serviceTicket") or body.get("ticket")
headers = {"X-Auth-Token": token}

# 2) inventar
r = requests.get(BASE + "/network-device", headers=headers, timeout=10)
print("DEVICES:", r.status_code)
print(json.dumps(r.json(), indent=2)[:3000])

# 3) hosturi
r = requests.get(BASE + "/host", headers=headers, timeout=10)
print("HOSTS:", r.status_code)
print(json.dumps(r.json(), indent=2)[:3000])