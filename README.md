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

Du brauchst eine öffentliche IPv4-Adresse, auf die deine Domain zeigt (DynDNS). Zeigt der Router eine andere IPv4 als eine Seite wie wieistmeineip.de, geht eine Weiterleitung nicht.

1. Im Router zwei Weiterleitungen (TCP) auf die Adresse von Home Assistant anlegen: außen **80** → innen **80** (für das Zertifikat) und außen **443** → innen **8290** (Portal). Port 8123 nicht weiterleiten.
2. **Einstellungen → Apps → App installieren → Let's Encrypt**. Unter **Konfiguration** deine Domain und E-Mail-Adresse eintragen, Challenge **http** lassen, speichern und die App starten. Im Protokoll steht, ob es geklappt hat. Die App beendet sich danach von selbst.
3. **KiraPortal** öffnen, das Portal aus- und wieder einschalten. Dort steht dann „Läuft mit https“.
4. Das Zertifikat gilt 90 Tage. Damit es sich erneuert, eine Automation anlegen: Auslöser **Zeit** 03:00 Uhr, Aktion **App starten** → **Let's Encrypt**. KiraPortal übernimmt das neue Zertifikat selbst.
5. Mit dem Handy ohne WLAN `https://deine-domain` öffnen.

Steht ein Proxy wie Nginx davor, trage seine Adresse unter **Vertrauter Proxy** ein und leite 443 an den Proxy.

## Sicherheit

- Name, Passwort und Zwei-Faktor-Anmeldung prüft Home Assistant. Nach einem neuen Passwort oder wenn du den Benutzer abschaltest, ist er auch im Portal abgemeldet.
- Nach 5 falschen Versuchen ist die Adresse 15 Minuten gesperrt. Jeder Fehlversuch steht im Protokoll.
- Eine Anmeldung gilt 30 Tage. **Überall abmelden** beendet sie sofort.
- Das Portal kann nur anzeigen, nichts schalten.
- Die Kartenbilder lädt der Browser von openstreetmap.org.

## Changelog

### 0.1.1

- Alle Benutzer und Personen aus Home Assistant stehen in der Liste. Wer sich noch nicht anmelden kann, bekommt einen Hinweis, was fehlt
- Die Liste aktualisiert sich, sobald du wieder auf die Seite kommst
- Neues Logo, Banner und Schaubild

### 0.1.0

- Erste Fassung: Anmelden mit Home-Assistant-Benutzern, Live-Karte und Geräte, Freigabe je Benutzer
