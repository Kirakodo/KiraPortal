"""Suchwörter der Designs aus dem Hilfs-Sensor in index.json übernehmen. Läuft im Terminal des Studio Code Servers.

Ändert nur das Feld suchworte, nie nr oder titel (daran hängen die Herzen).
"""
import base64, json, lzma, os, shutil, urllib.request

I = "/config/govee/designs/index.json"
S = "/config/backup_claude/lichtvorhang/"
a = urllib.request.Request(
    "http://supervisor/core/api/states/sensor.claude_suchworte_tmp",
    headers={"Authorization": "Bearer " + os.environ["SUPERVISOR_TOKEN"]},
)
roh = lzma.decompress(base64.b64decode(json.load(urllib.request.urlopen(a))["attributes"]["d"]))
neu = json.loads(roh)
liste = json.load(open(I))
assert {e["nr"] for e in liste} == set(neu), "Nummern passen nicht"
if not os.path.exists(S + "index_vor_suchworte.json"):
    shutil.copy2(I, S + "index_vor_suchworte.json")
open(S + "suchworte.json", "wb").write(roh)
for e in liste:
    e["suchworte"] = neu[e["nr"]]
json.dump(liste, open(I + ".neu", "w"), ensure_ascii=False)
os.replace(I + ".neu", I)
print("OK", len(liste), sum("marvel" in e["suchworte"] for e in liste))
