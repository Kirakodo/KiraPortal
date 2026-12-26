<p align="center"><img src="docs/bilder/banner.png" alt="KiraPortal für Home Assistant" width="100%"></p>

Eine eigene Webseite, auf der sich deine Familie mit dem Home-Assistant-Benutzer anmeldet und nur sieht, was du freigibst. Home Assistant selbst muss dafür nicht aus dem Internet erreichbar sein.

<p align="center">
<img src="docs/bilder/anmelden.png" alt="Anmelden am Handy" width="24%">
<img src="docs/bilder/geraete.png" alt="Freigegebene Geräte" width="70%">
</p>

<p align="center"><img src="docs/bilder/aufbau.png" alt="Eltern unterwegs öffnen KiraPortal über https. KiraPortal fragt zu Hause Home Assistant und die ThinkKira-Geräte." width="100%"></p>

## Installation

1. In Home Assistant den Marketplace (HACS) öffnen → **Über einen GitHub-Link hinzufügen** → `https://github.com/Kirakodo/KiraPortal`, Typ **Integration**.
2. **KiraPortal** herunterladen und Home Assistant neu starten.
3. **Einstellungen → Geräte & Dienste → Integration hinzufügen → KiraPortal**.

Danach steht **KiraPortal** links im Menü (nur für Administratoren). Am Anfang ist alles aus.

## Freigeben

1. Für jede Person unter **Einstellungen → Personen** anlegen und **Anmeldung erlauben** einschalten. Tipp: **Nur lokaler Zugriff** einschalten. Das gilt für Home Assistant, das Portal geht trotzdem auch unterwegs.
2. **KiraPortal** öffnen, **Portal** einschalten.
3. Beim Benutzer den Zugang einschalten, dann seine Seiten und Geräte.

<p align="center"><img src="docs/bilder/ha.png" alt="KiraPortal in Home Assistant" width="70%"></p>

| Seite | Zeigt |
| --- | --- |
| Live-Karte | Position, Zeit der Meldung, Akku, SOS |
| Geräte | Verbunden oder nicht, Akku |

Die Geräte kommen aus der Integration [ThinkKira](https://github.com/Kirakodo/ThinkKiraHA). Sie kennt die Position nur, solange sie das Gerät erreicht. Für unterwegs unter **Einstellungen** die **Adresse der Live-Seite** mit `?k=…` eintragen.

## Von außen erreichbar machen

Von außen geht das Portal nur über https, sonst könnte jemand Passwörter mitlesen.

Viele Anschlüsse haben keine eigene IPv4-Adresse mehr. Zeigt der Router eine Adresse zwischen 100.64 und 100.127, geht eine Weiterleitung über IPv4 nicht. Diese Anleitung nimmt deshalb **IPv6**, mit einer FRITZ!Box und einer Domain bei Strato. Wer unterwegs in einem Netz ohne IPv6 ist, kommt so nicht auf das Portal.

**Strato**

1. **Domains → Domainverwaltung → Zahnrad → DNS → Dynamic DNS**: für die Domain aktivieren.
2. **Sicherheit → Passwörter festlegen**: ein eigenes Dynamic-DNS-Passwort vergeben.

**KiraPortal**

3. Unter **Einstellungen** die **Domain**, das **DynDNS-Passwort von Strato** und als **Port** 443 eintragen, speichern und das Portal einschalten. Oben steht dann, welche Adresse bei Strato gemeldet ist. Ändert sie sich, meldet KiraPortal sie innerhalb von 5 Minuten neu.

**FRITZ!Box**

4. **Internet → Freigaben → DynDNS**: für diese Domain ausschalten. Sonst trägt die FRITZ!Box ihre eigene Adresse ein.
5. **Internet → Freigaben → Portfreigaben → Gerät für Freigaben hinzufügen**: Home Assistant auswählen und die vorgeschlagene IPv6 Interface-ID stehen lassen.
6. Zwei neue Freigaben anlegen, jeweils **TCP** und **IPv6**: Port **80** (für das Zertifikat) und Port **443** (Portal). Port 8123 nicht freigeben, auch nicht das ganze Gerät.

**Zertifikat**

7. **Einstellungen → Apps → App installieren → Let's Encrypt**. Unter **Konfiguration** Domain und E-Mail-Adresse eintragen, Challenge **http** lassen, speichern und die App starten. Im Protokoll steht, ob es geklappt hat. Die App beendet sich danach von selbst.
8. In KiraPortal das Portal aus- und wieder einschalten. Dort steht dann „Läuft mit https“.
9. Das Zertifikat gilt 90 Tage. Damit es sich erneuert, eine Automation anlegen: Auslöser **Zeit** 03:00 Uhr, Aktion **App starten** → **Let's Encrypt**. KiraPortal übernimmt das neue Zertifikat selbst.
10. Mit dem Handy ohne WLAN `https://deine-domain` öffnen.

**Mit öffentlicher IPv4** gehen dieselben Schritte, nur meldet der Router die Adresse per DynDNS und leitet 80 und 443 weiter. Die Domain bleibt in KiraPortal dann leer.

Steht ein Proxy wie Nginx davor, trage seine Adresse unter **Vertrauter Proxy** ein und leite 443 an den Proxy.

## Sicherheit

- Name, Passwort und Zwei-Faktor-Anmeldung prüft Home Assistant. Nach einem neuen Passwort oder wenn du den Benutzer abschaltest, ist er auch im Portal abgemeldet.
- Nach 5 falschen Versuchen ist die Adresse 15 Minuten gesperrt. Jeder Fehlversuch steht im Protokoll.
- Eine Anmeldung gilt 30 Tage. **Überall abmelden** beendet sie sofort.
- Das Portal kann nur anzeigen, nichts schalten.
- Die Kartenbilder lädt der Browser von openstreetmap.org.

## Changelog

### 0.2.0

- Von außen über IPv6 erreichbar: KiraPortal meldet seine wechselnde Adresse selbst bei Strato
- Anleitung für FRITZ!Box und Strato

### 0.1.1

- Alle Benutzer und Personen aus Home Assistant stehen in der Liste. Wer sich noch nicht anmelden kann, bekommt einen Hinweis, was fehlt
- Die Liste aktualisiert sich, sobald du wieder auf die Seite kommst
- Neues Logo, Banner und Schaubild

### 0.1.0

- Erste Fassung: Anmelden mit Home-Assistant-Benutzern, Live-Karte und Geräte, Freigabe je Benutzer
