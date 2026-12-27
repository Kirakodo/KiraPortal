"""Produktdatenbank: Name, Marke und Gruppe zu Strichcodes (EAN), in der App MariaDB und damit in phpMyAdmin zu sehen.

Die Liste baut GitHub jeden Monat aus freien Daten (.github/produkte). Was nicht darin steht, wird bei Open Food Facts nachgeschlagen
und dazugeschrieben. Fehlt MariaDB, geht nur das Nachschlagen im Internet.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from contextlib import closing
from datetime import datetime, timedelta
from functools import partial
import gzip
import hashlib
import logging
import tempfile
import threading
from typing import IO, Any

import aiohttp
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later, async_track_time_interval

from .ha_apps import HaApps
from .warenkunde import LAENGE, SPALTEN, ean, produkt

_LOGGER = logging.getLogger(__name__)
LISTE = "https://github.com/Kirakodo/KiraPortal/releases/download/produktliste/"
NETZ = "https://world.openfoodfacts.org/api/v2/product/"
BUECHER = "https://openlibrary.org/api/books"
_FELDER = "code,product_name_de,product_name,brands,quantity,categories,categories_tags,product_type"
_ARTEN = {
    "beauty": ("Open Beauty Facts", "Körperpflege"),
    "product": ("Open Products Facts", "Haushalt"),
    "petfood": ("Open Pet Food Facts", "Tiernahrung"),
}
_ZUERST = 120  # Home Assistant soll nach dem Start erst zur Ruhe kommen
_STAPEL = 1000
_GRENZE = 400_000_000
_STUECK = 1 << 20

TABELLE = "produkte"
_ANLEGEN = f"""CREATE TABLE IF NOT EXISTS `{TABELLE}` (
  `ean` varchar(14) CHARACTER SET ascii NOT NULL COMMENT 'Strichcode',
  {" ".join(f"`{s}` varchar({n}) NOT NULL DEFAULT ''," for s, n in LAENGE.items())}
  `quelle` varchar(10) CHARACTER SET ascii NOT NULL DEFAULT 'liste' COMMENT 'liste oder internet',
  `geaendert` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (`ean`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"""
_NAMEN = ", ".join(f"`{s}`" for s in SPALTEN)
# Unveränderte Zeilen schreibt MariaDB nicht neu, das schont die Festplatte
_EINTRAGEN = (
    f"INSERT INTO `{TABELLE}` ({_NAMEN}, `quelle`) VALUES ({', '.join(['%s'] * (len(SPALTEN) + 1))}) "  # noqa: S608
    f"ON DUPLICATE KEY UPDATE {', '.join(f'`{s}`=VALUES(`{s}`)' for s in (*SPALTEN[1:], 'quelle'))}"
)


def _verbinden(zugang: dict[str, Any]) -> Any:
    import pymysql  # noqa: PLC0415 - nur nötig, wenn es MariaDB gibt

    return pymysql.connect(**zugang, charset="utf8mb4", autocommit=True, connect_timeout=5, read_timeout=120, write_timeout=120)


class Produktdaten:
    def __init__(self, hass: HomeAssistant, apps: HaApps) -> None:
        self.hass = hass
        self._apps = apps
        self._ende = threading.Event()
        self._laedt = asyncio.Lock()

    @property
    def laedt(self) -> bool:
        return self._laedt.locked()

    @callback
    def starten(self, gebraucht: Callable[[], bool]) -> Callable[[], None]:
        """Kurz nach dem Start und dann täglich nachsehen, ob es eine neue Liste gibt. Liefert die Funktion zum Anhalten."""
        self._ende.clear()

        async def los(_jetzt: datetime) -> None:
            if gebraucht():
                await self.aktualisieren()

        weg = [async_call_later(self.hass, _ZUERST, los), async_track_time_interval(self.hass, los, timedelta(days=1))]

        @callback
        def halt() -> None:
            self._ende.set()
            for w in weg:
                w()

        return halt

    @callback
    def anhalten(self) -> None:
        """Bricht ein laufendes Einspielen ab, damit Home Assistant beim Beenden nicht wartet."""
        self._ende.set()

    # ----- Liste laden
    async def aktualisieren(self) -> bool:
        """Lädt die Liste, wenn es eine neuere gibt. Fehler stehen im Protokoll, beim nächsten Mal geht es weiter."""
        async with self._laedt:
            zugang = await self._apps.mariadb()
            if not zugang:
                return False
            try:
                sitzung = async_get_clientsession(self.hass)
                async with sitzung.get(LISTE + "produkte.json", timeout=aiohttp.ClientTimeout(total=30)) as a:
                    a.raise_for_status()
                    neu = await a.json(content_type=None)
                kennung = f"Stand {neu['stand']}, {neu['anzahl']} Produkte, {neu['sha256'][:12]}. Open Food Facts, Nudger u. a., Lizenz ODbL"
                if await self.hass.async_add_executor_job(self._kennung, zugang) == kennung:
                    return False
                # Die Liste geht über die Festplatte, im Speicher wäre sie zu groß
                with await self.hass.async_add_executor_job(partial(tempfile.TemporaryFile, dir=self.hass.config.config_dir)) as datei:
                    await self._holen(sitzung, datei, neu["sha256"])
                    n = await self.hass.async_add_executor_job(self._einspielen, zugang, datei, kennung)
            except Exception as err:  # noqa: BLE001 - Netz, Datenbank oder Liste: das Portal läuft trotzdem weiter
                _LOGGER.warning("Die Produktdatenbank ließ sich nicht aktualisieren: %s", err)
                return False
            _LOGGER.info("Produktdatenbank: %s Zeilen eingespielt", n)
            return n > 0

    async def _holen(self, sitzung: aiohttp.ClientSession, datei: IO[bytes], pruefsumme: str) -> None:
        summe, laenge = hashlib.sha256(), 0
        async with sitzung.get(LISTE + "produkte.tsv.gz", timeout=aiohttp.ClientTimeout(total=1800)) as a:
            a.raise_for_status()
            async for stueck in a.content.iter_chunked(_STUECK):
                laenge += len(stueck)
                if laenge > _GRENZE:
                    raise ValueError("Die Liste ist zu groß")
                summe.update(stueck)
                await self.hass.async_add_executor_job(datei.write, stueck)
        if summe.hexdigest() != pruefsumme:
            raise ValueError("Die Liste ist beschädigt")

    @staticmethod
    def _kennung(zugang: dict[str, Any]) -> str:
        """Welche Liste zuletzt ganz eingespielt wurde. Das steht als Kommentar an der Tabelle, so sieht man es auch in phpMyAdmin."""
        with closing(_verbinden(zugang)) as db, db.cursor() as c:
            c.execute("SELECT table_comment FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = %s", (TABELLE,))
            zeile = c.fetchone()
            return str(zeile[0]) if zeile else ""

    def _einspielen(self, zugang: dict[str, Any], datei: IO[bytes], kennung: str) -> int:
        n = 0
        with closing(_verbinden(zugang)) as db, db.cursor() as c:
            c.execute(_ANLEGEN)
            c.execute(f"ALTER TABLE `{TABELLE}` DROP KEY IF EXISTS `name`")  # gab es bis 0.24.2, kostet nur Platz
            for stapel in _stapel(datei):
                if self._ende.wait(0.05):  # Home Assistant wird beendet. Beim nächsten Start geht es von vorn los
                    return 0
                c.executemany(_EINTRAGEN, stapel)
                n += len(stapel)
            c.execute(f"ALTER TABLE `{TABELLE}` COMMENT = %s", (kennung,))
        return n

    # ----- Nachschlagen
    async def suchen(self, code: str) -> dict[str, str] | None:
        """Ein Produkt zum Strichcode: erst in der Datenbank, dann im Internet. Neues aus dem Internet kommt in die Datenbank."""
        nummer = ean(code)
        if not nummer:
            return None
        zugang = await self._apps.mariadb()
        if zugang:
            try:
                if p := await self.hass.async_add_executor_job(self._lesen, zugang, nummer):
                    return p
            except Exception as err:  # noqa: BLE001 - dann eben aus dem Internet
                _LOGGER.warning("Die Produktdatenbank antwortet nicht: %s", err)
        p = await self._netz(nummer)
        if p and zugang:
            try:
                await self.hass.async_add_executor_job(self._merken, zugang, p)
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("Das Produkt ließ sich nicht in die Datenbank schreiben: %s", err)
        return p

    @staticmethod
    def _lesen(zugang: dict[str, Any], nummer: str) -> dict[str, str] | None:
        with closing(_verbinden(zugang)) as db, db.cursor() as c:
            c.execute(_ANLEGEN)
            c.execute(f"SELECT {_NAMEN} FROM `{TABELLE}` WHERE `ean` = %s", (nummer,))  # noqa: S608
            zeile = c.fetchone()
            return dict(zip(SPALTEN, zeile, strict=True)) if zeile else None

    @staticmethod
    def _merken(zugang: dict[str, Any], p: dict[str, str]) -> None:
        with closing(_verbinden(zugang)) as db, db.cursor() as c:
            c.execute(_EINTRAGEN, (*(p[s] for s in SPALTEN), "internet"))

    async def _buch(self, nummer: str) -> dict[str, str] | None:
        """Bücher tragen als Strichcode ihre ISBN."""
        async with async_get_clientsession(self.hass).get(
            BUECHER,
            params={"bibkeys": f"ISBN:{nummer}", "format": "json", "jscmd": "data"},
            headers={"User-Agent": "HomeAssistant-Barcode/1.0"},
            timeout=aiohttp.ClientTimeout(total=10),
        ) as a:
            roh = (await a.json(content_type=None)).get(f"ISBN:{nummer}") if a.status == 200 else None
        if not roh:
            return None
        autor = next((str(x.get("name") or "") for x in roh.get("authors") or []), "")
        # „tags“ bleibt leer und der Titel zählt nicht für die Gruppe, sonst wird aus dem Kochbuch eine Zutat
        p = produkt({"code": nummer, "name": roh.get("title"), "marke": autor}, "Open Library")
        return p and p | {"gruppe": "Bücher", "lagerung": ""}

    async def _netz(self, nummer: str) -> dict[str, str] | None:
        try:
            if nummer.startswith(("978", "979")):
                return await self._buch(nummer)
            async with async_get_clientsession(self.hass).get(
                NETZ + nummer,
                params={"product_type": "all", "fields": _FELDER},
                headers={"User-Agent": "HomeAssistant-Barcode/1.0"},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as a:
                if a.status != 200:
                    return None
                roh = (await a.json(content_type=None)).get("product") or {}
                herkunft, vorgabe = _ARTEN.get(str(roh.get("product_type")), ("Open Food Facts", ""))
                return produkt(
                    {
                        "code": nummer,
                        "name": roh.get("product_name_de") or roh.get("product_name"),
                        "marke": roh.get("brands"),
                        "menge": roh.get("quantity"),
                        "kategorien": roh.get("categories"),
                        "tags": ",".join(map(str, roh.get("categories_tags") or [])),
                    },
                    herkunft,
                    vorgabe,
                )
        except (aiohttp.ClientError, TimeoutError, ValueError, AttributeError, TypeError) as err:
            _LOGGER.debug("Nachschlagen von %s: %s", nummer, err)
            return None


def _stapel(datei: IO[bytes]) -> Iterator[list[tuple[str, ...]]]:
    """Die gepackte Liste in kleinen Teilen, damit sie nie ganz im Speicher steht."""
    teil: list[tuple[str, ...]] = []
    datei.seek(0)
    with gzip.open(datei, "rt", encoding="utf-8", newline="\n") as f:
        for zeile in f:
            felder = zeile.rstrip("\n").split("\t")
            if len(felder) != len(SPALTEN) or ean(felder[0]) != felder[0]:
                continue
            teil.append((felder[0], *(w[: LAENGE[s]] for s, w in zip(SPALTEN[1:], felder[1:], strict=True)), "liste"))
            if len(teil) >= _STAPEL:
                yield teil
                teil = []
    if teil:
        yield teil
