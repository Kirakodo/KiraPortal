"""Bilder und Animationen per Bluetooth auf einen Govee-Lichtvorhang (40x26 Punkte) uebertragen.

Je Teil wird die Quittung des Vorhangs abgewartet, erst danach folgt der naechste Teil und zuletzt
der Startbefehl. Nur Standardbibliothek; `client` ist ein verbundener BleakClient.
"""
import asyncio
import base64
import struct
import time
import zlib

SCHREIBEN = "00010203-0405-0607-0809-0a0b0c0d2b11"
MELDUNGEN = "00010203-0405-0607-0809-0a0b0c0d2b10"
BREITE, HOEHE = 40, 26
MAX_BILDER = 5       # am Vorhang gemessen: 11 bleiben trotz Quittung dunkel
PAKETE_JE_TEIL = 97
ABSTAND = 0.005      # Sekunden zwischen zwei Paketen
QUITTUNG = 1.5       # Sekunden Wartezeit auf eine Quittung
VERSUCHE = 4         # einmal senden, bis zu dreimal wiederholen
NACHZUEGLER = 0.4    # Quittungen tragen keine Teilnummer: nach Wiederholungen verspaetete verwerfen
HERZSCHLAG = 2.0
ZEIT_DATEN, ZEIT_START = 12.0, 3.0  # Hoechstdauer, zusammen 15 s


class GoveeFehler(Exception):
    """Uebertragung fehlgeschlagen, Meldung fuer den Nutzer."""


def _paket(kopf):
    b = bytes(kopf).ljust(19, b"\0")
    x = 0
    for k in b:
        x ^= k
    return b + bytes([x])


START = _paket(b"\x33\x05\x0a\xff")
LEBENSZEICHEN = _paket(b"\xaa")


def _png(rgb):
    """RGB-Bytes -> PNG. Das 4-KB-Fenster (12) ist noetig, mit 32 KB bleibt der Vorhang dunkel."""
    aus, oben, zeile = b"", bytes(BREITE * 3), BREITE * 3
    for i in range(0, len(rgb), zeile):
        z = rgb[i:i + zeile]
        links, eck, paeth = bytes(3) + z[:-3], bytes(3) + oben[:-3], []
        for a, b, c in zip(links, oben, eck, strict=False):
            pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
            paeth.append(a if pa <= pb and pa <= pc else b if pb <= pc else c)
        arten = [z] + [bytes((x - v) & 255 for x, v in zip(z, w, strict=False)) for w in
                       (links, oben, [(a + b) // 2 for a, b in zip(links, oben, strict=False)], paeth)]
        nr = min(range(5), key=lambda k: sum(min(v, 256 - v) for v in arten[k]))
        aus, oben = aus + bytes([nr]) + arten[nr], z

    def block(typ, inhalt):
        return struct.pack(">I", len(inhalt)) + typ + inhalt + struct.pack(">I", zlib.crc32(typ + inhalt))
    p = zlib.compressobj(6, zlib.DEFLATED, 12, 8, zlib.Z_FILTERED)
    return (b"\x89PNG\r\n\x1a\n" + block(b"IHDR", struct.pack(">IIBBBBB", BREITE, HOEHE, 8, 2, 0, 0, 0))
            + block(b"sRGB", b"\0") + block(b"sBIT", b"\5\6\5")
            + block(b"IDAT", p.compress(aus) + p.flush()) + block(b"IEND", b""))


def _zahl(wert, von, bis, was):
    if type(wert) is not int or not von <= wert <= bis:
        raise ValueError(f"{was} muss zwischen {von} und {bis} liegen")
    return wert


def _block(b, nr, anzahl):
    """Ein Bild oder Text -> Datenblock ohne Laengenangabe davor."""
    if "roh" in b:  # Laufschrift
        roh = base64.b64decode(b["roh"], validate=True)
        if len(roh) < 16 or roh[0] != 2 or roh[2] + 16 != len(roh):
            raise ValueError("Text ist beschaedigt")
        return roh
    if "rgb" in b:  # Entwurf
        rgb = base64.b64decode(b["rgb"], validate=True)
        if len(rgb) != BREITE * HOEHE * 3:
            raise ValueError("falsche Bildgroesse")
        ms = _zahl(b.get("ms", 250), 100, 5000, "Dauer")
        png, param, dauer = _png(rgb), bytes([0, 0, 100, nr]), ms
        if anzahl == 1:
            dauer = 65535  # ruhig, kuerzere Zeiten blinken
    else:  # Katalog
        png, param = base64.b64decode(b["png"], validate=True), bytes.fromhex(b["param"])
        dauer = _zahl(b["dauer"], 0, 65535, "Dauer")
        if len(param) != 3:
            raise ValueError("Parameter sind beschaedigt")
        param = bytes([_zahl(b.get("art", 0), 0, 255, "Art")]) + param
        if png:  # leere Ebenen sind erlaubt
            pos = png.find(b"IDAT")
            if (png[:8] != b"\x89PNG\r\n\x1a\n" or png[16:24] != struct.pack(">II", BREITE, HOEHE)
                    or pos < 0 or png[pos + 4:pos + 5] != b"\x48" or png[-8:-4] != b"IEND"):
                raise ValueError("PNG passt nicht")
    return struct.pack("<BH", 0, len(png)) + png + param + struct.pack("<H", dauer)


def pakete(daten, zeit_ms=None):
    """Katalogdatei oder Entwurf (dict) -> Liste der Teile, je Teil eine Liste von 20-Byte-Paketen."""
    try:
        bilder = daten["bilder"]
        if not isinstance(bilder, list) or not 1 <= len(bilder) <= MAX_BILDER:
            raise ValueError("Anzahl der Bilder")
        kopf = bytes.fromhex(daten.get("kopf", "01010164"))
        if len(kopf) != 4:
            raise ValueError("Kopf ist beschaedigt")
        strom = kopf + bytes([_zahl(daten.get("modus", 1), 0, 1, "Modus"), len(bilder)])
        for nr, b in enumerate(bilder, 1):
            block = _block(b, nr, len(bilder))
            strom += struct.pack("<H", len(block)) + block
    except (KeyError, TypeError, AttributeError, ValueError, struct.error) as e:
        raise ValueError(f"Design ist unbrauchbar: {e}") from e
    zeit = int(time.time() * 1000 if zeit_ms is None else zeit_ms).to_bytes(6, "little")
    je_teil = 4 + (PAKETE_JE_TEIL - 1) * 17
    stuecke = [strom[i:i + je_teil] for i in range(0, len(strom), je_teil)]
    if len(stuecke) > 255:
        raise ValueError("Design ist zu gross")
    teile = []
    for nr, s in enumerate(stuecke, 1):
        rest = [s[i:i + 17] for i in range(4, len(s), 17)] or [b""]
        teile.append([_paket(bytes([0xA3, 0, 2, len(rest) + 1, 0x5B, len(stuecke), nr]) + zeit
                             + bytes([zeit[5], zeit[1]]) + s[:4].ljust(4, b"\0"))]
                     + [_paket(bytes([0xA3, 0xFF if i == len(rest) else i]) + r) for i, r in enumerate(rest, 1)])
    return teile


def standbild(daten):
    """Das erste Bild einer Animation als Einzelbild, ohne Bild ein dunkles."""
    b = next((b for b in daten["bilder"] if b.get("rgb") or b.get("png")), None)
    if b is None:
        b = {"rgb": base64.b64encode(bytes(BREITE * HOEHE * 3)).decode()}
    elif "png" in b:
        b = {"png": b["png"], "param": "006401", "art": 0, "dauer": 65535}
    return {"bilder": [b]}


async def sende(client, pakete, start=None):
    """Alle Teile uebertragen und starten, wahlweise erst zur Unixzeit `start`.

    Kehrt erst zurueck, wenn der Vorhang den Start bestaetigt hat, sonst GoveeFehler.
    """
    post = asyncio.Queue()

    async def schreibe(p):
        await client.write_gatt_char(SCHREIBEN, p, response=False)

    async def quittung(kopf):
        """True, wenn rechtzeitig eine Quittung mit Status 0 kommt."""
        try:
            async with asyncio.timeout(QUITTUNG):
                while True:
                    m = await post.get()
                    if m[:2] == kopf:
                        return m[2] == 0
        except TimeoutError:
            return False

    async def bestaetigt(teil, kopf):
        for versuch in range(VERSUCHE):
            while not post.empty():
                post.get_nowait()
            for p in teil:
                await schreibe(p)
                await asyncio.sleep(ABSTAND)
            if await quittung(kopf):
                if versuch:
                    await asyncio.sleep(NACHZUEGLER)
                return True
        return False

    was = "Bluetooth-Verbindung abgebrochen"
    try:
        await client.start_notify(MELDUNGEN, lambda _, d: post.put_nowait(bytes(d)))
        try:
            was = "Uebertragung nicht rechtzeitig fertig, nichts gestartet"
            async with asyncio.timeout(ZEIT_DATEN):
                for nr, teil in enumerate(pakete, 1):
                    if not await bestaetigt(teil, b"\xa3\x5b"):
                        raise GoveeFehler(f"Teil {nr} von {len(pakete)} nicht bestaetigt, nichts gestartet")
            schlag = time.monotonic() + HERZSCHLAG
            while start and (rest := start - time.time()) > 0:
                if time.monotonic() >= schlag and rest > 0.3:
                    await schreibe(LEBENSZEICHEN)
                    schlag += HERZSCHLAG
                await asyncio.sleep(min(rest, 0.2))
            was = "Start nicht bestaetigt"
            async with asyncio.timeout(ZEIT_START):
                if not await bestaetigt([START], b"\x33\x05"):
                    raise GoveeFehler(was)
        finally:
            try:
                await client.stop_notify(MELDUNGEN)
            except Exception:  # noqa: BLE001 - Verbindung schon weg
                pass
    except GoveeFehler:
        raise
    except TimeoutError as e:
        raise GoveeFehler(was) from e
    except Exception as e:  # noqa: BLE001 - bleak meldet je nach System Verschiedenes
        raise GoveeFehler(f"Bluetooth-Verbindung abgebrochen ({type(e).__name__})") from e
