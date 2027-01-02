<p align="center"><img src="docs/bilder/banner.png" alt="KiraPortal für Home Assistant" width="100%"></p>

Eine eigene Webseite, auf der sich deine Familie mit dem Home-Assistant-Benutzer oder einem eigenen Benutzer anmeldet und nur sieht, was du freigibst. Home Assistant selbst muss dafür nicht aus dem Internet erreichbar sein.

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
| Bestandsliste | Vorräte und Einkaufsliste aus Grocy, zum Ansehen und Eintragen |
| Wetter | Jetzt und die nächsten Tage |
| Familie | Wer zu Hause ist |
| Räume | Temperatur und Luftfeuchte je Bereich |
| Kalender | Termine der nächsten 14 Tage |
| Listen | Offene Punkte aus Einkaufs- und Aufgabenlisten |
| Lichtvorhang | An/aus, Helligkeit, Farben und Szenen, mit Vorschau |
| Gesundheit | Tabletten, Medikationsplan, Messwerte und Schmerz-Tagebuch aus Gesundheit+, jeder nur seine eigenen |
| Arbeitszeit | Ein- und ausstempeln, Pause, Rest und Überstunden, Stundenzettel als PDF, jeder nur seine eigene |
| Fernbedienungen | Fernseher von Samsung und LG bedienen, auch im Vollbild |
| Eigene Seiten | Was du selbst zusammenstellst: Texte, Bilder, Links, Werte, Karten, Kameras |
| Eigene Apps | Kachel zu einer anderen Webseite, zum Beispiel ChallengeMe oder Regalblick |

Die Geräte kommen aus der Integration [ThinkKira](https://github.com/Kirakodo/ThinkKiraHA). Sie kennt die Position nur, solange sie das Gerät erreicht. Für unterwegs unter **Einstellungen** die **Adresse der Live-Seite** mit `?k=…` eintragen.

## Reiter und eigene Anordnung

Große Seiten sind in Reiter aufgeteilt: die Gesundheit in Heute, Medikamente, Medikationsplan, Messwerte und Tagebuch, der Lichtvorhang in Steuern, Designs, Eigene Bilder, Abläufe und Events.

Mit dem **Stift** oben rechts stellt sich jeder seine Seiten selbst zusammen: Bereiche am Griff ziehen oder mit den Pfeilen verschieben, ausblenden, am PC halb oder ganz breit zeigen, auf einen anderen Reiter legen, Reiter anlegen, umbenennen und auflösen. Das gilt nur für den eigenen Benutzer, dafür auf allen seinen Geräten. **Zurücksetzen** bringt die Seite in den Zustand vom Anfang. Auf der Startseite geht es um die Kacheln, das Menü unten folgt ihrer Reihenfolge. Bei der Bestandsliste sind es die Reiter, bei den Fernbedienungen die Tastenreihen. Live-Karte, Kalender und das vollständige Grocy lassen sich nicht umstellen. Was später neu dazukommt, erscheint neben den Bereichen, zu denen es gehört.

## Fernbedienungen

Die Seite zeigt jeden Fernseher aus den Integrationen Samsung Smart TV und LG webOS TV, benannt nach seinem Bereich. Der Knopf mit den vier Ecken macht die Fernbedienung so groß wie den Bildschirm, im Querformat zweispaltig, und hält den Bildschirm an. Lautstärke, Sender und Pfeile lassen sich gedrückt halten. Einschalten geht, wenn der Fernseher in Home Assistant dafür eingerichtet ist (zum Beispiel mit Wake on LAN). Gib die Seite nur Personen frei, die deine Fernseher auch von unterwegs schalten dürfen.

## Gesundheit

Die Seite braucht die Integration Gesundheit+. Sie zeigt die Tabletten von heute, Medikamente bei Bedarf, Messwerte mit Verlauf und das Schmerz-Tagebuch. Eintragen, verschieben, auslassen und nachtragen geht auch von unterwegs.

Blutzucker und die anderen Blutwerte stehen bei den Messwerten, auch wenn es noch keinen gibt. Eintragen geht von Hand, der erste Wert schaltet die Messart in Gesundheit+ ein. Mit einem verbundenen Blutmessgerät kommen die Werte von selbst. Kontrollmessungen und Messungen mit falscher Uhr sind durchgestrichen und zählen nicht. Blutzucker steht in mg/dL und mmol/L nebeneinander, vorne die Einheit, die dein Sensor in Home Assistant hat. In dieser trägst du auch ein. Der grüne Bereich im Verlauf ist der übliche Zielbereich bei Diabetes, deinen eigenen legt dein Arzt fest.

Ab Gesundheit+ 3.2.0 gibt es den Reiter Medikamente: eine Zeile je Medikament, antippen öffnet mehr. Unter dem Namen stehen Wirkstoff und Handelsname, sobald sie eingetragen sind. Dort lässt sich ein Medikament absetzen, pausieren, wieder einnehmen oder die Dosis ändern, auch für einen späteren Tag. Vor dem Speichern steht unter „Das passiert“, was sich ändert, danach geht „Rückgängig“. Nimmt eine zweite Person dasselbe Medikament, geht das Ändern nur in Home Assistant. Der Medikationsplan hat einen eigenen Reiter, zum Ansehen und zum Speichern, Drucken und Senden als PDF. Er ist selbst erstellt und kein ärztliches Dokument.

Jeder sieht und ändert nur die Person, die in Gesundheit+ mit seinem Benutzer verknüpft ist. Das gilt auch für Verwalter. Bei zusammengefassten Benutzern zählen beide. Eigene Benutzer nur fürs Portal haben dort keine Person. Neue Medikamente anlegen und ganz löschen bleibt in Home Assistant.

## Arbeitszeit

Jeder stempelt für sich und sieht nur seine eigenen Zeiten. Das gilt auch für Verwalter. Die Seite hat vier Reiter:

- **Stempeln:** Einstempeln, Pause machen, Pause beenden, Ausstempeln. Oben steht, wie viel heute noch fehlt, wann man **frühestens gehen kann** und **spätestens gehen muss**, mit dem Grund dahinter, und ob Feiertag ist, darunter die Woche und die Überstunden. Ein falscher Stempel lässt sich zehn Minuten lang zurücknehmen.
- **Zeiten:** ein Kalender mit den Feiertagen und alle Tage eines Monats. Antippen zum Ändern, dazu Zeiten nachtragen und Urlaub, krank oder Überstunden frei eintragen. Der **Stundenzettel** lässt sich als PDF ansehen, speichern und senden oder als CSV für Excel speichern, für einen Monat oder einen anderen Zeitraum. **Senden** öffnet die Auswahl des Handys mit dem PDF im Anhang. **Per E-Mail** speichert das PDF und öffnet eine fertige E-Mail an den Arbeitgeber, das PDF hängst du selbst an.
- **Urlaub:** Urlaub oder Überstundenabbau planen, dann bestätigen: eingereicht, genehmigt oder abgelehnt. Erst genehmigte Tage stehen als frei in den Zeiten. Dazu das Urlaubskonto mit Resturlaub, ein Jahreskalender und **Vorschläge**, wie sich mit wenigen Tagen rund um Feiertage lange frei machen lässt. Zeiten der Wiedereingliederung bleiben dabei außen vor.
- **Einstellungen:** Stunden pro Woche oder für jeden Tag einzeln, auch ab einem bestimmten Datum. Die **stufenweise Wiedereingliederung** mit Zeitraum, Stunden am Tag, Höchststunden in der Woche und Tagen je Stufe: Solange eine Stufe läuft, gilt sie statt der normalen Arbeitszeit. Dazu Arbeitgeber, Heiligabend und Silvester (ganz, halb oder frei, auf Wunsch einen arbeiten und den anderen frei), Feiertage nach Bundesland (die aus einem zweiten, zum Beispiel dem Wohnort, werden nur angezeigt), Pflichtpause und Startwert der Überstunden.

Dieselbe Seite gibt es als Karte `custom:kiraportal-arbeitszeit` für Dashboards in Home Assistant, am besten als Ansicht vom Typ „Panel“. Auch dort sieht jeder nur die eigenen Zeiten. Sie steht Administratoren offen und allen, denen die Seite im Portal freigegeben ist.

**Arbeitgeber wechseln** geht in den Einstellungen mit dem ersten Tag beim neuen. Ab dann gelten eigene Stunden, Regeln, Urlaubstage und Angaben, das Überstundenkonto beginnt neu. Alles davor bleibt unverändert, und ein Stundenzettel enthält immer nur einen Arbeitgeber.

**Kalender:** In den Einstellungen wählst du, in welchen Kalender aus Home Assistant genehmigter Urlaub und Überstundenabbau kommen. Änderst oder löschst du den Antrag, ändert sich der Termin mit. Andere Termine fasst KiraPortal nicht an. Aus gewählten Kalendern übernimmt es ganztägige Termine, die mit Wörtern wie „Krank“, „Urlaub“ oder „Betriebsferien“ beginnen. Die Wörter lassen sich ändern. Eigene Angaben gehen vor, krank im Urlaub gibt den Urlaubstag zurück, und in der Wiedereingliederung zählt weiter die Stufe. Abgeglichen wird alle 10 Minuten. Administratoren können alle Kalender wählen, andere nur die auf der Seite „Kalender“ freigegebenen und nur zum Lesen.

**Kernarbeitszeit und erlaubte Arbeitszeit** stehen in den Einstellungen und sind am Anfang aus. In der Kernarbeitszeit muss man da sein, Pausen sind erlaubt. An freien Tagen und in der Wiedereingliederung gilt sie nicht. Die erlaubte Arbeitszeit hat einen frühesten Anfang, ein spätestes Ende und eine Höchstdauer am Tag (voreingestellt 10 Stunden). KiraPortal weist beim Stempeln darauf hin und markiert die Tage unter „Zeiten“. Auf dem Stundenzettel steht davon nur Zeit, die nicht mitzählt.

Gestempelt wird auf volle Minuten. Arbeit über Mitternacht zählt zu dem Tag, an dem sie beginnt. Fehlt Pause, zieht KiraPortal sie ab (über 6 Stunden 30 Minuten, über 9 Stunden 45 Minuten), das lässt sich ausschalten. Lücken zwischen zwei Einträgen am selben Tag zählen als Pause. Die Zeiten liegen in `.storage/kiraportal.arbeitszeit` und sind damit in jeder Sicherung von Home Assistant.

## Lichtvorhang

Die Seite schaltet `light.lichtvorhang`, bei einer Gruppe immer alle Vorhänge zusammen. Die Szenen- und Farbknöpfe liest KiraPortal aus dem Dashboard `licht-vorhang`: Ein neuer Knopf dort erscheint auch im Portal. Übernommen werden nur Knöpfe, die diesen Vorhang schalten. Große Szenen über beide Vorhänge kommen aus der Karte `lichtvorhang-szenen-card`, das Herz merkt sich Lieblinge für alle, auch im Dashboard.

### Events und Zeitplan

Gibt es `sensor.lichtvorhang_events`, zeigt das Portal unter **Events** die Festtage, an denen der Vorhang von selbst etwas Passendes zeigt: Designs, eigene Bilder, große Szenen, Abläufe und Farben, auch gemischt. In der Liste wird nichts geschaltet: Antippen öffnet ein Event. Dort lässt es sich ein- und ausschalten, und Name, Tag, Uhrzeit, Inhalte sowie Wechsel und Gruß werden einzeln geändert. Erst **Speichern** gilt. **Neues Event** führt in fünf Schritten zu einem eigenen Event, **Event löschen** fragt nach und lässt sich zurücknehmen. Gelöschte Festtage stehen am Ende der Liste und kommen mit allen Einstellungen wieder.

Das Rechnen und Starten übernimmt Home Assistant. Der Sensor liefert im Attribut `liste` alle Events, gespeichert wird in `input_boolean.lichtvorhang_ev_<id>` und `input_text.lichtvorhang_ev_<id>`. Eigene Events ohne Tag sind freie Plätze, so viele neue lassen sich anlegen. Dieselbe Seite gibt es für Dashboards als Karte `custom:kiraportal-events`.

Der **Zeitplan** `schedule.govee_vorhang_zeitplan` steht im selben Reiter. Dort lassen sich die Zeiten je Wochentag ändern und die Automation `automation.goovee_lichtvorhang` ein- und ausschalten.

### Eigene Bilder

Unter **Eigene Bilder** lassen sich Bilder und Animationen für zwei Vorhänge nebeneinander malen (40 x 26 Punkte, bis zu 5 Bilder, mehr spielt der Vorhang nicht ab). Im Dashboard geht das mit einer Karte:

```yaml
type: custom:kiraportal-designer
```

Jeder kann alle Bilder öffnen, aber nur seine eigenen ändern und löschen. Administratoren dürfen das in Home Assistant bei allen. Die Bilder liegen als `<Nummer>.json` im Ordner `kiraportal_entwuerfe` der Konfiguration: `bilder` ist eine Liste aus `ms` (Dauer) und `rgb` (Base64, 26 Zeilen zu 40 Pixeln, je 3 Byte). Zum Anzeigen ruft KiraPortal `script.lichtvorhang_entwurf` mit der Nummer im Feld `entwurf` auf. Ohne dieses Skript lässt sich malen und speichern, aber nichts zeigen.

### Fan-Designs

Liegen im Ordner `govee/designs` der Konfiguration fertige Designs, erscheinen sie im Portal unter **Designs** und im Dashboard mit `type: custom:kiraportal-designs`. Erwartet wird eine `index.json` mit einer Liste aus `nr` (4 bis 6 Ziffern), `name`, `titel`, `anzahl_bilder` und `kategorie`, dazu je Design eine Vorschau `<nr>.png`. Zum Starten ruft KiraPortal `script.lichtvorhang_design` mit der Nummer im Feld `nr` auf. Die Designs selbst gehören nicht zu KiraPortal und werden nicht weitergegeben.

Damit die Vorschau stimmt, schreiben die Skripte nach dem Start `design:<nr>` oder `entwurf:<Nummer>` in `input_text.lichtvorhang_grosse_szene`.

### Abläufe

Ein Ablauf zeigt mehrere Dinge nacheinander, zum Beispiel einen Countdown bis Mitternacht, dann Feuerwerk, dann die neue Jahreszahl. Schritte sind Text, Countdown, Animation, Uhrzeit, Tage zählen, Wetter, eigene Bilder, Fan-Designs, große Szenen, ein zufälliger Liebling und Ausschalten. Für den Anfang gibt es Vorlagen.

Ein Ablauf startet auf Knopfdruck oder von selbst (einmal, an Wochentagen oder jedes Jahr). Er läuft in Home Assistant, Handy und PC können aus sein. Nach einem Neustart macht er an der richtigen Stelle weiter. Wer den Lichtvorhang anders bedient, beendet damit den Ablauf.

Vor jedem Start schaltet KiraPortal den Vorhang ein. Gibt es `script.lichtvorhang_sicher_an`, übernimmt das Skript das Einschalten und Prüfen. Ist der Vorhang danach nicht an, startet der Ablauf nicht und sagt warum.

**Zeitplan ignorieren** legt fest, was für einen Ablauf mit Startzeit gilt, wenn es `schedule.govee_vorhang_zeitplan` gibt:

- **Nein** (Standard): Er startet nur, wenn der Vorhang laut Zeitplan an ist, und endet, wenn der Zeitplan ihn ausschaltet.
- **Ja**: Er startet immer. Solange er läuft, ist `input_boolean.lichtvorhang_zeitplan_pause` an, damit deine Automation nichts ausschaltet. Bleibt das letzte Bild stehen, gilt die Pause, bis der Zeitplan den Vorhang das nächste Mal einschaltet oder du den Ablauf beendest.

Gibt es `input_boolean.lichtvorhang_ablauf_laeuft`, ist er an, solange irgendein Ablauf läuft. Eigene Automationen können damit warten, bis der Vorhang frei ist.

```yaml
type: custom:kiraportal-ablaeufe
```

Für eigene Automationen gibt es zwei Dienste. `kiraportal.ablauf_starten` nimmt die Nummer des Ablaufs im Feld `ablauf` und kehrt sofort zurück. Mit `bis` (Unixzeit) endet der Ablauf spätestens dann, auch wenn er sich wiederholt, das letzte Bild bleibt stehen. Er läuft dann auch gegen den Zeitplan, ohne die Pause zu setzen. `kiraportal.ablauf_stoppen` beendet den laufenden Ablauf. Am Ende kommt immer das Ereignis `kiraportal_ablauf_beendet` mit `ablauf` und `grund`: `fertig`, `fremd` (Vorhang anders benutzt, von Hand beendet oder von einem anderen Ablauf abgelöst) oder `fehler`.

Der Countdown zeigt je Minute ein stehendes Bild. Die letzten 60 Sekunden zählt er live über eine offene Bluetooth-Verbindung, immer nach der Uhr: Reißt die Verbindung kurz ab, fehlen einzelne Zahlen, danach stimmt die Anzeige wieder. Zur Null steht sofort das Ergebnis da, wenige Sekunden später mit Feuerwerk. Dafür muss das [Senden per Bluetooth](#senden-per-bluetooth) eingerichtet sein.

### Senden per Bluetooth

Der Dienst `kiraportal.vorhang_senden` schickt ein Fan-Design (`design`) oder einen Entwurf (`entwurf`) an den Vorhang, mit `start` erst zu einer bestimmten Unixzeit. Home Assistant braucht dafür Bluetooth in Reichweite des Vorhangs. Seine Adresse steht in `/config/govee/bluetooth.json`: `{"links": "AA:BB:CC:DD:EE:FF"}`. Bei zwei gekoppelten Vorhängen reicht der linke, er gibt das Bild an den rechten weiter.

Der Vorhang nimmt nur eine Verbindung an. Ist die Govee-App offen, geht das Senden nicht. KiraPortal trennt deshalb nach 20 Sekunden.

### Vorschau

Die Vorschau ist nachgezeichnet. Sie zeigt, welche Szene Home Assistant kennt. Was in der App des Herstellers gestartet wurde, kommt dort nicht immer an.

## Eigene Seiten

Unter **Eigene Seiten → Neue Seite** eine Seite aus Bausteinen zusammenstellen, speichern und danach bei den Benutzern freigeben.

| Baustein | Zeigt |
| --- | --- |
| Text | Freier Text mit Absätzen |
| Bild | Ein Bild vom Gerät. Es wird verkleinert, Ort und Kameradaten werden entfernt |
| Link | Knopf zu einer Webseite, mit `tel:` zum Anrufen, mit `mailto:` für eine E-Mail |
| Werte | Beliebige Entitäten aus Home Assistant, nur zum Ansehen |
| Karte | Personen, Geräte mit Standort und Zonen |
| Kamera | Das aktuelle Bild einer Kamera, alle 30 Sekunden neu |

Die Bilder liegen im Ordner `kiraportal_bilder` der Konfiguration. Wer eine Seite nicht freigegeben hat, kommt auch nicht an ihre Bilder und Kameras.

## Eigene Live-Seiten

Unter **Live-Seiten** einen Namen eintragen und **Live-Seite erstellen** drücken. Jede Seite hat einen eigenen Link, an den ThinkKira-Geräte ihre Position schicken, im selben Format wie bisher. Den Link im Konfigurator des Geräts unter **GPS → Live-Standort** eintragen und die Seite danach bei den Benutzern freigeben.

- Mit Home Assistant Cloud und Fernzugriff gibt es eine Adresse, die aus jedem Netz geht. Die andere führt direkt zum Portal. Hat dein Anschluss nur IPv6, muss das Gerät auch IPv6 können.
- Die Karte zeigt den Weg der letzten 24 Stunden. Geräte ohne Meldung verschwinden nach 7 Tagen.
- **Link erstellen** legt weitere Links für dieselbe Karte an, zum Beispiel für jedes Gerät einen. Jeder lässt sich einzeln löschen.
- Wer einen Link kennt, kann Positionen senden und lesen. **Neuer Hauptlink** macht den ersten Link ungültig.

## Eigene Benutzer nur fürs Portal

Unter **Benutzer** lassen sich Benutzer anlegen, die nur auf diese Webseite kommen und nicht in Home Assistant. Name eintragen, Passwort eintragen oder vorschlagen lassen, **Benutzer anlegen** drücken und danach seine Seiten einschalten.

- Name und Passwort ändern oder den Benutzer löschen: unter seinem Namen **Name, Passwort, Löschen** aufklappen.
- Sperren: den Schalter neben dem Namen ausschalten. Er ist sofort überall abgemeldet.
- Vergessene Passwörter lassen sich nicht anzeigen, nur neu vergeben. Eine Zwei-Faktor-Anmeldung gibt es nur bei Benutzern aus Home Assistant.

## Aliasnamen

Bei jedem Benutzer lassen sich Aliasnamen eintragen, zum Beispiel `Mama`. Damit geht die Anmeldung im Portal auch, mit demselben Passwort.

## Benutzer zusammenfassen

Hat jemand zwei Benutzer, lassen sie sich zu einem Login zusammenfassen: unter **Benutzer** beim Login, der bleiben soll, den anderen auswählen. Danach gilt im Portal nur noch dieser Login. Der Name und die Aliasnamen des anderen gehen weiter, aber mit dem Passwort des Logins, der bleibt. Zu sehen ist, was einer der beiden sehen durfte. Eigene Bilder und Abläufe des anderen bleiben erhalten, bearbeiten lassen sie sich im Portal nur als Kopie. An den Benutzern in Home Assistant ändert sich nichts.

**Trennen** macht alles rückgängig: Der andere bekommt seinen Login und seine Freigaben zurück, und was durch ihn dazukam, fällt beim ersten weg.

## Bestandsliste mit Grocy

Die Seite zeigt Vorräte und Einkaufsliste aus der App Grocy, die in Home Assistant läuft: suchen, nach Ort oder Haltbarkeit filtern, mit **−** und **+** buchen (mit Rückgängig), auf die Einkaufsliste setzen und abhaken. Ein Tipp auf ein Produkt zeigt alles Weitere: dazulegen mit Datum, Preis und Geschäft, verbrauchen, öffnen, zählen, umlagern, wegwerfen, dazu jede Packung einzeln und die letzten Buchungen.

- **Scannen:** Ein Handscanner am PC oder ein Bluetooth-Scanner am Handy geht sofort, sobald die Seite offen ist. Er muss nach dem Code Enter senden, das ist die übliche Einstellung. Der Knopf **Scannen** fragt zuerst, was du tun möchtest (Einkauf einräumen, verbrauchen, anbrechen, nachsehen, Inventur, umlagern, auf die Einkaufsliste), und zeigt dann, was jeder Scan bewirkt. Dort ist auch die **Kamera**. In der Home-Assistant-App ist das der eingebaute Scanner der App. Im Browser braucht die Kamera https, also das Portal. Jeder Scan piept und zeigt kurz Produkt und Menge, zwei tiefe Töne heißen: unbekannt oder nicht gebucht. Der Ton lässt sich dort abschalten.
- **Nach dem Einkaufen:** **Scannen → Einkauf einräumen** und alles nacheinander abscannen. Jeder Scan legt eine Packung in den Bestand, die Kamera macht von selbst mit dem nächsten weiter. Darunter steht, was schon drin ist, mit **−** und **+** zum Berichtigen. Unbekannte Strichcodes halten nicht auf, sie sammeln sich zum Zuordnen.
- **Inventur:** **Scannen → Inventur** und alles scannen, was da ist, oder Mengen eintippen. Der Zwischenstand bleibt auf dem Gerät gespeichert. **Inventur abschließen** zeigt, was sich ändert und was im Bestand steht, aber nicht gezählt wurde. Erst danach wird gebucht, dann ersetzt die gezählte Menge den alten Bestand.
- **Einkaufslisten:** mehrere Listen, Punkte ändern oder streichen, Erledigtes mit einem Tipp in den Vorrat legen.
- **Rezepte und Speiseplan:** sehen, was fehlt, Fehlendes auf die Einkaufsliste setzen, kochen (bucht die Zutaten ab), Woche planen.
- **Mehr:** Verlauf mit Rückgängig. Verwalter von Home Assistant ändern hier auch die Stammdaten (Produkte, Strichcodes, Orte, Geschäfte, Gruppen, Einheiten) und schreiben Rezepte. Alle anderen können buchen, aber keine Stammdaten ändern oder löschen.

Dieselbe Seite gibt es als Karte `custom:kiraportal-bestand` für Dashboards in Home Assistant. Dort sehen sie Administratoren und alle, denen die Seite im Portal freigegeben ist.

Ist die Seite eingeschaltet, gibt es die Einkaufsliste auch als Aufgabenliste `todo.einkaufsliste` in Home Assistant, zum Beispiel für Sprachassistenten. Beides ist dieselbe Liste in Grocy. „2 Milch“ oder „Milch (2)“ setzt bei einem bekannten Produkt die Menge, alles andere wird eine Notiz.

**Mit Google Tasks verknüpfen:** Gibt es in Home Assistant die Integration Google Tasks und darin eine Liste mit dem Namen **Einkaufszettel**, hält KiraPortal sie mit der ersten Einkaufsliste in Grocy gleich, in beide Richtungen. Änderungen aus Home Assistant, Portal und Bestandsliste gehen sofort weiter, Änderungen aus Google Tasks und aus dem vollständigen Grocy nach wenigen Sekunden. Andere Listen bleiben unberührt.

- Eintragen, abhaken, wieder öffnen, umbenennen und löschen gelten auf beiden Seiten. Steht etwas schon auf dem Zettel, entsteht kein zweiter Eintrag.
- Was in Grocy eingeräumt oder aufgeräumt wird, verschwindet auch in Google.
- Haben beide Seiten denselben Eintrag umbenannt, gilt der Text aus Grocy.
- Verschwinden in Google auf einmal alle Einträge (mehr als zwei), löscht KiraPortal in Grocy nichts, sondern trägt sie in Google wieder ein.
- Neue, umbenannte und gelöschte Listen aus Google Tasks übernimmt KiraPortal in Home Assistant von selbst, nach wenigen Sekunden. Dafür lädt es die Integration Google Tasks kurz neu. Die Namen stehen dort genau wie in Google, auch mit großen Buchstaben. Hast du eine Liste in Home Assistant selbst umbenannt, bleibt dein Name. In Google ändert sich dadurch nichts. Auch neue Einträge in den anderen Google-Listen sind so nach wenigen Sekunden da statt nach 30 Minuten. Dafür fragt KiraPortal Google alle fünf Sekunden, das ist etwa ein Drittel der Abfragen, die Google am Tag erlaubt. Eine Liste, die du in Home Assistant über **Liste erstellen** anlegst, bleibt in Home Assistant. Neue Listen für Google legst du in Google Tasks an.
- Welche Listen auf der To-do-Seite von Home Assistant stehen, stellst du im Menüpunkt **KiraPortal** unter **Seiten → To-do-Seite in Home Assistant** ein. So steht der Einkauf dort nicht doppelt, wenn du die `Einkaufsliste` aus Grocy ausblendest. Der Abgleich läuft weiter.

**Vollständiges Grocy öffnen** unter „Mehr“ führt zur App selbst. KiraPortal reicht nur diese eine App durch, und nur an Benutzer mit dieser Seite.

- Trage in der App unter **Konfiguration** bei `grocy_ingress_user` einen **vorhandenen** Grocy-Benutzer ein. Dann braucht niemand eine zweite Anmeldung. Einen unbekannten Namen legt Grocy als neuen Benutzer an.
- Alle mit dieser Seite buchen dann als dieser Benutzer und können alles, was er darf. Die Anmeldung am Portal bleibt nötig.
- Ändere vorher das Startpasswort `admin` von Grocy.

<p align="center"><img src="docs/bilder/grocy.png" alt="Grocy im Portal" width="70%"></p>

## Von außen erreichbar machen

Von außen geht das Portal nur über https, sonst könnte jemand Passwörter mitlesen.

Viele Anschlüsse haben keine eigene IPv4-Adresse mehr. Zeigt der Router eine Adresse zwischen 100.64 und 100.127, geht eine Weiterleitung über IPv4 nicht. Diese Anleitung nimmt deshalb **IPv6**, mit einer FRITZ!Box und einer Domain bei Strato. Wer unterwegs in einem Netz ohne IPv6 ist, kommt so nicht auf das Portal.

Die wechselnde Adresse verwaltet allein die FRITZ!Box über MyFRITZ!. Ihr normales DynDNS reicht dafür nicht: Es meldet die IPv6-Adresse der FRITZ!Box, nicht die von Home Assistant.

### 1. KiraPortal vorbereiten

1. In Home Assistant **Einstellungen → System → Netzwerk** öffnen. Bei **IPv6** muss **Automatisch** stehen.
2. Links im Menü **KiraPortal** öffnen und nach unten zu **Einstellungen** gehen.
3. Bei **Port** `443` eintragen und **Speichern** drücken.
4. Oben den Schalter **Portal** einschalten. Darunter steht „Läuft ohne Zertifikat auf Port 443“. Das ist jetzt noch richtig so.

### 2. MyFRITZ! einschalten

1. Zu Hause im Browser `http://fritz.box` öffnen und anmelden.
2. Links **Internet → MyFRITZ!-Konto** anklicken.
3. Steht dort schon eine Adresse mit `myfritz.net`, weiter mit Teil 3. Sonst die E-Mail-Adresse eintragen, **Übernehmen** drücken und den Link in der E-Mail von MyFRITZ! bestätigen.

### 3. Zwei Freigaben in der FRITZ!Box

Gerät auswählen:

1. Links **Internet → Freigaben** anklicken, oben den Reiter **Portfreigaben**.
2. Unten **Gerät für Freigaben hinzufügen** drücken. Steht Home Assistant schon in der Liste, stattdessen dort auf den Stift drücken.
3. Bei **Gerät** Home Assistant auswählen, meist heißt es `homeassistant`. Die Felder für IP-Adresse und **IPv6 Interface-ID** füllen sich von selbst. Nichts daran ändern.
4. Diese beiden Häkchen **nicht** setzen: „Selbstständige Portfreigaben … erlauben“ und „Dieses Gerät komplett für den Internetzugriff über IPv6 freigeben (Exposed Host)“.

Erste Freigabe, für das Zertifikat:

5. **Neue Freigabe** drücken.
6. Oben **MyFRITZ!-Freigabe** auswählen, nicht „Portfreigabe“.
7. Bei **Anwendung** **HTTP-Server** auswählen. Port 80 gehört fest dazu.
8. **Verzeichnis** leer lassen. Gibt es ein Häkchen **Freigabe aktivieren**, muss es gesetzt sein.
9. **OK** drücken.

Zweite Freigabe, für das Portal:

10. Noch einmal **Neue Freigabe** drücken und **MyFRITZ!-Freigabe** auswählen.
11. Bei **Anwendung** **HTTPS-Server** auswählen. Port 443 gehört fest dazu.
12. Darunter steht die **MyFRITZ!-Adresse**, zum Beispiel `https://homeassistant.abc123.myfritz.net`. Den Teil ohne `https://` und ohne alles hinter `.net` kopieren, also `homeassistant.abc123.myfritz.net`. Der Name deines Geräts muss vorne stehen.
13. **OK** drücken.

Speichern:

14. Unten **Übernehmen** (oder **OK**) drücken. Fragt die FRITZ!Box nach einer Bestätigung, am Telefon oder per Taste bestätigen.
15. In der Liste stehen jetzt bei Home Assistant zwei Freigaben. Port 8123 darf nicht dabei sein.

### 4. Subdomain bei Strato

Die Hauptdomain selbst kann bei Strato nicht auf MyFRITZ! zeigen, deshalb eine Subdomain. Im Beispiel heißt sie `portal`.

Anlegen:

1. Im Strato Kunden-Login anmelden und **Domains** anklicken.
2. Bei der Domain auf das **Zahnrad** drücken.
3. **Webserver** anklicken, den Namen `portal` eintragen und unten rechts **Subdomain anlegen** drücken.

Auf die FRITZ!Box zeigen lassen:

4. Zurück zu **Domains → Domainverwaltung**.
5. Unter der Domain den Pfeil neben **Subdomains anzeigen** drücken und `portal` anklicken.
6. **DNS-Verwaltung** aufklappen.
7. Bei **CNAME-Record** auf **verwalten** drücken.
8. Die Adresse aus Teil 3, Schritt 12 eintragen: ohne `https://`, ohne `/`.
9. Das Häkchen beim Hinweistext setzen und die Einstellung speichern.

Für diese Subdomain darf kein anderer DNS-Eintrag und kein DynDNS eingerichtet sein. Bis der Eintrag überall gilt, können laut Strato bis zu 24 Stunden vergehen, oft geht es schneller.

### 5. Zertifikat holen

1. In Home Assistant **Einstellungen → Apps → App installieren** öffnen, nach `Let's Encrypt` suchen, anklicken und **Installieren** drücken.
2. Oben den Reiter **Konfiguration** öffnen.
3. Bei **Domains** `portal.deine-domain` eintragen und mit Enter bestätigen.
4. Bei **Email** die eigene E-Mail-Adresse eintragen.
5. **Private Key File** (`privkey.pem`), **Certificate File** (`fullchain.pem`) und **Challenge** (`http`) so lassen und **Speichern** drücken.
6. Im Reiter **Info** auf **Starten** drücken.
7. Nach etwa einer Minute den Reiter **Protokoll** öffnen. Steht dort „Successfully received certificate“, hat es geklappt. Die App beendet sich danach von selbst, das ist richtig.
8. **KiraPortal** öffnen, den Schalter **Portal** aus- und wieder einschalten. Jetzt steht dort „Läuft mit https auf Port 443“.

Meldet das Protokoll einen Fehler, gilt der Eintrag bei Strato meist noch nicht. Später noch einmal starten, aber nicht öfter als ein paar Mal pro Stunde, sonst sperrt Let's Encrypt für eine Weile.

### 6. Zertifikat automatisch erneuern

Das Zertifikat gilt 90 Tage.

1. **Einstellungen → Automationen & Szenen → Automation erstellen → Neue Automation erstellen**.
2. **Auslöser hinzufügen → Zeit**, `03:00` eintragen.
3. **Aktion hinzufügen**, nach **App starten** suchen und **Let's Encrypt** auswählen.
4. **Speichern**. KiraPortal übernimmt das neue Zertifikat von selbst.

### 7. Hauptdomain, wenn sie auch zum Portal führen soll

Wer nur `deine-domain` eintippt, landet damit auch im Portal. Das DynDNS der FRITZ!Box bleibt eingeschaltet, sie meldet aber über KiraPortal. Das hängt die Endung von Home Assistant an und gibt die Meldung an Strato weiter. Das Passwort bleibt in der FRITZ!Box.

Die FRITZ!Box selbst ist danach unter der Hauptdomain nicht mehr erreichbar, zum Beispiel für VPN. Dafür die MyFRITZ!-Adresse nehmen.

1. Home Assistant braucht eine gleichbleibende IPv6-Endung (EUI-64). In der App **Terminal**: `ha network update end0 --ipv6-method auto --ipv6-addr-gen-mode eui64 --ipv6-privacy disabled`. Danach in der FRITZ!Box bei der Freigabe die **IPv6 Interface-ID** prüfen.
2. In KiraPortal unter **Einstellungen** die **Adresse des Portals** eintragen, zum Beispiel `portal.deine-domain`.
3. In der FRITZ!Box **Internet → Freigaben → DynDNS**: Anbieter **Benutzerdefiniert**, Domainname, Benutzername und Kennwort wie bei Strato, und als Update-URL, mit der IP-Adresse von Home Assistant:
   `http://192.168.178.65:8123/api/kiraportal/dyndns?domain=<domain>&user=<username>&ip=<ipaddr>&prefix=<ip6lanprefix>&pass=<pass>`
4. In der App Let's Encrypt bei **Domains** zusätzlich die Hauptdomain eintragen und die App starten.

### 8. Testen

Am Handy das WLAN ausschalten und `https://portal.deine-domain` öffnen. Es erscheint die Anmeldung von KiraPortal.

### Andere Fälle

**Mit öffentlicher IPv4** gehen dieselben Schritte, nur meldet der Router die Adresse per DynDNS und leitet 80 und 443 weiter.

Steht ein Proxy wie Nginx davor, trage seine Adresse unter **Vertrauter Proxy** ein und leite 443 an den Proxy.

## Sicherheit

- Name, Passwort und Zwei-Faktor-Anmeldung prüft Home Assistant. Bei eigenen Benutzern prüft das Portal und speichert das Passwort nur als bcrypt-Hash. Nach einem neuen Passwort oder wenn du den Benutzer abschaltest, ist er auch im Portal abgemeldet.
- Nach 5 falschen Versuchen ist die Adresse 15 Minuten gesperrt. Jeder Fehlversuch steht im Protokoll.
- Eine Anmeldung gilt 30 Tage. **Überall abmelden** beendet sie sofort.
- Das Portal zeigt nur an und schaltet nichts. Ausnahmen sind die Bestandsliste, die Gesundheit, die Arbeitszeit, die Fernbedienungen und der Lichtvorhang.
- Andere Apps wie Terminal oder Datei-Editor lassen sich nicht öffnen.
- Die Kartenbilder lädt der Browser von openstreetmap.org.

## Produktdatenbank (Strichcodes)

Scannt ein Verwalter in der Bestandsliste ein Produkt, das Grocy noch nicht kennt, trägt KiraPortal es von selbst ein: Name, Gruppe, Lagerort, Einheit und Strichcode. Danach geht es weiter wie bei jedem anderen Produkt, je nach gewählter Art also zum Beispiel gleich in den Vorrat.

- **Woher:** zuerst aus der Tabelle `produkte` in der App **MariaDB**, sonst aus dem Internet von Open Food Facts, bei Büchern (ISBN) von Open Library. Was im Internet gefunden wurde, kommt in die Tabelle dazu (`quelle` = `internet`). Steht es nirgends, fragt die Seite wie bisher.
- **Was drin ist:** Lebensmittel, Drogerie und Tierfutter aus aller Welt, dazu Elektronik, Haushalt, Werkzeug und deutsche Bücher, mit Name und Marke, bei Lebensmitteln auch Menge, Gruppe und Kategorien. Von den Marktplätzen fehlt, was nach erfundenen Strichcodes aussieht. Viele Namen außerhalb der Lebensmittel sind französisch, denn die Quelle ist es auch. Eine freie Liste mit wirklich allen Strichcodes der Welt gibt es nicht.
- **Platz:** Die Tabelle belegt ein bis zwei Gigabyte auf der Festplatte und steckt auch in jeder Sicherung, die MariaDB enthält.
- **Ansehen:** mit der App **phpMyAdmin**, Datenbank `produktdatenbank`, Tabelle `produkte`. Stand und Anzahl stehen im Kommentar der Tabelle.
- **Einrichten:** In der App MariaDB unter **Konfiguration** bei `databases` den Eintrag `produktdatenbank` anlegen und bei `rights` einem vorhandenen Benutzer geben (`database: produktdatenbank`, `username: …`), dann die App neu starten. Ohne diesen Eintrag landet die Tabelle in der Datenbank `homeassistant`. KiraPortal nimmt den Zugang aus der Konfiguration der App MariaDB und lädt die Liste zwei Minuten nach dem Start, danach täglich, falls es eine neue gibt (GitHub baut sie am 1. jedes Monats). Das Einspielen läuft im Hintergrund und kann eine Stunde dauern. Eigene Änderungen an Zeilen aus der Liste überschreibt die nächste.
- **Eintragen:** Heißt ein Produkt in Grocy schon so, kommt nur der Strichcode dazu. Gibt es eine zweite Größe, steht die Menge im Namen. Gefrorenes kommt ins Gefrierfach, Gekühltes in den Kühlschrank, alles andere dorthin, wo die Gruppe sonst liegt. Ändern geht unter **Mehr → Stammdaten**.

Die Daten stammen von [Open Food Facts](https://world.openfoodfacts.org), Open Beauty Facts, Open Products Facts, Open Pet Food Facts und [Nudger/open4goods](https://nudger.fr) und stehen unter der [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

## Updates ohne Neustart

Ein Update in HACS genügt. KiraPortal sieht alle 15 Sekunden nach, ob eine neue Version auf der Platte liegt, und lädt sich dann selbst neu. Das Portal ist dabei ein paar Sekunden weg, Anmeldungen bleiben. Läuft gerade ein Ablauf, wird ein Bild gesendet oder die Produktliste eingespielt, wartet es das Ende ab. Startet die neue Version nicht, läuft die alte weiter und Home Assistant zeigt eine Meldung. Offene Portal-Seiten laden sich beim nächsten Seitenwechsel neu, der Menüpunkt **KiraPortal** bietet dafür einen Knopf an.

Einen Neustart von Home Assistant braucht es nur noch, wenn sich `__init__.py`, `config_flow.py`, `todo.py` oder im Manifest mehr als die Versionsnummer ändert, zum Beispiel bei einer zusätzlichen Python-Bibliothek oder einer neuen Art von Entität. Das steht dann im Menüpunkt **KiraPortal**. Alles andere gehört deshalb nicht in diese Dateien. Neue Texte und Dienstbeschreibungen (`translations`, `services.yaml`) zeigt Home Assistant erst nach dem nächsten Neustart.

## Changelog

### 0.49.0

- **Frühere Medikationspläne:** Auf der Seite Medikationsplan lässt sich jeder frühere Plan ansehen, speichern und senden. Alle Änderungen eines Tages stehen gemeinsam in einem neuen Plan und sind gegenüber dem Plan davor markiert. Frühere Pläne sind deutlich als nicht mehr gültig gekennzeichnet. Braucht Gesundheit+ ab 3.5.0, vorher sieht die Seite aus wie bisher

### 0.48.1

- **Einzelne Einnahme absetzen:** Unter „Absetzen“ lässt sich wählen, was wegfällt, zum Beispiel nur „Abends 20:00“. Der Rest läuft unverändert weiter. Für später geplant, fragt Gesundheit+ am Stichtag nach
- **Behoben:** Der Schalter „Erinnerungen“ konnte nach dem Ausschalten eine frühere Dosis wieder einschalten. Er gehört jetzt immer zur zuletzt geltenden Dosis
- Wird eine laufende Dosis über „Ändern“ abgesetzt oder pausiert, bleibt ihr Eintrag im Dosisverlauf stehen

### 0.48.0

- **Arbeitszeit, Heiligabend und Silvester:** zählen normal, halb, gar nicht oder mit einem eigenen Prozentwert. Auf Wunsch arbeitet man einen der beiden Tage ganz und hat den anderen frei, wählbar für jedes Jahr. Soll, Urlaub und Vorschläge rechnen damit
- **Arbeitgeber wechseln:** Arbeitszeit, Urlaub, Feiertage, Kernzeit, Überstunden und Angaben gelten jetzt je Arbeitgeber. Alte Zeiten bleiben, wie sie waren. Im Jahr des Wechsels wird der Urlaub anteilig gerechnet
- **Arbeitszeit und Kalender:** Genehmigter Urlaub landet automatisch im gewählten Kalender. „Krank“, „Urlaub“ und Ähnliches aus dem Kalender zählen in der Arbeitszeit mit

### 0.47.0

- **Events neu aufgebaut:** Die Liste schaltet nichts mehr. Antippen öffnet ein Event, geändert wird immer nur ein Teil davon, und erst **Speichern** gilt. Verwerfen, Ausschalten eines laufenden Events und der Zeitplan-Schalter fragen nach
- **Neues Event** führt in fünf Schritten durch Name mit Symbol, Tag, Uhrzeit, Inhalte und Gruß. Angelegt wird es erst am Ende
- **Event löschen** mit Nachfrage und **Rückgängig**. Gelöschte Festtage lassen sich auch später wiederherstellen
- Die Zurück-Taste am Handy geht einen Schritt zurück und verliert keine Eingaben mehr
- Neue Karte `custom:kiraportal-events`: dieselbe Seite im Dashboard von Home Assistant

### 0.46.0

- **Arbeitszeit, neuer Reiter „Urlaub“:** Urlaub und Überstundenabbau planen und bestätigen, was eingereicht, genehmigt oder abgelehnt ist. Dazu Urlaubskonto mit Resturlaub und ein Jahreskalender
- **Vorschläge:** wo wenige Urlaubstage oder Überstunden rund um Feiertage am meisten freie Zeit ergeben
- **Einstellungen:** Urlaubstage im Jahr, Abweichung für ein Jahr, Resturlaub und wann er verfällt, Heiligabend und Silvester, Frist zum Einreichen

### 0.45.0

- **Arbeitszeit, Feierabend:** beim Stempeln steht, wann man frühestens gehen kann und spätestens gehen muss, mit Soll, Kernarbeitszeit, Pflichtpause, Wiedereingliederung und erlaubter Arbeitszeit. Dazu, bis wann die Pause kommen muss
- **Zwei Bundesländer:** Feiertage am Ort der Arbeit sind arbeitsfrei, die aus dem zweiten Bundesland werden nur angezeigt. Beides steht klar beim Stempeln und im neuen Monatskalender
- **Wiedereingliederung:** je Stufe auch Höchststunden in der Woche, zum Beispiel 2 Stunden am Tag und höchstens 10 in der Woche

### 0.44.0

- **15 eigene Bilder für Geburtstage** unter Eigene Bilder, alle bewegt: zum Beispiel Torte, Geschenk, Luftballons, Blumenstrauß und Krone, dazu sechs für den Hund, der Geburtstag hat

### 0.43.0

- **16 eigene Bilder für Neujahr** unter Eigene Bilder, alle bewegt: zum Beispiel Sonnenaufgang mit Jahreszahl, Kalenderblatt, Schornsteinfeger, Hufeisen, Marienkäfer, Sektkorken, Wunderkerzen und Luftballons. Auch sie bekommen jedes Jahr die richtige Zahl

### 0.42.0

- **Kernarbeitszeit:** Zeitraum und Tage, an denen man da sein muss. Fehlt etwas davon, steht es beim Stempeln und am Tag
- **Erlaubte Arbeitszeit:** frühester Anfang, spätestes Ende und Höchstdauer am Tag mit Hinweisen. Auf Wunsch zählt Zeit davor und danach nicht mit

### 0.41.0

- **Arbeitszeit in Home Assistant:** neue Karte `custom:kiraportal-arbeitszeit` mit Stempeln, Zeiten, Stundenzettel und Einstellungen. Portal und Karte zeigen dieselben Zeiten

### 0.40.0

- **Arbeitszeit:** neue Seite zum Ein- und Ausstempeln mit Pause, Rest für heute und die Woche, Feierabend und Überstunden
- **Stundenzettel:** Zeiten ansehen, berichtigen und nachtragen, als PDF ansehen, speichern und senden oder als CSV für Excel
- **Einstellungen:** Stunden pro Woche oder pro Tag, stufenweise Wiedereingliederung, Arbeitgeber, Urlaub, Feiertage und Pflichtpause
- Zum Benutzen unter **Seiten** einschalten und beim Benutzer freigeben

### 0.39.1

- **App bleibt nicht mehr beim Startbild stehen:** Antwortet die Verbindung nicht, steht nach wenigen Sekunden da, was los ist und was hilft. Das Portal versucht es von selbst weiter. Die Oberfläche liegt dafür am Gerät bereit, Daten werden nicht gespeichert
- Bei gestörter Verbindung erscheint nicht mehr die Anmeldung

### 0.39.0

- **Events ansehen:** Ein Inhalt lässt sich antippen und zeigt sich groß und bewegt. **Ansehen** spielt das ganze Event der Reihe nach ab, an Silvester mit Uhrzeiten, Countdown, Feuerwerk und den Bildern nach Mitternacht. Herausnehmen geht jetzt nur noch über das ✕
- **13 eigene Bilder für Silvester** unter Eigene Bilder, zum Beispiel Guten Rutsch, Sektgläser, Glücksschwein und die neue Jahreszahl. Sie bekommen jedes Jahr von selbst die richtige Zahl

### 0.38.2

- Die Hauptdomain leitet nicht mehr um, das Portal öffnet sich immer direkt dort. So hängt sie nicht mehr an einer zweiten Adresse. Angemeldet bleibt man je Adresse

### 0.38.1

- Behoben: Die Hauptdomain leitete auch dann auf die Adresse des Portals um, wenn diese im Internet noch auf eine alte IPv6-Adresse zeigte. Jetzt öffnet sich das Portal dann direkt auf der Hauptdomain
- KiraPortal prüft alle 5 Minuten, ob beide Adressen im Internet auf dieses Gerät zeigen, und meldet Abweichungen im Protokoll. Gefragt wird der öffentliche DNS-Dienst von Google

### 0.38.0

- **Blutzucker** steht überall in mg/dL und mmol/L: letzter Wert, Durchschnitt, Verlauf und Messungen vom Gerät. Vorne steht die Einheit deines Sensors
- Umgerechnet wird jetzt genau wie in Home Assistant (18,0156 statt 18)

### 0.37.3

- Einkaufszettel: Was in Grocy gelöscht wird, taucht dort nicht mehr für ein paar Sekunden wieder auf

### 0.37.2

- **Einkaufszettel und Google Tasks** gleichen sich in Sekunden statt Minuten ab, auch neue und gelöschte Listen
- Behoben: Wer in Google einen Eintrag löscht und gleich wieder einträgt, verliert ihn nicht mehr

### 0.37.1

- Listen aus Google Tasks heißen in Home Assistant genau wie in Google, auch mit großen Buchstaben. Selbst vergebene Namen bleiben

### 0.37.0

- **Google Tasks**: Neue, umbenannte und gelöschte Listen kommen nach etwa zwei Minuten von selbst in Home Assistant an
- Unter **Seiten** lässt sich einstellen, welche Listen auf der To-do-Seite von Home Assistant zu sehen sind

### 0.36.1

- Bestandsliste: Lange Produktnamen schieben am Handy keine Fenster und Meldungen mehr über den Rand

### 0.36.0

- **Events** nehmen bis zu 100 Inhalte statt 20 auf, wenn es in Home Assistant die Helfer `input_text.lichtvorhang_ev_<id>_2` bis `_4` gibt. Alle Treffer einer Suche lassen sich auf einmal hinzufügen, der Wechsel geht auch alle 5 Minuten
- **Suche** nach Designs geht überall auch über Gruppe und Schlagwörter, jetzt auch in Abläufen. Passt nichts genau, zählen auch Wörter mit einem Tippfehler
- Lange Namen ragen am Handy nicht mehr über den Rand, zweistellige Zahlen bei „Letzte 7 Tage“ nicht mehr aus ihrem Kästchen

### 0.35.0

- **Blutzucker und Blutwerte** stehen jetzt bei den Messwerten, auch ohne Messgerät und ohne Werte. Eintragen geht von Hand. Der Reiter Blutwerte entfällt
- **Medikationsplan** ist ein eigener Reiter

### 0.34.1

- **Behoben:** Ein Ablauf am Lichtvorhang konnte abbrechen, wenn direkt davor ein anderer gestoppt wurde

### 0.34.0

- **Medikationsplan** steht jetzt ganz oben im Reiter Medikamente statt unter der langen Liste, der Plan selbst klappt auf
- Nach einem Update lädt sich die Gesundheit auch beim Wechsel des Reiters neu

### 0.33.0

- **Scannen mit Ton:** ein heller Piep, wenn gelesen wurde, zwei tiefe Töne, wenn der Strichcode unbekannt ist oder etwas nicht geklappt hat. Abschaltbar mit **Ton beim Scannen**
- **Kamerabild:** Suchrahmen, danach grüner Haken mit Produktname und Menge oder ein rotes Zeichen. Beim Handscanner und beim Scanner der App erscheint die Meldung im Fenster

### 0.32.0

- **Wirkstoff und Handelsname** überall in der Gesundheit: bei den Tabletten von heute, bei Bedarf, in der Medikamentenliste, bei Fragen und beim Ändern der Dosis
- Beides lässt sich direkt beim Medikament eintragen

### 0.31.0

- **Medikamente** in der Gesundheit (ab Gesundheit+ 3.2.0): neuer Reiter mit einer kompakten Zeile je Medikament
- Absetzen, Pause, wieder einnehmen und Dosis ändern über ein gemeinsames Fenster, sofort oder ab einem späteren Tag, mit Vorschau, Dosisverlauf und Rückgängig
- **Medikationsplan** als PDF speichern, drucken oder senden, mit Angaben wie Handelsname, Stärke und Grund
- Eine gerade bestätigte Tablette lässt sich zurücknehmen

### 0.30.0

- **Blutwerte** in der Gesundheit (ab Gesundheit+ 3.1.0): eigener Reiter mit Blutzucker, Keton, Harnsäure, Cholesterin, Hämoglobin und Hämatokrit, Verlauf mit Durchschnitt, niedrigstem und höchstem Wert, Übersicht unter Heute
- Messungen des Blutmessgeräts ansehen und einzeln löschen, Gerät von Hand auslesen

### 0.29.0

- **Events** können außer Designs auch eigene Bilder, große Szenen, Abläufe und Farben zeigen, gemischt und in deiner Reihenfolge. Silvester lässt sich vor dem Countdown ebenso füllen, dort ohne Abläufe
- Dienste `kiraportal.ablauf_starten` und `kiraportal.ablauf_stoppen`, Ereignis `kiraportal_ablauf_beendet`

### 0.28.0

- **Scannen verständlicher:** erst wählen, was du tun möchtest, mit Zeichen und Erklärung, dann scannen. Darüber steht immer, was ein Scan bewirkt

### 0.27.2

- Der Hinweis „Neustart erforderlich“ verschwindet nach einem Update auch mit dem neuen HACS von selbst

### 0.27.0

- **Reiter:** Gesundheit und Lichtvorhang sind in Reiter aufgeteilt, die Unterseiten des Lichtvorhangs sind jetzt dort
- **Eigene Anordnung:** Mit dem Stift oben Bereiche verschieben, ausblenden, breiter machen und auf andere oder eigene Reiter legen, je Benutzer und mit Zurücksetzen

### 0.26.0

- **Updates ohne Neustart:** Neue Versionen übernimmt KiraPortal im laufenden Betrieb, der Hinweis von HACS auf einen Neustart verschwindet von selbst. Für dieses eine Update ist noch ein Neustart nötig

### 0.25.0

- Neue Seite **Gesundheit** aus Gesundheit+: Tabletten heute, Medikamente bei Bedarf, Messwerte mit Verlauf und Schmerz-Tagebuch. Jeder sieht nur seine eigene Person

### 0.24.3

- **Einkauf einscannen:** alles hintereinander scannen, die Kamera bleibt dabei an, mit Liste zum Berichtigen
- **Inventur:** zählen, prüfen und den Bestand auf einmal übernehmen
- Die Produkte liegen in einer eigenen Datenbank `produktdatenbank`, wenn es sie in MariaDB gibt
- **Viel mehr Produkte:** Lebensmittel weltweit, dazu Elektronik, Haushalt, Werkzeug und Bücher. Unbekannte Bücher schlägt der Scanner bei Open Library nach

### 0.24.2

- Benutzer zusammenfassen: Auch ausgeblendete Benutzer stehen zur Auswahl

### 0.24.1

- Verwaltung: Die Benutzerliste war leer, wenn es in Home Assistant eine Person ohne Benutzer gibt

### 0.24.0

- **Produktdatenbank:** Unbekannte Produkte trägt der Scanner in der Bestandsliste von selbst ein, mit Name, Gruppe, Lagerort und Strichcode. Die Daten liegen in MariaDB und sind in phpMyAdmin zu sehen

### 0.23.0

- Zwei Benutzer zu einem Login zusammenfassen: der andere Name wird zum Alias, die Freigaben gelten zusammen. Lässt sich wieder trennen

### 0.22.0

- Lichtvorhang: neue Seite **Events** zum Schalten und Einstellen der Festtage
- Lichtvorhang: Zeitplan ansehen, ändern und ein- oder ausschalten
- Lichtvorhang: Lieblinge und passende Designs zur Jahreszeit stehen gleich auf der Seite
- Lichtvorhang: „Bild nochmal senden“, falls der Vorhang etwas anderes zeigt

### 0.21.1

- `input_boolean.lichtvorhang_ablauf_laeuft` zeigt anderen Automationen, dass gerade ein Ablauf läuft

### 0.21.0

- Abläufe mit Startzeit: „Zeitplan ignorieren“ ja oder nein
- Vor jedem Start wird geprüft, ob der Lichtvorhang wirklich an ist

### 0.20.1

- Neues Logo: Haus mit leuchtender Tür im Ring, passend zu ThinkKira und Jarvis
- Das Portal hat auf dem Startbildschirm des Handys ein eigenes dunkles Symbol und öffnet sich wie eine App

### 0.20.0

- Die Liste „Einkaufszettel“ in Google Tasks und die Einkaufsliste in Grocy bleiben in beide Richtungen gleich

### 0.19.1

- Text Wort für Wort steht 3 Sekunden je Bild und lässt sich so besser lesen
- Mehr Zeit für einen langsamen Verbindungsaufbau beim Countdown

### 0.19.0

- Der **Countdown** zählt die letzten 60 Sekunden live nach der Uhr, zur Null kommen Jahreszahl und Feuerwerk
- Einzelne Bilder stehen ruhig, statt zu blinken
- Animationen haben höchstens 5 Bilder, mehr bleiben auf dem Vorhang dunkel. Ältere Bilder mit mehr werden beim Senden gekürzt
- Eine Animation nach einer anderen beginnt jetzt von vorn
- Längere Texte kommen Wort für Wort, eine Laufschrift schafft der Vorhang nicht

### 0.18.3

- Lichtvorhang: Die fertigen Szenen von Govee heißen jetzt **Szenen ohne Vorschau**, stehen hinter den Designs und zeigen keine Symbolbilder mehr, die nicht zum Vorhang passten

### 0.18.2

- Neue Gruppen für die Fan-Designs: Weitere Feste, Kunst, Städte & Sehenswürdigkeiten, Fahrzeuge, Essen & Trinken. Weitere Gruppen kommen ohne Neustart aus `/config/govee/designs/arten.json` (`{"kennung": "Titel"}`)

### 0.18.1

- Die Aufgabenliste `todo.einkaufsliste` und Grocy für reine Portal-Konten gehen auch mit dem neuen Supervisor, der jede Anmeldung einem Benutzer zuordnen will

### 0.18.0

- Neue Seite **Fernbedienungen** für Fernseher von Samsung und LG, mit Vollbild

### 0.17.0

- Die Einkaufsliste gibt es auch als Aufgabenliste `todo.einkaufsliste` in Home Assistant. Es ist dieselbe Liste wie in Grocy

### 0.16.0

- Bestandsliste mit den Funktionen von Grocy: **Scannen** (Handscanner, Bluetooth-Scanner, Kamera), zählen, umlagern, einzelne Packungen, Verlauf, mehrere Einkaufslisten, **Rezepte**, **Speiseplan** und **Stammdaten**
- Unbekannte Strichcodes ordnen Verwalter gleich beim Scannen zu oder legen das Produkt neu an
- Eigenes Symbol in der Seitenleiste
- Bei Fan-Designs durchsucht die Suche auch die mitgelieferten Suchwörter

### 0.15.0

- Die **Suche** beim Lichtvorhang findet Fan-Designs, große Szenen und eigene Bilder zusammen und versteht deutsche Wörter für englische Titel. Sie steht auch oben auf der Seite Lichtvorhang
- Karte `custom:kiraportal-designs` mit `nur_suche: true`: nur das Suchfeld, Treffer erscheinen beim Tippen

### 0.14.0

- Neuer Dienst `kiraportal.vorhang_senden`: schickt ein Fan-Design oder eigenes Bild **per Bluetooth** an den Lichtvorhang und meldet erst Erfolg, wenn er den Start bestätigt hat
- Klappt das Senden nicht, steht im Portal und auf den Karten der Grund

### 0.13.0

- **Abläufe** für den Lichtvorhang: Countdown, Feuerwerk, Jahreszahl, Uhrzeit, Wetter, eigene Bilder und mehr nacheinander, mit Vorschau, Vorlagen und Zeitplan. Im Portal und als Karte `custom:kiraportal-ablaeufe`

### 0.12.0

- Die Bestandsliste gibt es auch in Home Assistant, als Karte `custom:kiraportal-bestand`
- Die Karten haben mit `rand: true` Abstand zum Rand, für Ansichten mit nur einer Karte

### 0.11.0

- Bestandsliste: eigene Seite im Stil des Portals mit Vorrat und Einkaufsliste, Suche, Filtern, schnellem Buchen und Rückgängig. Das vollständige Grocy bleibt erreichbar
- Startseite: zeigt, was bald aufgebraucht werden soll und wie viel auf der Einkaufsliste steht

### 0.10.0

- **Fan-Designs** für den Lichtvorhang: echte Vorschaubilder, Suche, Kategorien und Herzen, im Portal und als Karte `custom:kiraportal-designs`
- Die Vorschau auf der Seite Lichtvorhang zeigt bei Fan-Designs und eigenen Bildern die echten Punkte

### 0.9.0

- **Designer** für den Lichtvorhang: eigene Bilder und Animationen auf 40 x 26 Punkten malen, mit Formen, Text, Laufschrift, Zeichen, Fotos und Effekten
- Der Designer steht im Portal beim Lichtvorhang und als Karte `custom:kiraportal-designer` für das Dashboard bereit. Beide teilen sich die gespeicherten Bilder

### 0.8.1

- Lichtvorhang: Szenen als ein großes Bild über beide Vorhänge, nach Themen sortiert, mit passender Vorschau
- Lieblingsszenen mit dem Herz merken. Sie gelten auch im Dashboard

### 0.8.0

- Neue Seite **Lichtvorhang**: an/aus, Helligkeit, Farben und Szenen für alle Vorhänge zusammen, mit Vorschau der laufenden Szene

### 0.7.5

- Benutzer ohne Zugang zum Portal lassen sich mit **Ausblenden** aus der Liste nehmen

### 0.7.4

- Seite Autos und Traccar entfernt

### 0.7.3

- Bestandsliste: Grocy lädt wieder, auch mit Home Assistant 2026.12
- Live-Seiten: weitere Links für Geräte erstellen und einzeln löschen
- Karten: Weg ein- und ausblenden, Standort über Google Maps, WhatsApp oder E-Mail teilen
- Autos: klarer Hinweis, wenn Traccar noch nicht mit Home Assistant verbunden ist

### 0.7.2

- Benutzer mit „Nur lokaler Zugriff“, abgeschaltete Benutzer und Personen ohne Anmeldung sind in der Liste ausgeblendet. **Ausgeblendete anzeigen** holt sie zurück
- Benutzer mit „Nur lokaler Zugriff“ kommen nicht mehr ins Portal

### 0.7.1

- Benutzerliste: Unter dem Namen steht der Benutzername für die Anmeldung, dazu die Aliasnamen

### 0.7.0

- Eigene Seiten aus Bausteinen: Text, Bild, Link, Werte, Karte und Kamera

### 0.6.0

- Eigene Benutzer nur fürs Portal, ohne Zugang zu Home Assistant
- Knopf „Seite aufrufen“ oben in der Verwaltung
- Einstellungen in drei Karten aufgeteilt, jede speichert für sich

### 0.5.0

- Verwaltung mit Reitern und einer Übersicht: Adresse, Zertifikat, DynDNS und die letzten Anmeldungen
- Eigene Live-Seiten für ThinkKira-Geräte mit Webhook-Adresse und Weg der letzten 24 Stunden
- Aliasnamen für die Anmeldung
- Schalter schlanker, in Türkis mit Haken, dazu Symbol und Beschreibung je Seite
- Reihenfolge der Seiten und eine Nachricht an alle
- Die Hauptdomain führt auch zum Portal, das DynDNS der FRITZ!Box bleibt an
- Behoben: Auf den Karten fehlten die Punkte der Geräte

### 0.4.1

- Schalter zeigen deutlich, was an und aus ist: grün mit „An“, grau mit „Aus“, in jedem Design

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
