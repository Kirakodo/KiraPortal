// Bestandsliste: Vorräte und Einkaufsliste aus Grocy. Scannen, Rezepte und Stammdaten stehen in bestand-mehr.js
// Läuft im Portal und als Karte „custom:kiraportal-bestand“ in Home Assistant. Beide geben nur an, wohin die Befehle gehen (api).
(() => {
  if (customElements.get("kira-bestand")) return;
  const TAG = 86400000;
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith("on") ? e.addEventListener(n.slice(2), v) : n in e ? e[n] = v : e.setAttribute(n, v);
    e.append(...k.filter((x) => x != null));
    return e;
  };
  const leer = (text) => el("p", { className: "leer", textContent: text });
  const datum = (s) => new Date(s + "T00:00");
  const STIL = `
:host { display: block; box-sizing: border-box; color: var(--text); font: 16px/1.5 Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color-scheme: dark; --blau: #3b82f6; --tuerkis: #2dd4bf; --text: #e6edf6; --leise: #a9b6c6; --rot: #f87171; --rand: #2b3646; --panel: #131a24; --tief: #0a0d12; --mono: "JetBrains Mono", ui-monospace, Consolas, monospace; }
* { box-sizing: border-box; } [hidden] { display: none !important; } h2, p { margin: 0; } ul { list-style: none; padding: 0; }
button, input { font: inherit; color: inherit; } button { white-space: nowrap; cursor: pointer; }
:focus-visible { outline: 2px solid var(--tuerkis); outline-offset: 2px; }
label { display: grid; grid-template-columns: minmax(0, 1fr); gap: 6px; color: var(--leise); font-size: .9rem; }
input { width: 100%; min-height: 48px; padding: 0 14px; font-size: 1rem; color: var(--text); background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; }
input:focus { border-color: var(--blau); outline: 0; box-shadow: 0 0 0 3px rgba(59,130,246,.3); }
.haupt { min-height: 48px; padding: 0 16px; border: 0; border-radius: 10px; background: #2563eb; color: #fff; font-weight: 600; } .haupt:hover { background: #1d4ed8; }
.leicht { min-height: 40px; padding: 0 14px; background: transparent; border: 1px solid var(--rand); border-radius: 10px; } .leicht:hover { border-color: var(--blau); }
.leer { padding: 32px 16px; text-align: center; color: var(--leise); }
.fehler { padding: 10px 14px; color: #fecaca; background: #3b1d1d; border: 1px solid var(--rot); border-radius: 10px; }
.anaus { display: flex; padding: 4px; gap: 4px; background: var(--tief); border: 1px solid var(--rand); border-radius: 12px; }
.anaus button { flex: 1 1 auto; min-height: 46px; padding: 0 6px; border: 0; border-radius: 9px; background: transparent; color: var(--leise); font-weight: 600; }
.bestand { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); align-content: start; }
.bestand .ganz { justify-self: center; margin-top: 8px; color: var(--leise); }
.bestand .anaus button[aria-pressed=true] { background: var(--tuerkis); color: #0e1116; }
.chips { display: flex; gap: 8px; overflow-x: auto; scrollbar-width: none; margin: 0 -16px; padding: 2px 16px; }
.chips button { flex: none; min-height: 42px; padding: 0 14px; background: var(--panel); border: 1px solid var(--rand); border-radius: 999px; }
.chips small, .bestandfeld h2 small { margin-left: 8px; color: var(--leise); font: 500 .85rem var(--mono); }
.chips .warn small { color: #fbbf24; }
.chips button[aria-pressed=true] { background: var(--blau); border-color: var(--blau); color: #0e1116; font-weight: 600; }
.chips button[aria-pressed=true] small { color: inherit; }
.bestandfeld { display: grid; gap: 20px; grid-template-columns: minmax(0, 1fr); }
.bestandfeld h2 { font-size: 1.05rem; }
.bestandfeld ul { margin: 10px 0 0; background: var(--panel); border: 1px solid var(--rand); border-radius: 14px; overflow: hidden; }
.bestandfeld > ul { margin: 0; }
.bestandfeld section > .leicht { margin-top: 12px; }
.bestandfeld li + li { border-top: 1px solid #222a36; }
.produkt { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; }
.wer { display: grid; grid-template-columns: minmax(0, 1fr); gap: 2px; min-height: 64px; align-content: center; padding: 10px 8px 10px 16px; text-align: left; white-space: normal; background: transparent; border: 0; }
.wer:focus-visible, .haken:focus-visible { outline-offset: -3px; }
.wer b { font-weight: 600; overflow-wrap: anywhere; }
.wer small { color: var(--leise); }
.leerstand .wer b { color: var(--leise); }
.marken { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
.marke { padding: 1px 9px; font-size: .8rem; color: var(--leise); border: 1px solid var(--rand); border-radius: 999px; }
.marke.warn { color: #fbbf24; border-color: #78531a; }
.marke.schlecht { color: #fecaca; background: #3b1d1d; border-color: var(--rot); }
.marke.gut { color: var(--tuerkis); border-color: #1d5f58; }
.stufen { display: flex; gap: 6px; padding-right: 12px; }
.stufen button { width: 46px; height: 46px; padding: 0; font-size: 1.4rem; line-height: 1; background: var(--tief); border: 1px solid var(--rand); border-radius: 12px; }
.stufen button:hover:enabled { border-color: var(--tuerkis); }
.bestand button:disabled { opacity: .35; cursor: default; }
.mehr { grid-column: 1 / -1; display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; padding: 4px 16px 16px; color: var(--leise); }
.zwei > * { min-width: 0; }
.zwei input { min-width: 0; padding: 0 10px; }
@media (min-width: 761px) { .chips { flex-wrap: wrap; } }
.zwei { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 12px; align-items: end; }
.knoepfe { display: flex; flex-wrap: wrap; gap: 8px; }
.knoepfe .leicht { color: var(--text); background: var(--tief); }
.zettel { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 8px; }
.zettel .haupt { padding: 0 16px; }
.einkauf li { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; } .punktmehr { margin-right: 12px; } .abstand { margin-top: 12px; }
.haken { display: flex; align-items: center; gap: 14px; width: 100%; min-height: 58px; padding: 8px 16px; text-align: left; white-space: normal; background: transparent; border: 0; }
.haken span { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.haken span small { display: block; color: var(--leise); }
.haken b { flex: none; color: var(--leise); font: 500 .9rem var(--mono); }
.haken i { flex: none; display: grid; place-items: center; width: 26px; height: 26px; border: 2px solid var(--rand); border-radius: 8px; }
.haken[aria-checked=true] i { background: var(--tuerkis); border-color: var(--tuerkis); }
.haken[aria-checked=true] i::after { content: ""; width: 7px; height: 13px; margin-top: -3px; border: solid #0e1116; border-width: 0 3px 3px 0; transform: rotate(45deg); }
.haken[aria-checked=true] span { color: var(--leise); text-decoration: line-through; }
.bestandtoast { position: fixed; left: 50%; bottom: calc(84px + env(safe-area-inset-bottom)); z-index: 3; transform: translateX(-50%); display: flex; align-items: center; gap: 14px; width: max-content; max-width: calc(100vw - 24px); padding: 10px 16px; background: #1a2331; border: 1px solid var(--tuerkis); border-radius: 12px; box-shadow: 0 8px 24px rgba(0,0,0,.5); }
.bestand, .bestandtoast, dialog { overflow-wrap: anywhere; } @media (max-width: 350px) { .anaus button { font-size: .88rem; padding: 0 2px; } }
.bestandtoast button { min-height: 40px; padding: 0 12px; font-weight: 600; color: var(--tuerkis); background: transparent; border: 0; }
`;

  function bauen(wirt, main) {
    const meldung = el("p", { className: "fehler", role: "alert", hidden: true });
    const sagen = (text) => { meldung.textContent = text; meldung.hidden = !text; };
    const extra = () => window.kiraBestandMehr;
    let letzterFehler = "", gezeigt = "";
    let daten = null, tab = "vorrat", filter = "alle", wort = "", offen = 0, seite = "", liste = 1, offenerPunkt = 0, stand = "", arbeit = Promise.resolve(), wartet = 0;
    const suche = el("input", { type: "search", placeholder: "Suchen", "aria-label": "Vorräte durchsuchen", oninput: () => { wort = suche.value.trim().toLowerCase(); offen = 0; malen(); } });
    const reiter = (id, titel) => el("button", { type: "button", role: "tab", textContent: titel, onclick: () => { tab = id; malen(); } });
    const vorrat = reiter("vorrat", "Vorrat"), einkauf = reiter("einkauf", "Einkauf"), kochen = reiter("rezepte", "Rezepte"), rest = reiter("mehr", "Mehr");
    const scan = el("button", { type: "button", className: "haupt", textContent: "Scannen", onclick: () => extra()?.scannen(k) }), oben = el("div", { className: "oben" }, suche, scan);
    const unter = el("div"), breit = el("div", { className: "liste" }); // Rezepte, Stammdaten und Verlauf malen sich selbst
    const filterZeile = el("div", { className: "chips", role: "group", "aria-label": "Filter" }), feld = el("div", { className: "bestandfeld" });
    const neu = el("input", { placeholder: "Etwas aufschreiben", "aria-label": "Auf die Einkaufsliste schreiben", maxLength: 200, enterKeyHint: "done" });
    const zettel = el("form", { className: "zettel", onsubmit: async (e) => {
      e.preventDefault();
      if (neu.value.trim() && await los({ aktion: "notiz", text: neu.value })) neu.value = "";
    } }, neu, el("button", { className: "haupt", textContent: "Aufschreiben" }));
    const toast = el("div", { className: "bestandtoast", role: "status", hidden: true });
    const ganz = el("button", { type: "button", className: "leicht ganz", textContent: "Vollständiges Grocy öffnen", onclick: () => wirt.oeffnen?.() });
    const leiste = el("div", { className: "anaus", role: "tablist" }, vorrat, einkauf, kochen, rest), REITER = { vorrat, einkauf, rezepte: kochen, mehr: rest };
    wirt.ordnen = (ids) => { // Reihenfolge und Auswahl der Reiter. Zuerst offen ist der vorderste
      const alt = [...leiste.children], neu = ids.length ? ids : Object.keys(REITER);
      leiste.replaceChildren(...neu.map((id) => REITER[id]).filter(Boolean));
      if (!daten || !neu.includes(tab)) tab = neu[0];
      if (daten && alt.some((b, i) => b !== leiste.children[i])) malen();
    };
    main.append(el("div", { className: "bestand" }, meldung, leiste, oben, filterZeile, zettel, unter, feld, breit, ganz), toast);

    let toastUhr = 0;
    function melden(text, buchung) {
      clearTimeout(toastUhr);
      toast.replaceChildren(el("span", { textContent: text }), ...(buchung ? [el("button", { type: "button", textContent: "Rückgängig", onclick: () => los({ aktion: "zurueck", buchung }, "Rückgängig gemacht") })] : []));
      toast.hidden = false;
      toastUhr = setTimeout(() => { toast.hidden = true; }, buchung ? 7000 : 3000);
    }
    const grund = (e) => e instanceof TypeError ? "Keine Verbindung. Bitte nochmal versuchen." : e?.message || "Das hat nicht geklappt.";
    async function holen(befehl) {
      try { return await wirt.api(befehl); } catch (e) { letzterFehler = grund(e); return null; }
    }
    // Buchungen laufen nacheinander, damit schnelles Tippen richtig zählt
    function los(befehl, text) {
      wartet++;
      const lauf = arbeit.then(async () => {
        try {
          const d = await wirt.api(befehl);
          sagen("");
          letzterFehler = "";
          daten = d;
          stand = "";
          if (text) melden(text, befehl.aktion === "zurueck" ? null : d.buchung);
          return d;
        } catch (e) {
          sagen(letzterFehler = grund(e));
          return false;
        } finally {
          wartet--;
          if (feld.isConnected) malen();
        }
      });
      arbeit = lauf;
      return lauf;
    }

    const mit = (n, [eine, viele]) => `${n.toLocaleString("de-DE", { maximumFractionDigits: 2 })} ${n === 1 ? eine : viele}`.trim();
    const k = { wirt, wurzel: main, daten: () => ({ ...daten, alle: daten.produkte }), los, holen, mit, fehler: () => letzterFehler || "Das hat nicht geklappt.", geld: (n) => n.toLocaleString("de-DE", { style: "currency", currency: "EUR" }) };
    let still = null;
    wirt.hoeren = (an) => { // Der Handscanner geht auch ohne den Knopf „Scannen“
      still?.();
      still = an ? extra()?.tastatur(wirt, (code) => { if (!daten?.produkte) return; if (k.blatt) k.blatt.gelesen(code); else if (!main.querySelector("dialog")) extra().scannen(k, code); }) : null;
    };
    const tage = (p) => p.bis ? Math.round((datum(p.bis) - datum(daten.heute)) / TAG) : null;
    function frist(p) {
      const n = tage(p);
      if (n == null) return null;
      if (n < 0) return [p.verbrauch ? "schlecht" : "warn", p.verbrauch ? "Abgelaufen" : "Mindesthaltbarkeit vorbei"];
      return [n <= 7 ? "warn" : "", n === 0 ? "Noch heute" : n === 1 ? "Noch bis morgen" : n <= 7 ? `Noch ${n} Tage` : "Bis " + datum(p.bis).toLocaleDateString("de-DE", { day: "numeric", month: "short", year: "numeric" })];
    }
    const FILTER = {
      alle: ["Alles da", (p) => p.menge > 0], bald: ["Bald aufbrauchen", (p) => p.menge > 0 && p.bis && tage(p) <= 7],
      knapp: ["Wird knapp", (p) => p.knapp > 0], leer: ["Nicht da", (p) => !p.menge],
    };
    const passt = (p) => filter in FILTER ? FILTER[filter][1](p) : p.menge > 0 && p.orte.includes(filter);

    function produkt(p) {
      const f = frist(p), auf = offen === p.id, menge = Math.min(p.schritt, p.menge);
      const marken = [f && el("span", { className: "marke " + f[0], textContent: f[1] }), p.offen ? el("span", { className: "marke", textContent: p.offen === p.menge ? "Offen" : `${mit(p.offen, ["", ""])} offen` }) : null,
        p.knapp ? el("span", { className: "marke warn", textContent: "Wird knapp" }) : null, p.liste ? el("span", { className: "marke gut", textContent: "Auf der Einkaufsliste" }) : null].filter(Boolean);
      const zeile = el("li", { className: "produkt" + (p.menge ? "" : " leerstand") },
        el("button", { type: "button", className: "wer", "aria-expanded": auf, onclick: () => { offen = auf ? 0 : p.id; malen(); feld.querySelector(`[data-id="${p.id}"]`)?.focus(); }, "data-id": p.id },
          el("b", { textContent: p.name }), el("small", { textContent: p.menge ? mit(p.menge, p.einheit) : "Nicht da" }), marken.length ? el("span", { className: "marken" }, ...marken) : null),
        p.nurlesen ? null : el("div", { className: "stufen" },
          el("button", { type: "button", disabled: !p.menge, "aria-label": `${mit(menge || p.schritt, p.einheit)} ${p.name} verbrauchen`, textContent: "−", onclick: () => los({ aktion: "nehmen", id: p.id, menge }, `${p.name}: ${mit(menge, p.einheit)} verbraucht`) }),
          el("button", { type: "button", "aria-label": `${mit(p.schritt, p.einheit)} ${p.name} dazulegen`, textContent: "+", onclick: () => los({ aktion: "dazu", id: p.id, menge: p.schritt }, `${p.name}: ${mit(p.schritt, p.einheit)} dazugelegt`) })));
      if (auf) zeile.append(mehr(p));
      return zeile;
    }
    // Aufgeklappt: genaue Menge, Datum und was seltener gebraucht wird
    function mehr(p) {
      if (p.nurlesen) return el("p", { className: "mehr", textContent: "Dieses Produkt wird mit Behälter gewogen. Das geht nur in Grocy selbst." });
      return el("div", { className: "mehr" }, extra().buchen(k, p, p.menge ? "nehmen" : "dazu"), extra().details(k, p), el("div", { className: "knoepfe" }, p.gruppe ? el("small", { textContent: p.gruppe }) : null));
    }

    function vorratMalen() {
      const chips = [...Object.entries(FILTER).map(([id, [titel, f]]) => [id, titel, daten.produkte.filter(f).length]),
        ...daten.orte.map((o) => [o.id, o.name, daten.produkte.filter((p) => p.menge && p.orte.includes(o.id)).length])].filter(([id, , n]) => n || id === "alle" || id === filter);
      const weg = filterZeile.scrollLeft;
      filterZeile.replaceChildren(...chips.map(([id, titel, n]) => el("button", { type: "button", className: id === "bald" || id === "knapp" ? "warn" : "", "aria-pressed": id === filter, onclick: () => { filter = id; malen(); } }, titel, el("small", { textContent: n }))));
      filterZeile.scrollLeft = weg;
      // Die Suche geht über alles, auch über Dinge, die gerade nicht da sind
      const liste = daten.produkte.filter((p) => wort ? `${p.name} ${p.gruppe}`.toLowerCase().includes(wort) : passt(p));
      const gruppen = new Map(daten.orte.map((o) => [o.id, []]));
      for (const p of liste) gruppen.get(typeof filter === "number" && p.orte.includes(filter) ? filter : p.orte[0])?.push(p);
      const teile = [...gruppen].filter(([, l]) => l.length).map(([id, l]) => el("section", {}, el("h2", {}, daten.orte.find((o) => o.id === id).name, el("small", { textContent: l.length })),
        el("ul", {}, ...l.sort((a, b) => (a.bis || "9").localeCompare(b.bis || "9")).map(produkt))));
      if (filter === "knapp" && !wort && liste.some((p) => !p.liste)) teile.unshift(el("button", { type: "button", className: "haupt", textContent: "Alles Knappe auf die Einkaufsliste", onclick: () => los({ aktion: "knappes" }, "Steht auf der Einkaufsliste") }));
      feld.replaceChildren(...(teile.length ? teile : [leer(wort ? `Nichts gefunden für „${suche.value.trim()}“.` : "Hier ist gerade nichts.")]));
    }
    function einkaufMalen() {
      const punkt = (e) => el("li", {}, el("button", { type: "button", className: "haken", role: "checkbox", "aria-checked": e.fertig, onclick: () => { e.fertig = !e.fertig; los({ aktion: "abhaken", id: e.id, fertig: e.fertig }); malen(); } },
        el("i", { "aria-hidden": "true" }), el("span", {}, e.name, e.notiz ? el("small", { textContent: e.notiz }) : null), e.menge ? el("b", { textContent: mit(e.menge, e.einheit) }) : null),
        el("button", { type: "button", className: "leicht punktmehr", "aria-label": `${e.name} ändern`, textContent: "…", onclick: () => { offenerPunkt = offenerPunkt === e.id ? 0 : e.id; malen(); } }), offenerPunkt === e.id ? aendern(e) : null);
      const aendern = (e) => {
        const menge = el("input", { type: "number", inputMode: "decimal", min: 0, step: "any", value: e.menge || 1 }), text = el("input", { maxLength: 200, value: e.produkt ? e.notiz : e.name });
        return el("form", { className: "mehr", onsubmit: (x) => { x.preventDefault(); offenerPunkt = 0; los({ aktion: "punkt", id: e.id, menge: Number(menge.value) || 1, text: text.value }, "Geändert"); } },
          el("div", { className: "zwei" }, e.produkt ? el("label", {}, "Menge", menge) : null, el("label", {}, e.produkt ? "Notiz" : "Text", text)), el("div", { className: "knoepfe" }, el("button", { className: "leicht", textContent: "Speichern" }),
            el("button", { type: "button", className: "leicht", textContent: "Von der Liste streichen", onclick: () => { offenerPunkt = 0; los({ aktion: "streichen", id: e.id }, `${e.name} gestrichen`); } })));
      };
      if (!daten.zettel.some((z) => z.id === liste)) liste = daten.zettel[0]?.id || 1;
      const hier = daten.einkauf.filter((e) => e.zettel === liste), da = hier.filter((e) => !e.fertig), fertig = hier.filter((e) => e.fertig);
      if (daten.zettel.length > 1) unter.replaceChildren(extra().chips(daten.zettel.map((z) => [z.id, z.name]), liste, (i) => { liste = i; malen(); }));
      const hol = [[(p) => p.knapp > 0 && !p.liste, "knappes", "Knappes dazu"], [(p) => p.menge && p.bis && tage(p) < 0 && !p.liste, "abgelaufenes", "Abgelaufenes dazu"]].filter(([f]) => daten.produkte.some(f));
      feld.replaceChildren(da.length ? el("ul", { className: "einkauf" }, ...da.map(punkt)) : leer(fertig.length ? "Alles eingekauft." : "Die Einkaufsliste ist leer."),
        ...(hol.length ? [el("div", { className: "knoepfe" }, ...hol.map(([, was, text]) => el("button", { type: "button", className: "leicht", textContent: text, onclick: () => los({ aktion: was, zettel: liste }, "Steht auf der Einkaufsliste") })))] : []),
        ...(fertig.length ? [el("section", {}, el("h2", {}, "Erledigt", el("small", { textContent: fertig.length })), el("ul", { className: "einkauf" }, ...fertig.map(punkt)),
          el("div", { className: "knoepfe abstand" }, fertig.some((e) => e.produkt) ? el("button", { type: "button", className: "haupt", textContent: "In den Vorrat legen", onclick: () => los({ aktion: "einraeumen", zettel: liste }, "Eingeräumt") }) : null,
            el("button", { type: "button", className: "leicht", textContent: "Nur entfernen", onclick: () => los({ aktion: "aufraeumen", zettel: liste }, "Erledigtes entfernt") })))] : []));
    }
    // Rezepte, Speiseplan, Verlauf und Stammdaten laden ihre Daten selbst, deshalb nur beim Wechseln neu aufbauen
    function eigeneMalen() {
      const seiten = tab === "rezepte" ? [["rezepte", "Rezepte"], ["plan", "Speiseplan"]] : [["verlauf", "Verlauf"], ...(daten.darf ? [["stamm", "Stammdaten"]] : [])];
      const da = seiten.some(([id]) => id === seite) ? seite : seiten[0][0];
      if (gezeigt === da && breit.isConnected) return;
      gezeigt = da;
      unter.replaceChildren(extra().chips(seiten, da, (id) => { seite = id; malen(); }));
      const neu = el("div"); // was noch vom vorigen Wechsel kommt, landet im Leeren
      breit.replaceChildren(neu);
      neu.append(leer("Wird geladen …"));
      if (da === "verlauf") extra().verlauf(k, neu);
      else if (da === "stamm") extra().stamm(k, neu);
      else extra().rezepte(k, neu, da);
    }
    function malen() {
      if (tab !== "rezepte" && tab !== "mehr") { gezeigt = ""; if (tab === "vorrat") unter.replaceChildren(); }
      if (!daten) return;
      for (const [b, id] of [[vorrat, "vorrat"], [einkauf, "einkauf"], [kochen, "rezepte"], [rest, "mehr"]]) { b.setAttribute("aria-selected", id === tab); b.setAttribute("aria-pressed", id === tab); }
      const eigene = tab === "rezepte" || tab === "mehr";
      ganz.hidden = !daten.pfad || !wirt.oeffnen || tab !== "mehr";
      const geht = !!daten.produkte, n = geht ? daten.einkauf.filter((e) => !e.fertig).length : 0;
      einkauf.textContent = "Einkauf" + (n ? ` (${n})` : "");
      oben.hidden = filterZeile.hidden = !geht || tab !== "vorrat";
      breit.hidden = !eigene;
      feld.hidden = eigene && geht;
      unter.hidden = !geht || (tab !== "einkauf" && !eigene) || (tab === "einkauf" && daten.zettel.length < 2);
      zettel.hidden = !geht || tab !== "einkauf";
      if (!geht) feld.replaceChildren(leer(daten.fehler || "Die Bestandsliste ist gerade nicht erreichbar."));
      else if (tab === "vorrat") vorratMalen();
      else if (tab === "einkauf") einkaufMalen();
      else eigeneMalen();
    }
    return (d) => {
      const jetzt = JSON.stringify(d);
      if (wartet || jetzt === stand || feld.querySelector(".mehr") || main.querySelector("dialog")) return; // nicht umbauen, während jemand etwas einträgt
      stand = jetzt;
      daten = d;
      malen();
    };
  }

  class Bestand extends HTMLElement {
    connectedCallback() {
      if (this._neu) return this.hoeren?.(true);
      const wurzel = this.attachShadow({ mode: "open" });
      wurzel.append(el("style", { textContent: STIL + (window.kiraBestandMehr?.STIL || "") }));
      this._neu = bauen(this, wurzel);
      if (this._ordnung) this.ordnen(this._ordnung);
      this.hoeren(true);
      if (this._d) this._neu(this._d);
    }
    disconnectedCallback() { this.hoeren?.(false); }
    set ordnung(ids) { this._ordnung = ids; this.ordnen?.(ids); }
    set daten(d) {
      this._d = d;
      this._neu?.(d);
    }
  }
  customElements.define("kira-bestand", Bestand);

  // Karte für das Dashboard in Home Assistant
  class Karte extends HTMLElement {
    setConfig(c) {
      if (c.rand) this.style.cssText = "display:block;box-sizing:border-box;width:100%;max-width:892px;margin:0 auto;padding:20px 16px";
    }
    connectedCallback() {
      this._uhr = setInterval(() => this._laden(), 60000);
      this._laden();
    }
    disconnectedCallback() { clearInterval(this._uhr); }
    set hass(h) {
      const erst = !this._hass;
      this._hass = h;
      if (!erst) return void (this._d.hass = h);
      this._d = el("kira-bestand");
      this._d.hass = h;
      this._d.basis = "/kiraportal_app/";
      this._d.api = (d) => this._hass.callWS({ type: "kiraportal/bestand", anfrage: d });
      const grocy = Object.keys(h.panels).find((p) => p === "grocy" || p.endsWith("_grocy"));
      if (grocy) this._d.oeffnen = () => { history.pushState(null, "", "/" + grocy); window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } })); };
      this.append(this._d);
      this._laden();
    }
    async _laden() {
      if (!this._hass || !this.isConnected || document.hidden) return;
      try { this._d.daten = await this._d.api({ aktion: "lesen" }); } catch (e) { this._d.daten = { fehler: e?.message || "Die Bestandsliste ist gerade nicht erreichbar." }; }
    }
    getCardSize() { return 14; }
    getGridOptions() { return { columns: "full" }; }
  }
  customElements.define("kiraportal-bestand", Karte);
  (window.customCards = window.customCards || []).push({ type: "kiraportal-bestand", name: "KiraPortal Bestandsliste", description: "Vorräte und Einkaufsliste aus Grocy" });
})();
