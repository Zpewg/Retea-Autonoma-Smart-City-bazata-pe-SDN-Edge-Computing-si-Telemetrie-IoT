from ptctl import Controller

c = Controller()
for d in c.request("GET", "/network-device").json()["response"]:
    print(f'{d.get("hostname","?"):10} {d.get("managementIpAddress","-"):16} '
          f'{d.get("collectionStatus",""):12} {d.get("reachabilityFailureReason","")}')