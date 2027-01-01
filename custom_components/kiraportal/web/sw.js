// KiraPortal: hält nur die Oberfläche bereit, damit die App auch bei hängender Verbindung aufgeht. Daten (/api/) laufen nie hierüber.
const LAGER = "kiraportal", WARTEN = 4000;
const DATEIEN = ["/", "/portal.css", "/leaflet/leaflet.css", "/leaflet/leaflet.js", "/anordnung.js", "/arbeitszeit.js", "/ablaeufe.js", "/bestand-mehr.js", "/bestand.js", "/designer.js", "/designs.js",
  "/events.js", "/fernbedienung.js", "/medikamente.js", "/gesundheit.js", "/portal.js", "/logo.svg", "/app.webmanifest", "/app-192.png"];
let haengt = 0; // bis dahin gleich aus dem Lager, sonst wartet jede Datei einzeln

self.addEventListener("install", (e) => e.waitUntil(caches.open(LAGER).then((c) => c.addAll(DATEIEN)).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || !DATEIEN.includes(u.pathname)) return;
  e.respondWith((async () => {
    const lager = await caches.open(LAGER), da = await lager.match(u.pathname);
    if (da && Date.now() < haengt) return da;
    const netz = fetch(e.request).then(async (a) => {
      haengt = 0;
      if (a.ok) await lager.put(u.pathname, a.clone());
      return a;
    });
    if (!da) return netz;
    e.waitUntil(netz.catch(() => {}));
    let uhr;
    const spaet = new Promise((_, nein) => { uhr = setTimeout(nein, WARTEN); });
    try {
      const a = await Promise.race([netz, spaet]);
      return a.ok ? a : da;
    } catch {
      haengt = Date.now() + 10000;
      return da;
    } finally { clearTimeout(uhr); }
  })());
});
