"""Nur zum Ansehen: Aufbau und Umfang der offenen GTIN-Daten von Nudger."""
import collections, csv, io, json, sys, urllib.request, zipfile
csv.field_size_limit(10_000_000)
H = {"User-Agent": "Barcode-List-Builder/1.0"}
def auf(u): return urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=120)
m = json.load(auf("https://data.nudger.fr/manifest.json"))
print(json.dumps(m)[:6000])
urls = []
def geh(x):
    if isinstance(x, dict):
        for v in x.values(): geh(v)
    elif isinstance(x, list):
        for v in x: geh(v)
    elif isinstance(x, str) and x.startswith("http") and x.endswith(".zip"): urls.append(x)
geh(m)
print(urls)
for u in [u for u in urls if any(w in u.lower() for w in ("gtin", "isbn"))][:2]:
    print("==", u)
    with auf(u) as r, open("/tmp/x.zip", "wb") as f:
        while b := r.read(1 << 20): f.write(b)
    with zipfile.ZipFile("/tmp/x.zip") as z:
        print([(i.filename, i.file_size, i.compress_size) for i in z.infolist()])
        for i in z.infolist():
            if not i.filename.endswith(".csv"): continue
            with z.open(i) as f:
                t = io.TextIOWrapper(f, "utf-8", errors="replace", newline="")
                probe = [t.readline() for _ in range(6)]
                for p in probe: print(p[:600].rstrip())
            with z.open(i) as f:
                d = csv.Sniffer().sniff(probe[0], delimiters=",;\t").delimiter
                r = csv.DictReader(io.TextIOWrapper(f, "utf-8", errors="replace", newline=""), delimiter=d)
                n = 0; voll = collections.Counter(); land = collections.Counter(); laenge = collections.Counter(); kat = collections.Counter(); jahr = collections.Counter(); ang = collections.Counter()
                for z2 in r:
                    n += 1
                    for k, v in z2.items():
                        if v: voll[k] += 1
                    land[(z2.get("gs1_country") or "")[:20]] += 1
                    c = z2.get("gtin") or z2.get("isbn") or z2.get("code") or ""
                    laenge[len(c)] += 1; kat[(z2.get("categories") or "")[:60]] += 1; jahr[(z2.get("last_updated") or "")[:4]] += 1; ang[(z2.get("offers_count") or "")[:3]] += 1
                    if n % 700_000 == 5: print("  ", {k: str(v)[:80] for k, v in z2.items()})
                print(n, dict(voll)); print(land.most_common(40)); print(laenge); print(kat.most_common(40)); print(jahr.most_common(12)); print(ang.most_common(12))
    sys.stdout.flush()
