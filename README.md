<p align="center"><img src="docs/bilder/banner.png" alt="KiraPortal für Home Assistant" width="100%"></p>

Eine eigene Webseite, auf der sich deine Familie mit dem Home-Assistant-Benutzer anmeldet und nur sieht, was du freigibst. Home Assistant selbst muss dafür nicht aus dem Internet erreichbar sein.

<p align="center">
<img src="docs/bilder/anmelden.png" alt="Anmelden am Handy" width="24%">
<img src="docs/bilder/start.png" alt="Startseite mit Kacheln" width="70%">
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
3. Unter **Seiten** einschalten, was es im Portal geben soll, und darunter auswählen, was darauf steht.
4. Beim Benutzer den Zugang einschalten, dann seine Seiten und Geräte.

Nach dem Anmelden kommt jeder auf eine Startseite mit einer Kachel je freigegebener Seite.

<p align="center"><img src="docs/bilder/ha.png" alt="KiraPortal in Home Assistant" width="70%"></p>

| Seite | Zeigt |
| --- | --- |
| Live-Karte | Position, Zeit der Meldung, Akku, SOS |
| Geräte | Verbunden oder nicht, Akku |
| Autos | Standort, Tempo, Akku und Adresse aus Traccar |
| Bestandsliste | Grocy, zum Ansehen und Eintragen |
| Wetter | Jetzt und die nächsten Tage |
| Familie | Wer zu Hause ist |
| Räume | Temperatur und Luftfeuchte je Bereich |
| Kalender | Termine der nächsten 14 Tage |
| Listen | Offene Punkte aus Einkaufs- und Aufgabenlisten |
| Eigene Apps | Kachel zu einer anderen Webseite, zum Beispiel ChallengeMe oder Regalblick |

Die Geräte kommen aus der Integration [ThinkKira](https://github.com/Kirakodo/ThinkKiraHA). Sie kennt die Position nur, solange sie das Gerät erreicht. Für unterwegs unter **Einstellungen** die **Adresse der Live-Seite** mit `?k=…` eintragen.

## Autos aus Traccar

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen → Traccar Server**. Host `localhost`, Port `8082` und die Anmeldung aus Traccar.
2. In KiraPortal die Seite **Autos** einschalten und darunter die Autos auswählen.

Tempo, Adresse und Akku erscheinen, wenn du beim Auto die Entitäten dafür einschaltest. Traccar selbst bleibt zu Hause.

## Bestandsliste mit Grocy

Die Seite öffnet die App Grocy, die in Home Assistant läuft. KiraPortal reicht nur diese eine App durch, und nur an Benutzer mit dieser Seite.

- Wer die Seite sieht, kann in Grocy alles, was sein Grocy-Benutzer darf. Lege in Grocy für jeden einen eigenen Benutzer mit passenden Rechten an.
- Steht in der App unter **Konfiguration** ein `grocy_ingress_user`, sind alle ohne Anmeldung dieser Benutzer. Leer: Jeder meldet sich einmal bei Grocy an.
- Ändere vorher das Startpasswort `admin` von Grocy.

<p align="center"><img src="docs/bilder/grocy.png" alt="Grocy im Portal" width="70%"></p>

## Von außen erreichbar machen

Von außen geht das Portal nur über https, sonst könnte jemand Passwörter mitlesen.

Viele Anschlüsse haben keine eigene IPv4-Adresse mehr. Zeigt der Router eine Adresse zwischen 100.64 und 100.127, geht eine Weiterleitung über IPv4 nicht. Diese Anleitung nimmt deshalb **IPv6**, mit einer FRITZ!Box und einer Domain bei Strato. Wer unterwegs in einem Netz ohne IPv6 ist, kommt so nicht auf das Portal.

Die wechselnde Adresse verwaltet allein die FRITZ!Box über MyFRITZ!. Ihr normales DynDNS reicht dafür nicht: Es meldet die IPv6-Adresse der FRITZ!Box, nicht die von Home Assistant.

**KiraPortal**

1. Unter **Einstellungen** als **Port** 443 eintragen, speichern und das Portal einschalten.

**FRITZ!Box**

2. **Internet → MyFRITZ!-Konto**: anmelden, falls noch nicht geschehen.
3. **Internet → Freigaben → Portfreigaben → Gerät für Freigaben hinzufügen**: Home Assistant auswählen und die vorgeschlagene IPv6 Interface-ID stehen lassen.
4. Zwei neue **MyFRITZ!-Freigaben** anlegen: **HTTP-Server** (Port 80, für das Zertifikat) und **HTTPS-Server** (Port 443, Portal). Port 8123 nicht freigeben, auch nicht das ganze Gerät.
5. Die FRITZ!Box zeigt danach eine Adresse wie `homeassistant.abc123.myfritz.net`. Diese kopieren, ohne `https://` und ohne Port.

**Strato**

6. Eine Subdomain anlegen, zum Beispiel `portal.deine-domain`. Die Hauptdomain selbst kann bei Strato keinen CNAME bekommen.
7. **Domains → Domainverwaltung → Subdomains anzeigen → Subdomain → DNS-Verwaltung → CNAME-Record → verwalten**: die Adresse aus Schritt 5 eintragen. Für diese Subdomain darf kein DynDNS an sein.

**Zertifikat**

8. **Einstellungen → Apps → App installieren → Let's Encrypt**. Unter **Konfiguration** die Subdomain und E-Mail-Adresse eintragen, Challenge **http** lassen, speichern und die App starten. Im Protokoll steht, ob es geklappt hat. Die App beendet sich danach von selbst.
9. In KiraPortal das Portal aus- und wieder einschalten. Dort steht dann „Läuft mit https“.
10. Das Zertifikat gilt 90 Tage. Damit es sich erneuert, eine Automation anlegen: Auslöser **Zeit** 03:00 Uhr, Aktion **App starten** → **Let's Encrypt**. KiraPortal übernimmt das neue Zertifikat selbst.
11. Mit dem Handy ohne WLAN `https://portal.deine-domain` öffnen.

**Mit öffentlicher IPv4** gehen dieselben Schritte, nur meldet der Router die Adresse per DynDNS und leitet 80 und 443 weiter.

Steht ein Proxy wie Nginx davor, trage seine Adresse unter **Vertrauter Proxy** ein und leite 443 an den Proxy.

## Sicherheit

- Name, Passwort und Zwei-Faktor-Anmeldung prüft Home Assistant. Nach einem neuen Passwort oder wenn du den Benutzer abschaltest, ist er auch im Portal abgemeldet.
- Nach 5 falschen Versuchen ist die Adresse 15 Minuten gesperrt. Jeder Fehlversuch steht im Protokoll.
- Eine Anmeldung gilt 30 Tage. **Überall abmelden** beendet sie sofort.
- Das Portal zeigt nur an und schaltet nichts. Ausnahme ist die Bestandsliste: In Grocy kann man auch eintragen.
- Andere Apps wie Terminal oder Datei-Editor lassen sich nicht öffnen.
- Die Kartenbilder lädt der Browser von openstreetmap.org.

## Changelog

### 0.4.0

- Neue Seite Bestandsliste: Grocy direkt im Portal
- Neue Seite Autos: Karte mit den Autos aus Traccar

### 0.3.0

- Startseite nach dem Anmelden, mit einer Kachel je freigegebener Seite
- Neue Seiten: Wetter, Familie, Räume, Kalender und Listen. Alle sind am Anfang aus
- Eigene Apps als Kachel, ChallengeMe und Regalblick sind schon eingetragen
- Seiten lassen sich für alle ein- und ausschalten
- KiraPortal meldet keine Adresse mehr bei Strato, das macht allein die FRITZ!Box. Ein gespeichertes DynDNS-Passwort wird gelöscht

### 0.2.0

- Von außen über IPv6 erreichbar: KiraPortal meldet seine wechselnde Adresse selbst bei Strato
- Anleitung für FRITZ!Box und Strato

### 0.1.1

- Alle Benutzer und Personen aus Home Assistant stehen in der Liste. Wer sich noch nicht anmelden kann, bekommt einen Hinweis, was fehlt
- Die Liste aktualisiert sich, sobald du wieder auf die Seite kommst
- Neues Logo, Banner und Schaubild

### 0.1.0

- Erste Fassung: Anmelden mit Home-Assistant-Benutzern, Live-Karte und Geräte, Freigabe je Benutzer
