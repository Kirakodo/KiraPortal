// Lichtvorhang: Events an Festtagen (kira-events) und der Zeitplan (kira-zeitplan). Gerechnet und gestartet wird in Home Assistant.
(() => {
  if (customElements.get("kira-events")) return;
  const SEITE = 60, KURZ = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], LANG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"];
  const SYMBOL = { silvester: "🎆", neujahr: "🥂", geburtstag: "🎂", eigen1: "⭐", eigen2: "🌟", valentin: "❤️", karneval: "🎭", stpatrick: "🍀", ostern: "🥚", vatertag: "👔", muttertag: "💐", kindertag: "🧸", halloween: "🎃", nikolaus: "👢", weihnachten: "🎄", advent: "🕯️", fruehling: "🌷", sommer: "☀️", herbst: "🍂", winter: "❄️" };
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith("on") ? e.addEventListener(n.slice(2), v) : n in e ? e[n] = v : e.setAttribute(n, v);
    e.append(...k.flat().filter((x) => x != null));
    return e;
  };
  function punkte(b64) { // das erste Bild eines eigenen Entwurfs: 26 Zeilen zu 40 Punkten
    const roh = atob(b64), c = el("canvas", { width: 40, height: 26 }), x = c.getContext("2d"), d = x.createImageData(40, 26);
    for (let i = 0; i < 1040; i++) { for (let k = 0; k < 3; k++) d.data[i * 4 + k] = roh.charCodeAt(i * 3 + k); d.data[i * 4 + 3] = 255; }
    x.putImageData(d, 0, 0);
    return c.toDataURL();
  }
  const datum = (d, o = { day: "numeric", month: "long" }) => new Date(d + "T12:00").toLocaleDateString("de-DE", o);
  const zeitraum = (e) => !e.beginn ? "Noch kein Datum" : e.beginn === e.ende ? datum(e.beginn, { weekday: "long", day: "numeric", month: "long" }) : `${datum(e.beginn)} bis ${datum(e.ende)}`;
  const STIL = `
:host { display: block; color: #e6edf6; font: 16px/1.45 Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color-scheme: dark; --blau: #3b82f6; --tuerkis: #2dd4bf; --leise: #a9b6c6; --rand: #2b3646; --panel: #131a24; --tief: #0a0d12; }
:host([hidden]) { display: none; } * { box-sizing: border-box; } [hidden] { display: none !important; } h2, p { margin: 0; } h2 { font-size: 1.05rem; } p, small { color: var(--leise); font-size: .9rem; }
button, input, select { font: inherit; color: inherit; } button { cursor: pointer; } button:disabled { opacity: .5; cursor: default; } :focus-visible { outline: 2px solid var(--tuerkis); outline-offset: 2px; }
.alles, .form { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); }
.liste { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 330px), 1fr)); gap: 12px; align-items: start; }
.kasten { display: grid; gap: 12px; grid-template-columns: minmax(0, 1fr); padding: 14px; background: var(--panel); border: 1px solid var(--rand); border-radius: 14px; } .kasten.jetzt { border-color: var(--tuerkis); } .kasten.weit { grid-column: 1 / -1; }
.zeile { display: flex; align-items: center; gap: 12px; } .zeile > div { flex: 1; min-width: 0; } .zeile b, .zeile small { display: block; overflow-wrap: anywhere; } .zeile > span { font-size: 1.6rem; } .aus .zeile > span, .aus .bilder { opacity: .45; }
.schalter { display: flex; flex: none; align-items: center; gap: 8px; min-height: 44px; padding: 0; background: none; border: 0; color: var(--leise); font-size: .88rem; font-weight: 600; } .schalter::before { content: "Aus"; min-width: 1.9em; text-align: right; } .schalter[aria-checked=true] { color: var(--tuerkis); } .schalter[aria-checked=true]::before { content: "An"; }
.schalter i { position: relative; width: 50px; height: 28px; background: #334155; border-radius: 14px; transition: background .2s; } .schalter i::after { content: ""; position: absolute; top: 3px; left: 3px; width: 22px; height: 22px; background: #fff; border-radius: 50%; transition: transform .2s; }
.schalter[aria-checked=true] i { background: #0f9f8f; } .schalter[aria-checked=true] i::after { transform: translateX(22px); }
.bilder { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 6px; } img { display: block; width: 100%; aspect-ratio: 40 / 26; object-fit: contain; image-rendering: pixelated; background: #07090d; border-radius: 6px; }
.fuss { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; } .fuss small { flex: 1; min-width: 140px; }
.knopf { min-height: 44px; padding: 0 16px; white-space: nowrap; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .knopf:hover:enabled { border-color: var(--blau); } .knopf.haupt { background: #2563eb; border-color: #2563eb; color: #fff; font-weight: 600; }
.form { gap: 18px; padding-top: 14px; border-top: 1px solid var(--rand); } .form > div { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; }
.felder { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); } label { display: grid; grid-template-columns: minmax(0, 1fr); gap: 5px; min-width: 0; color: var(--leise); font-size: .88rem; }
input:not([type=checkbox]), select { width: 100%; min-width: 0; min-height: 46px; padding: 0 12px; color: #e6edf6; font-size: 1rem; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } input[type=checkbox] { width: 22px; height: 22px; accent-color: var(--tuerkis); }
.wahl { display: grid; grid-template-columns: repeat(auto-fill, minmax(100px, 1fr)); gap: 8px; max-height: 390px; overflow: auto; } .wahl button { padding: 3px; font-size: .78rem; line-height: 1.2; text-align: left; background: none; border: 2px solid transparent; border-radius: 9px; } .wahl button[aria-pressed=true] { border-color: var(--tuerkis); } .wahl span { display: block; height: 2.4em; margin-top: 4px; overflow: hidden; }
.bildchen { display: grid; place-items: center; width: 100%; aspect-ratio: 40 / 26; font-size: 1.3rem; font-style: normal; background: var(--tief); border: 1px solid var(--rand); border-radius: 6px; }
.arten { display: flex; flex-wrap: wrap; gap: 8px; } .arten [aria-pressed=true] { color: #0e1116; font-weight: 600; background: var(--tuerkis); border-color: var(--tuerkis); }
.drin { display: flex; flex-wrap: wrap; gap: 8px; max-height: 420px; overflow: auto; } .drin button { display: flex; align-items: center; gap: 8px; max-width: 100%; min-height: 44px; padding: 4px 12px 4px 5px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .drin button:hover { border-color: #f87171; } .drin img, .drin i { flex: none; width: 50px; font-size: 1rem; } .drin span { min-width: 0; text-align: left; white-space: normal; overflow-wrap: anywhere; } .drin span:last-child { flex: none; color: var(--leise); }
.misch { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 8px; } .misch input[type=color] { width: 70px; padding: 4px; }
.woche { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px; } .woche > div { display: grid; gap: 2px; justify-items: center; padding: 8px 2px; font-variant-numeric: tabular-nums; border: 1px solid var(--rand); border-radius: 10px; } .woche > .heute { border-color: var(--tuerkis); } .woche small { white-space: nowrap; }
.tage { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; } .tage > div { display: grid; grid-template-columns: 64px repeat(2, minmax(0, 1fr)); gap: 8px; align-items: center; } .tage label { display: flex; align-items: center; gap: 8px; min-height: 44px; color: inherit; font-size: 1rem; }
.meldung { position: fixed; pointer-events: none; z-index: 9; left: 16px; right: 16px; bottom: calc(92px + env(safe-area-inset-bottom)); max-width: 480px; margin: 0 auto; padding: 10px 14px; color: #ccfbf1; font-size: 1rem; background: #0f2f2c; border: 1px solid var(--tuerkis); border-radius: 10px; } .meldung.schlecht { color: #fecaca; background: #3b1d1d; border-color: #f87171; }
@media (max-width: 620px) { .woche { grid-template-columns: repeat(4, minmax(0, 1fr)); } } @media (max-width: 350px) { .woche { grid-template-columns: repeat(3, minmax(0, 1fr)); } } @media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
`;

  class Teil extends HTMLElement {
    connectedCallback() {
      if (this._alles) return;
      this._alles = el("div", { className: "alles" });
      this._meldung = el("p", { className: "meldung", role: "status", hidden: true });
      this.attachShadow({ mode: "open" }).append(el("style", { textContent: STIL }), this._alles, this._meldung);
      this._zeigen();
    }
    set daten(d) {
      const neu = JSON.stringify(d);
      if (neu === this._alt) return;
      this._alt = neu;
      this._d = d;
      if (this._alles && !this._offen) this._zeigen(); // während der Eingabe nichts umbauen
    }
    _sagen(t, schlecht = false) {
      const m = this._meldung;
      m.textContent = t; m.hidden = false; m.classList.toggle("schlecht", schlecht);
      clearTimeout(this._weg); this._weg = setTimeout(() => { m.hidden = true; }, 5000);
    }
    _schalter(an, name, wenn) { return el("button", { type: "button", className: "schalter", role: "switch", "aria-checked": String(an), "aria-label": name, onclick: wenn }, el("i")); }
    /** Schickt einen Befehl. Kommt der neue Stand zurück, ist die Eingabe fertig. */
    async _tun(befehl, knopf, text) {
      knopf.disabled = true;
      try {
        const d = await this.api(befehl);
        this._offen = "";
        this._alt = "";
        this.daten = this._aus(d);
        if (text) this._sagen(text);
      } catch (e) { this._sagen(e?.message || "Keine Verbindung.", true); }
      knopf.disabled = false;
    }
  }

  class Events extends Teil {
    _aus(d) { return d; }
    _zeigen() {
      const alle = this._d?.events;
      if (!alle) return this._alles.replaceChildren(el("p", { textContent: "Die Events werden geladen …" }));
      if (!alle.length) return this._alles.replaceChildren(el("p", { textContent: "In Home Assistant sind keine Events eingerichtet." }));
      const jetzt = alle.find((e) => e.jetzt), kommt = alle.filter((e) => e.an && e.beginn && e.beginn > e.tag).sort((a, b) => a.beginn.localeCompare(b.beginn))[0];
      this._alles.replaceChildren(el("p", { textContent: (jetzt ? `Gerade läuft: ${jetzt.name}. ` : "") + (kommt ? `Als Nächstes: ${kommt.name}, ${zeitraum(kommt)}.` : "Der Vorhang zeigt an Festtagen von selbst passende Bilder.") }),
        el("div", { className: "liste" }, [...alle].sort((a, b) => (a.beginn || "9").localeCompare(b.beginn || "9")).map((e) => this._karte(e))));
      this._bilder(this._alles);
    }
    _kopf(e) {
      const s = this._schalter(e.an, `${e.name} an oder aus`, () => this._tun({ aktion: "schalten", id: e.id, an: !e.an }, s));
      return el("div", { className: "zeile" }, el("span", { "aria-hidden": "true", textContent: SYMBOL[e.id] || "✨" }), el("div", {}, el("b", { textContent: e.name }), el("small", { textContent: zeitraum(e) + (e.jetzt ? ", läuft gerade" : "") })), s);
    }
    _karte(e) {
      const wann = e.art === "ablauf" ? (e.immer ? `${e.von} bis ${e.bis} Uhr, auch gegen den Zeitplan` : "Nur, wenn der Zeitplan dann an ist") : e.immer ? `${e.von} bis ${e.bis} Uhr, auch gegen den Zeitplan` : "Solange der Zeitplan an ist";
      const k = el("section", { className: "kasten" + (e.an ? "" : " aus") + (e.jetzt ? " jetzt" : "") }, this._kopf(e), el("div", { className: "bilder" }, e.bilder.slice(0, 5).map((n) => this._bildchen(n))),
        el("div", { className: "fuss" }, el("small", { textContent: wann }), el("button", { type: "button", className: "knopf", textContent: "Einstellen", onclick: () => {
          if (this._offen) return this._sagen("Bitte zuerst das offene Event speichern oder abbrechen.", true);
          this._einstellen(e, k);
        } })));
      return k;
    }
    _einstellen(e0, k) {
      const e = { ...e0, bilder: [...e0.bilder] }, ablauf = e.art === "ablauf";
      this._offen = e.id;
      const feld = (titel, n, w) => el("label", {}, titel, el("input", { ...w, value: e[n] || "", oninput: (x) => { e[n] = x.target.value; } }));
      const zeiten = el("div", {}, el("div", { className: "felder" }, feld("Von", "von", { type: "time" }), feld("Bis", "bis", { type: "time" })), el("p", { textContent: "„Bis“ darf nach Mitternacht liegen, spätestens 04:59 Uhr." })), satz = el("p");
      const stand = () => {
        zeiten.hidden = ablauf || !e.immer;
        satz.textContent = e.immer ? (ablauf ? `Ja: Das Event läuft von ${e0.von} bis ${e0.bis} Uhr, auch wenn der Zeitplan ausschalten will.` : "Ja: Das Event läuft zu diesen Zeiten, auch wenn der Zeitplan früher aus oder später an geht.")
          : ablauf ? "Nein: Ist der Zeitplan dann aus, gibt es keinen Countdown." : "Nein: Das Event läuft nur, solange der Zeitplan den Vorhang anhat.";
      };
      const trotz = this._schalter(e.immer, "Zeitplan ignorieren", () => { e.immer = !e.immer; trotz.setAttribute("aria-checked", String(e.immer)); stand(); });
      stand();
      const teile = [el("div", {}, el("div", { className: "zeile" }, el("div", {}, el("b", { textContent: "Zeitplan ignorieren" })), trotz), satz), zeiten];
      if (e.eigen) teile.push(el("div", {}, el("div", { className: "felder" }, feld("Name", "name", { type: "text", maxLength: 30 }), feld("Erster Tag", "beginn", { type: "date" }), feld("Letzter Tag", "ende", { type: "date" })), el("p", { textContent: "Wiederholt sich jedes Jahr. Für einen einzigen Tag reicht „Erster Tag“." })));
      {
        const wechsel = el("select", { onchange: (x) => { e.wechsel = Number(x.target.value); } }, [[0, "nie"], [5, "alle 5 Minuten"], [10, "alle 10 Minuten"], [15, "alle 15 Minuten"], [30, "alle 30 Minuten"], [60, "jede Stunde"]].map(([w, t]) => el("option", { value: w, textContent: t, selected: w === e.wechsel })));
        teile.push(el("div", {}, el("div", { className: "felder" }, el("label", {}, "Wechseln", wechsel), ablauf ? null : feld("Gruß zum Start", "gruss", { type: "text", maxLength: 40 })), el("p", { textContent: ablauf ? "Die Auswahl läuft von 23:01 bis 23:44 Uhr, danach kommt der Countdown. Abläufe gehen hier nicht, damit er sicher startet." : "Der Gruß erscheint Wort für Wort: höchstens 4 Wörter mit je 6 Buchstaben. Leer heißt kein Gruß." })));
        teile.push(this._auswahl(e, ablauf));
      }
      const speichern = el("button", { type: "button", className: "knopf haupt", textContent: "Speichern", onclick: () => {
        const { id, immer, von, bis, wechsel, bilder, gruss, beginn, ende, name } = e;
        this._tun({ aktion: "speichern", id, immer, von, bis, wechsel, bilder, gruss, beginn, ende, name }, speichern, `${name} ist gespeichert.`);
      } });
      teile.push(el("div", { className: "fuss" }, speichern, el("button", { type: "button", className: "knopf", textContent: "Abbrechen", onclick: () => { this._offen = ""; this._zeigen(); } })));
      const kopf = this._kopf(e0);
      kopf.querySelector(".schalter").remove(); // an und aus gibt es in der Übersicht
      const neu = el("section", { className: "kasten weit" }, kopf, el("div", { className: "form" }, teile));
      k.replaceWith(neu);
      this._bilder(neu);
      neu.scrollIntoView({ block: "nearest" });
    }
    /** Inhalte eines Events: „0270“ Design, „e…“ eigenes Bild, „a…“ Ablauf, „s…“ große Szene, „f…“ Farbe. */
    _inhalt(n) {
      const d = this._auswahlen || {}, suche = (liste, id) => (liste || []).find((x) => x.id === id);
      if (/^f[0-9a-f]{6}$/.test(n)) return { art: "farbe", name: "Farbe", farbe: "#" + n.slice(1) };
      if (/^e[0-9a-f]{12}$/.test(n)) return { art: "eigene", name: suche(d.entwuerfe, n.slice(1))?.name || "Eigenes Bild" };
      if (/^a[0-9a-f]{12}$/.test(n)) return { art: "ablaeufe", name: suche(this._d.ablaeufe, n.slice(1))?.name || "Ablauf" };
      if (n[0] === "s") return { art: "szenen", name: n.slice(1), ...suche(d.szenen, n.slice(1)) };
      return { art: "designs", name: (d.designs || []).find((x) => x.nr === n)?.name || "Nr. " + n };
    }
    _bildchen(n) {
      const x = this._inhalt(n);
      if (x.art === "designs" || x.art === "eigene") return el("img", { alt: "", title: x.name, "data-nr": n });
      return el("i", { className: "bildchen", title: x.name, "aria-hidden": "true", textContent: x.art === "ablaeufe" ? "🎬" : x.art === "szenen" ? x.e || "✨" : "",
        style: x.farbe ? `background:${x.farbe}` : x.a ? `background:linear-gradient(135deg,${x.a},${x.b})` : "" });
    }
    _auswahl(e, ablauf) {
      const zahl = el("b"), drin = el("div", { className: "drin" }), wahl = el("div", { className: "wahl" }), reiter = el("div", { className: "arten", role: "group", "aria-label": "Art" });
      const suche = el("input", { type: "search", placeholder: "Suchen, zum Beispiel Hase", "aria-label": "Inhalte suchen", oninput: () => { zahlen = SEITE; fuellen(); } });
      const Suche = customElements.get("kira-designs"), MAX = e.grenze || 20;
      const fund = el("div", { className: "fuss", hidden: true }), mehr = el("button", { type: "button", className: "knopf", textContent: "Mehr zeigen", hidden: true, onclick: () => { zahlen += SEITE; fuellen(); } });
      const ARTEN = [["designs", "Designs"], ["eigene", "Eigene Bilder"], ["szenen", "Szenen"], ...(ablauf ? [] : [["ablaeufe", "Abläufe"]]), ["farbe", "Farben"]];
      const FARBEN = ["#ff0000", "#ff7a00", "#ffd000", "#00c853", "#00bfa5", "#0066ff", "#7c4dff", "#ff4fa3", "#ffffff"];
      let art = "designs", zahlen = SEITE;
      const einfach = (n, name) => ({ n, name, such: Suche.glatt(name) });
      const alle = () => {
        const d = this._auswahlen || {};
        return art === "designs" ? (d.designs || []).map((x) => ({ n: x.nr, name: x.name, such: x.such ??= Suche.glatt(`${x.name} ${x.titel} ${(d.arten || []).find((a) => a.id === x.art)?.titel || ""} ${x.suchworte || ""}`) })) : art === "eigene" ? (d.entwuerfe || []).map((x) => einfach("e" + x.id, x.name))
          : art === "szenen" ? (d.szenen || []).filter((x) => !/[,|]/.test(x.id)).map((x) => einfach("s" + x.id, x.name)) : art === "ablaeufe" ? (this._d.ablaeufe || []).map((x) => einfach("a" + x.id, x.name)) : FARBEN.map((x) => einfach("f" + x.slice(1), ""));
      };
      const um = (n) => {
        const da = e.bilder.includes(n);
        if (!da && e.bilder.length >= MAX) return this._sagen(`Höchstens ${MAX} Inhalte je Event.`, true);
        e.bilder = da ? e.bilder.filter((x) => x !== n) : [...e.bilder, n];
        gewaehlt();
        for (const b of wahl.querySelectorAll("button[data-n]")) b.setAttribute("aria-pressed", String(e.bilder.includes(b.dataset.n)));
        if (suche.value) fuellen();
      };
      const gewaehlt = () => {
        zahl.textContent = `Was gezeigt wird (${e.bilder.length} von höchstens ${MAX})`;
        drin.replaceChildren(...e.bilder.map((n) => { const x = this._inhalt(n); return el("button", { type: "button", "aria-label": `${x.name} herausnehmen`, title: `${x.name} herausnehmen`, onclick: () => um(n) }, this._bildchen(n), el("span", { textContent: x.name }), el("span", { "aria-hidden": "true", textContent: "✕" })); }));
        this._bilder(drin);
      };
      const fuellen = () => {
        const w = Suche.glatt(suche.value), f = w ? Suche.finden(w, alle()) : null, treffer = f ? f.treffer[0] : alle(), g = treffer.slice(0, zahlen), neu = f ? treffer.filter((x) => !e.bilder.includes(x.n)) : [];
        const platz = Math.min(neu.length, MAX - e.bilder.length);
        fund.hidden = !f || !treffer.length;
        fund.replaceChildren(el("small", { textContent: `${treffer.length} ${f?.fast ? "ähnliche Treffer" : "Treffer"}` }), platz > 1 ? el("button", { type: "button", className: "knopf", textContent: platz < neu.length ? `${platz} davon hinzufügen` : `Alle ${platz} hinzufügen`, onclick: () => { e.bilder = [...e.bilder, ...neu.slice(0, platz).map((x) => x.n)]; gewaehlt(); fuellen(); } }) : "");
        mehr.hidden = treffer.length <= zahlen;
        suche.hidden = art === "farbe";
        reiter.replaceChildren(...ARTEN.map(([id, titel]) => el("button", { type: "button", className: "knopf", "aria-pressed": String(id === art), textContent: titel, onclick: () => { art = id; zahlen = SEITE; suche.value = ""; fuellen(); } })));
        const leer = !this._auswahlen && art !== "ablaeufe" ? "Lädt …" : w ? "Nichts gefunden." : { eigene: "Noch keine eigenen Bilder. Male eines unter „Eigene Bilder“.", ablaeufe: "Noch keine Abläufe. Lege einen unter „Abläufe“ an.", szenen: "Keine großen Szenen gefunden." }[art] || "Nichts gefunden.";
        wahl.replaceChildren(...(g.length ? g.map(({ n }) => el("button", { type: "button", title: this._inhalt(n).name, "data-n": n, "aria-pressed": String(e.bilder.includes(n)), onclick: () => um(n) }, this._bildchen(n), art === "farbe" ? null : el("span", { textContent: this._inhalt(n).name }))) : [el("p", { textContent: leer })]));
        if (art === "farbe") {
          const f = el("input", { type: "color", value: "#2dd4bf", "aria-label": "Eigene Farbe" });
          wahl.append(el("div", { className: "misch" }, f, el("button", { type: "button", className: "knopf", textContent: "Farbe hinzufügen", onclick: () => { const n = "f" + f.value.slice(1).toLowerCase(); if (!e.bilder.includes(n)) um(n); } })));
        }
        this._bilder(wahl);
      };
      gewaehlt(); fuellen();
      if (!this._auswahlen) this.designs({ aktion: "liste" }).then((d) => { this._auswahlen = d; gewaehlt(); fuellen(); }).catch(() => this._sagen("Die Bilderliste lädt gerade nicht.", true));
      return el("div", {}, zahl, el("p", { textContent: "Läuft in dieser Reihenfolge. Tippe etwas an, um es herauszunehmen, und unten, um etwas hinzuzufügen." }), drin, reiter, suche, fund, wahl, mehr);
    }
    async _bilder(wo) {
      const da = this._bild ||= {}, b = [...wo.querySelectorAll("img[data-nr]")], fehlt = [...new Set(b.map((x) => x.dataset.nr))].filter((n) => !(n in da));
      const setzen = () => { for (const x of b) if (da[x.dataset.nr] && !x.src) x.src = da[x.dataset.nr]; };
      setzen();
      for (let i = 0; i < fehlt.length; i += 40) {
        const teil = fehlt.slice(i, i + 40), eigene = teil.filter((n) => n[0] === "e").map((n) => n.slice(1));
        try {
          const d = await this.designs({ aktion: "bilder", nrn: teil.filter((n) => n[0] !== "e"), entwuerfe: eigene });
          for (const [n, x] of Object.entries(d.bilder)) da[n] = "data:image/png;base64," + x;
          for (const [n, x] of Object.entries(d.entwuerfe || {})) da["e" + n] = punkte(x);
        } catch { return; } // ohne Vorschau weiter
        setzen();
      }
    }
  }

  class Zeitplan extends Teil {
    _aus(d) { return d.plan; }
    _zeigen() {
      const p = this._d;
      this.hidden = !p;
      if (!p) return;
      const w = p.wechsel && new Date(p.wechsel), heute = (new Date().getDay() + 6) % 7;
      const s = p.an == null ? null : this._schalter(p.an, "Zeitplan an oder aus", () => this._tun({ aktion: "plan_schalten", an: !p.an }, s));
      const text = p.an === false ? "Der Zeitplan ist aus. Der Vorhang schaltet nicht von selbst." : w ? `Geht ${w.toLocaleString("de-DE", { weekday: "long", hour: "2-digit", minute: "2-digit" })} Uhr ${p.leuchtet ? "aus" : "an"}.` : "Es ist keine Zeit eingetragen.";
      this._alles.replaceChildren(el("section", { className: "kasten" }, el("div", { className: "zeile" }, el("div", {}, el("h2", { textContent: "Zeitplan" }), el("small", { textContent: text })), s),
        p.woche ? el("div", { className: "woche" }, p.woche.map((x, i) => el("div", { className: i === heute ? "heute" : "" }, el("b", { textContent: KURZ[i] }), x ? [el("small", { textContent: x[0] }), el("small", { textContent: "bis " + x[1] })] : el("small", { textContent: "aus" })))) : el("p", { textContent: "Diesen Zeitplan kannst du nur in Home Assistant ändern." }),
        p.woche ? el("div", { className: "fuss" }, el("button", { type: "button", className: "knopf", textContent: "Zeiten ändern", onclick: () => this._aendern(p.woche) })) : null));
    }
    _aendern(alt) {
      this._offen = "plan";
      const woche = alt.map((x) => ({ an: Boolean(x), von: x?.[0] || "16:00", bis: x?.[1] || "23:00" }));
      const zeit = (t, n, name) => el("input", { type: "time", value: t[n], disabled: !t.an, "aria-label": name, oninput: (x) => { t[n] = x.target.value; } });
      const speichern = el("button", { type: "button", className: "knopf haupt", textContent: "Speichern", onclick: () => this._tun({ aktion: "plan", woche: woche.map((t) => t.an ? [t.von, t.bis] : null) }, speichern, "Der Zeitplan ist gespeichert.") });
      this._alles.replaceChildren(el("section", { className: "kasten" }, el("h2", { textContent: "Zeiten ändern" }), el("p", { textContent: "Haken weg heißt: An diesem Tag geht der Vorhang nicht von selbst an. „Aus“ darf nach Mitternacht liegen." }),
        el("div", { className: "tage" }, woche.map((t, i) => {
          const von = zeit(t, "von", LANG[i] + " an"), bis = zeit(t, "bis", LANG[i] + " aus");
          return el("div", {}, el("label", {}, el("input", { type: "checkbox", checked: t.an, "aria-label": LANG[i], onchange: (x) => { t.an = x.target.checked; von.disabled = bis.disabled = !t.an; } }), KURZ[i]), von, bis);
        })),
        el("div", { className: "fuss" }, speichern, el("button", { type: "button", className: "knopf", textContent: "Abbrechen", onclick: () => { this._offen = ""; this._zeigen(); } }))));
    }
  }
  customElements.define("kira-events", Events);
  customElements.define("kira-zeitplan", Zeitplan);
})();
