// Lichtvorhang: Events an Festtagen (kira-events) und der Zeitplan (kira-zeitplan). Gerechnet und gestartet wird in Home Assistant.
// Die Liste schaltet nichts. Geändert wird immer nur ein Teil eines Events, und erst „Speichern“ gilt.
(() => {
  if (customElements.get("kira-events")) return;
  const SEITE = 60, KURZ = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], LANG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"];
  const SYMBOL = { silvester: "🎆", neujahr: "🥂", geburtstag: "🎂", geb1: "🎂", geb2: "🎁", geb3: "🎈", geb4: "🐶", eigen1: "⭐", eigen2: "🌟", valentin: "❤️", karneval: "🎭", stpatrick: "🍀", ostern: "🥚", vatertag: "👔", muttertag: "💐", kindertag: "🧸", halloween: "🎃", nikolaus: "👢", weihnachten: "🎄", advent: "🕯️", fruehling: "🌷", sommer: "☀️", herbst: "🍂", winter: "❄️" };
  const SYMBOLE = ["🎉", "🎂", "🎁", "🎈", "❤️", "💍", "👶", "🎓", "🏖️", "⚽", "🎵", "🍻", "🔥", "⭐", "🌙", "🐶", "🐱", "🌈", "🏠", "🎄"];
  const ARTEN_NEU = [["Name", "name"], ["Tag", "tag"], ["Uhrzeit", "zeit"], ["Inhalte", "inhalte"], ["Wechsel und Gruß", "gruss"]];
  const WECHSEL = [[0, "nie"], [5, "alle 5 Minuten"], [10, "alle 10 Minuten"], [15, "alle 15 Minuten"], [30, "alle 30 Minuten"], [60, "jede Stunde"]];
  /** Eigene Events tragen ihr Symbol vorn im Namen: „🎉 Gartenfest“ */
  function titel(e) {
    const m = /^(\p{Extended_Pictographic}[\p{Extended_Pictographic}\u200d\ufe0f]*) +(.+)$/u.exec(e.name || "");
    return m ? { symbol: m[1], name: m[2] } : { symbol: SYMBOL[e.id] || "✨", name: e.name || "" };
  }
  /** Der Gruß so, wie der Vorhang ihn zeigt, und was daran nicht passt. */
  function gruss(t) {
    const worte = t.toUpperCase().replace(/Ä/g, "AE").replace(/Ö/g, "OE").replace(/Ü/g, "UE").replace(/ß|ẞ/g, "SS").replace(/[^A-Z0-9 ]/g, "").split(" ").filter(Boolean), lang = worte.find((w) => w.length > 6);
    return { worte, fehler: lang ? `„${lang}“ ist zu lang. Ein Wort darf höchstens 6 Buchstaben haben.` : worte.length > 4 ? "Das sind zu viele Wörter. Höchstens 4 passen." : "" };
  }
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith("on") ? e.addEventListener(n.slice(2), v) : n in e ? e[n] = v : e.setAttribute(n, v);
    e.append(...k.flat(Infinity).filter((x) => x != null));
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
:host([hidden]) { display: none; } * { box-sizing: border-box; } [hidden] { display: none !important; } h2, h3, p { margin: 0; } h2 { font-size: 1.05rem; } p, small { color: var(--leise); font-size: .9rem; }
button, input, select { font: inherit; color: inherit; } button { cursor: pointer; } button:disabled { opacity: .5; cursor: default; } :focus-visible { outline: 2px solid var(--tuerkis); outline-offset: 2px; }
.alles, .form { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); }
.kasten { display: grid; gap: 12px; grid-template-columns: minmax(0, 1fr); padding: 14px; background: var(--panel); border: 1px solid var(--rand); border-radius: 14px; } .kasten.jetzt { border-color: var(--tuerkis); } .kasten.weit { grid-column: 1 / -1; }
.zeile { display: flex; align-items: center; gap: 12px; } .zeile > div { flex: 1; min-width: 0; } .zeile b, .zeile small { display: block; overflow-wrap: anywhere; } .zeile > span { font-size: 1.6rem; } .aus .zeile > span, .aus .bilder { opacity: .45; }
.schalter { display: flex; flex: none; align-items: center; gap: 8px; min-height: 44px; padding: 0; background: none; border: 0; color: var(--leise); font-size: .88rem; font-weight: 600; } .schalter::before { content: "Aus"; min-width: 1.9em; text-align: right; } .schalter[aria-checked=true] { color: var(--tuerkis); } .schalter[aria-checked=true]::before { content: "An"; }
.schalter i { position: relative; width: 50px; height: 28px; background: #334155; border-radius: 14px; transition: background .2s; } .schalter i::after { content: ""; position: absolute; top: 3px; left: 3px; width: 22px; height: 22px; background: #fff; border-radius: 50%; transition: transform .2s; }
.schalter[aria-checked=true] i { background: #0f9f8f; } .schalter[aria-checked=true] i::after { transform: translateX(22px); }
.bilder { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 6px; } img { display: block; width: 100%; aspect-ratio: 40 / 26; object-fit: contain; image-rendering: pixelated; background: #07090d; border-radius: 6px; }
.fuss { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; } .fuss small { flex: 1; min-width: 140px; } .kasten > .fuss small { flex-basis: 100%; }
.knopf { min-height: 44px; padding: 0 16px; white-space: nowrap; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .knopf:hover:enabled { border-color: var(--blau); } .knopf.haupt { background: #2563eb; border-color: #2563eb; color: #fff; font-weight: 600; }
.form { gap: 18px; padding-top: 14px; border-top: 1px solid var(--rand); } .form > div { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; }
.felder { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); } label { display: grid; grid-template-columns: minmax(0, 1fr); gap: 5px; min-width: 0; color: var(--leise); font-size: .88rem; }
input:not([type=checkbox]), select { width: 100%; min-width: 0; min-height: 46px; padding: 0 12px; color: #e6edf6; font-size: 1rem; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } input[type=checkbox] { width: 22px; height: 22px; accent-color: var(--tuerkis); }
.wahl { display: grid; grid-template-columns: repeat(auto-fill, minmax(100px, 1fr)); gap: 8px; } .wahl button { position: relative; padding: 3px; font-size: .78rem; line-height: 1.2; text-align: left; background: none; border: 2px solid transparent; border-radius: 9px; } .wahl button[aria-pressed=true] { border-color: var(--tuerkis); } .wahl button[aria-pressed=true]::after { content: "✓"; position: absolute; top: 6px; right: 6px; display: grid; place-items: center; width: 24px; height: 24px; color: #0e1116; font-size: .95rem; font-weight: 700; background: var(--tuerkis); border-radius: 50%; } .wahl span { display: block; height: 2.4em; margin-top: 4px; overflow: hidden; }
.bildchen { display: grid; place-items: center; width: 100%; aspect-ratio: 40 / 26; font-size: 1.3rem; font-style: normal; background: var(--tief); border: 1px solid var(--rand); border-radius: 6px; }
.arten { display: flex; flex-wrap: wrap; gap: 8px; } .arten [aria-pressed=true] { color: #0e1116; font-weight: 600; background: var(--tuerkis); border-color: var(--tuerkis); }
.bilder button { padding: 0; background: none; border: 0; border-radius: 6px; }
dialog { width: min(560px, calc(100vw - 20px)); max-height: calc(100dvh - 20px); padding: 14px; overflow: auto; overscroll-behavior: contain; color: inherit; background: var(--panel); border: 1px solid var(--rand); border-radius: 16px; } dialog::backdrop { background: rgba(0,0,0,.7); }
.schau { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; } .schau .kopf { display: flex; align-items: center; gap: 10px; } .schau .kopf h2 { flex: 1; min-width: 0; overflow-wrap: anywhere; } .schau .gross { position: relative; } .schau .gross > * { width: 100%; font-size: 3rem; } .schau canvas { display: block; aspect-ratio: 40 / 26; image-rendering: pixelated; background: #07090d; border: 1px solid var(--rand); border-radius: 10px; }
.schau .was { min-height: 3em; } .schau .was b, .schau .was small { display: block; overflow-wrap: anywhere; } .schau .tasten { display: grid; grid-template-columns: 56px minmax(0, 1fr) 56px; gap: 8px; } .schau .tasten .knopf { padding: 0 6px; }
.folge { display: grid; grid-template-columns: minmax(0, 1fr); grid-auto-rows: max-content; gap: 4px; max-height: 38dvh; overflow: auto; } .folge button { display: grid; grid-template-columns: 50px 54px minmax(0, 1fr); align-items: center; gap: 10px; min-height: 48px; padding: 5px 8px; text-align: left; background: none; border: 1px solid transparent; border-radius: 10px; } .folge button[aria-current=true] { background: var(--tief); border-color: var(--tuerkis); } .folge b { font-variant-numeric: tabular-nums; font-weight: 600; } .folge span { min-width: 0; overflow-wrap: anywhere; } .folge .bildchen { font-size: 1rem; }
.misch { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 8px; } .misch input[type=color] { width: 70px; padding: 4px; }
.woche { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px; } .woche > div { display: grid; gap: 2px; justify-items: center; padding: 8px 2px; font-variant-numeric: tabular-nums; border: 1px solid var(--rand); border-radius: 10px; } .woche > .heute { border-color: var(--tuerkis); } .woche small { white-space: nowrap; }
.tage { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; } .tage > div { display: grid; grid-template-columns: 64px repeat(2, minmax(0, 1fr)); gap: 8px; align-items: center; } .tage label { display: flex; align-items: center; gap: 8px; min-height: 44px; color: inherit; font-size: 1rem; }
.seite { display: grid; grid-template-columns: minmax(0, 1fr); gap: 14px; width: 100%; max-width: 720px; margin: 0 auto; } .seite > h2 { font-size: 1.3rem; outline: none; overflow-wrap: anywhere; } .gruppe { margin-top: 8px; color: var(--leise); font-size: .95rem; font-weight: 600; }
.oben { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; } .oben p { flex: 1 1 220px; }
.reihen { overflow: hidden; background: var(--panel); border: 1px solid var(--rand); border-radius: 14px; } .reihen > :not(:first-child) { border-top: 1px solid var(--rand); }
.reihe { display: grid; grid-template-columns: 34px minmax(0, 1fr) auto 12px; align-items: center; gap: 12px; width: 100%; min-height: 64px; padding: 10px 14px; text-align: left; background: none; border: 0; } @media (hover: hover) { button.reihe:hover { background: #182231; } } .reihe:focus-visible { outline-offset: -3px; } .reihe > i { font-size: 1.5rem; font-style: normal; text-align: center; } .reihe b, .reihe small { display: block; overflow-wrap: anywhere; } .reihe::after { content: "›"; color: var(--leise); font-size: 1.5rem; line-height: 1; } .reihe.fest::after { content: ""; } .reihe.teil { grid-template-columns: minmax(0, 1fr) 12px; } .reihe .bilder { margin-top: 8px; max-width: 340px; }
.marke { padding: 3px 10px; white-space: nowrap; color: var(--leise); font-size: .8rem; font-weight: 600; border: 1px solid var(--rand); border-radius: 20px; } .marke.an { color: var(--tuerkis); border-color: #1c6f66; } .marke.jetzt { color: #0e1116; background: var(--tuerkis); border-color: var(--tuerkis); }
.zurueck { justify-self: start; min-height: 44px; padding: 0 14px 0 8px; color: var(--leise); background: none; border: 0; border-radius: 10px; } .zurueck:hover { color: #e6edf6; } .zurueck::before { content: "‹ "; font-size: 1.3rem; }
.knopf.weg { color: #fca5a5; border-color: #7f3535; } .knopf.weg.haupt { color: #fff; background: #b91c1c; border-color: #b91c1c; } .breit { width: 100%; }
.unten { position: sticky; z-index: 3; bottom: calc(var(--unten, 76px) + env(safe-area-inset-bottom)); display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.6fr); gap: 10px; padding: 10px; background: rgba(19,26,36,.98); border: 1px solid var(--rand); border-radius: 14px; } .unten .knopf { min-height: 48px; padding: 0 8px; } .unten.eins { grid-template-columns: minmax(0, 1fr); }
.wahlweise { display: grid; grid-template-columns: 24px minmax(0, 1fr); gap: 12px; align-items: start; padding: 14px; color: inherit; font-size: 1rem; background: var(--tief); border: 2px solid var(--rand); border-radius: 12px; cursor: pointer; } .wahlweise:has(:checked) { border-color: var(--tuerkis); } .wahlweise input[type=radio] { width: 22px; min-height: 0; height: 22px; margin: 0; padding: 0; accent-color: var(--tuerkis); } .wahlweise b, .wahlweise small { display: block; }
.haken { display: flex; align-items: center; gap: 10px; min-height: 44px; color: inherit; font-size: 1rem; }
.symbole { display: grid; grid-template-columns: repeat(auto-fill, minmax(48px, 1fr)); gap: 6px; } .symbole button { min-height: 48px; padding: 0; font-size: 1.5rem; background: var(--tief); border: 2px solid transparent; border-radius: 10px; } .symbole [aria-pressed=true] { border-color: var(--tuerkis); }
.stuecke { display: grid; grid-template-columns: minmax(0, 1fr); gap: 6px; } .stueck { display: flex; align-items: center; gap: 8px; padding: 4px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .stueck > button:first-child { flex: none; width: 66px; padding: 0; background: none; border: 0; border-radius: 6px; } .stueck > span { flex: 1; min-width: 0; font-size: .95rem; overflow-wrap: anywhere; } .stueck .eng { flex: none; width: 44px; height: 44px; padding: 0; color: var(--leise); background: none; border: 0; border-radius: 8px; } .stueck .eng:hover:enabled { color: #e6edf6; background: var(--panel); } .stueck .eng:disabled { opacity: .25; }
.fehler { color: #fca5a5; } .schritte { display: flex; gap: 6px; } .schritte i { flex: 1; height: 5px; background: var(--rand); border-radius: 3px; } .schritte .war { background: var(--tuerkis); }
details > summary { min-height: 44px; padding: 10px 0; color: var(--leise); font-weight: 600; cursor: pointer; } details .zeile { padding: 8px 14px; }
dialog.frage { width: min(420px, calc(100vw - 32px)); padding: 20px; } .frage > div { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; } .frage h2 { font-size: 1.15rem; overflow-wrap: anywhere; } .frage .fuss { justify-content: flex-end; margin-top: 6px; }
.meldung { position: fixed; pointer-events: none; z-index: 9; left: 16px; right: 16px; bottom: calc(var(--unten, 76px) + 86px + env(safe-area-inset-bottom)); display: flex; align-items: center; gap: 12px; max-width: 480px; margin: 0 auto; padding: 10px 14px; color: #ccfbf1; font-size: 1rem; background: #0f2f2c; border: 1px solid var(--tuerkis); border-radius: 10px; } .meldung span { flex: 1; min-width: 0; overflow-wrap: anywhere; } .meldung button { pointer-events: auto; flex: none; min-height: 44px; padding: 0 12px; color: #fff; font-weight: 600; background: #155e57; border: 0; border-radius: 8px; } .meldung.schlecht { color: #fecaca; background: #3b1d1d; border-color: #f87171; }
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
    _sagen(t, schlecht = false, zurueck = null) {
      const m = this._meldung;
      m.replaceChildren(el("span", { textContent: t }), ...(zurueck ? [el("button", { type: "button", textContent: "Rückgängig", onclick: () => { m.hidden = true; zurueck(); } })] : []));
      m.hidden = false; m.classList.toggle("schlecht", schlecht);
      clearTimeout(this._weg); this._weg = setTimeout(() => { m.hidden = true; }, zurueck ? 10000 : 5000);
    }
    /** Nachfragen, bevor etwas passiert. Antippen daneben oder „Zurück“ am Handy heißt nein. */
    _fragen(frage, text, ja, { weg = false, nein = "Abbrechen" } = {}) {
      return new Promise((fertig) => {
        let wahl = false;
        const nicht = el("button", { type: "button", className: "knopf", textContent: nein, onclick: () => d.close() });
        const d = el("dialog", { className: "frage", "aria-label": frage, onclose: () => { d.remove(); fertig(wahl); }, onclick: (x) => { if (x.target === d) d.close(); } },
          el("div", {}, el("h2", { textContent: frage }), el("p", { textContent: text }), el("div", { className: "fuss" }, nicht, el("button", { type: "button", className: "knopf haupt" + (weg ? " weg" : ""), textContent: ja, onclick: () => { wahl = true; d.close(); } }))));
        this.shadowRoot.append(d);
        d.showModal();
        nicht.focus();
      });
    }
    _schalter(an, name, wenn) { return el("button", { type: "button", className: "schalter", role: "switch", "aria-checked": String(an), "aria-label": name, onclick: wenn }, el("i")); }
    /** Schickt einen Befehl. Kommt der neue Stand zurück, ist die Eingabe fertig. */
    async _tun(befehl, knopf, text, { zurueck, danach } = {}) {
      if (knopf) knopf.disabled = true;
      try {
        const d = await this.api(befehl);
        this._offen = "";
        this._alt = "";
        danach?.();
        this.daten = this._aus(d);
        if (text) this._sagen(text, false, zurueck);
      } catch (e) { this._sagen(e?.message || "Keine Verbindung.", true); }
      if (knopf) knopf.disabled = false;
    }
  }

  class Events extends Teil {
    _aus(d) { return d; }
    get _ort() { return this._wo ||= { art: "liste" }; }
    connectedCallback() {
      this._pop ||= () => this._handyZurueck();
      window.addEventListener("popstate", this._pop);
      super.connectedCallback();
    }
    disconnectedCallback() { window.removeEventListener("popstate", this._pop); }
    // ----- Wege: Liste → Event → ein Teil davon. Die Zurück-Taste am Handy geht ebenso einen Schritt zurück
    _gehe(ort) {
      const vorher = this._ort;
      this._wo = ort;
      this._meldung.hidden = true;
      this._offen = ort.art === "teil" || ort.art === "neu" ? ort.art : "";
      if (ort.art !== "liste" && !this._wache) { history.pushState({ kiraEvents: true }, ""); this._wache = true; }
      if (ort.art === "liste" && this._wache) { this._wache = false; if (history.state?.kiraEvents) { this._still = true; history.back(); } }
      this._zeigen();
      if (ort.art === "liste") return vorher.id && this._alles.querySelector(`[data-id="${vorher.id}"]`)?.scrollIntoView({ block: "center" });
      this.scrollIntoView({ block: "start" });
      this._alles.querySelector("h2")?.focus({ preventScroll: true });
    }
    _handyZurueck() {
      if (this._still) { this._still = false; return; }
      if (!this._wache) return;
      this._wache = false;
      const d = [...this.shadowRoot.querySelectorAll("dialog[open]")].pop();
      if (d) d.close(); else this._zurueck();
      if (this._ort.art !== "liste" && !this._wache) { history.pushState({ kiraEvents: true }, ""); this._wache = true; }
    }
    async _zurueck() {
      const o = this._ort;
      if (o.hinzu) return this._gehe({ ...o, hinzu: false });
      if (o.art === "neu" && o.schritt) return this._gehe({ ...o, schritt: o.schritt - 1 });
      if (this._geaendert() && !await this._fragen(o.art === "neu" ? "Neues Event verwerfen?" : "Änderungen verwerfen?", "Was du hier eingegeben hast, geht verloren.", "Verwerfen", { weg: true, nein: "Weiter bearbeiten" })) return;
      if (this._ort !== o) return;
      this._gehe(o.art === "teil" ? { art: "event", id: o.id } : { art: "liste" });
    }
    _geaendert() { const o = this._ort; return Boolean(o.alt) && JSON.stringify(o.e) !== o.alt; }
    _knopf(text, wenn, art = "") { return el("button", { type: "button", className: "knopf " + art, textContent: text, onclick: wenn }); }
    _seite(zurueck, ueber, ...teile) {
      return el("div", { className: "seite" }, el("button", { type: "button", className: "zurueck", textContent: zurueck, onclick: () => this._zurueck() }), el("h2", { tabIndex: -1, textContent: ueber }), teile);
    }
    _zeigen() {
      const alle = this._d?.events, o = this._ort;
      this.dispatchEvent(new CustomEvent("tief", { detail: o.art !== "liste" }));
      if (!alle) return this._alles.replaceChildren(el("p", { textContent: "Die Events werden geladen …" }));
      const e = o.id && alle.find((x) => x.id === o.id);
      if (o.id && !e) return this._gehe({ art: "liste" }); // inzwischen woanders gelöscht
      this._alles.replaceChildren(o.art === "event" ? this._event(e) : o.art === "teil" ? this._teil(o, e) : o.art === "neu" ? this._neu(o) : this._liste(alle));
      this._bilder(this._alles);
    }

    // ----- Liste
    _liste(alle) {
      const d = this._d, heute = alle.filter((e) => e.jetzt), nach = (a, b) => (a.beginn || "9").localeCompare(b.beginn || "9"), kommt = alle.filter((e) => e.an && e.beginn && e.beginn > e.tag).sort(nach)[0];
      const marke = (e) => heute[0] === e ? ["jetzt", "Läuft"] : e.an ? ["an", "An"] : ["", "Aus"];
      const reihe = (e) => {
        const t = titel(e), m = marke(e);
        return el("button", { type: "button", className: "reihe", "data-id": e.id, onclick: () => this._gehe({ art: "event", id: e.id }) }, el("i", { "aria-hidden": "true", textContent: t.symbol }),
          el("span", {}, el("b", { textContent: t.name }), el("small", { textContent: zeitraum(e) })), el("span", { className: "marke " + m[0], textContent: m[1] }));
      };
      const gruppe = (name, liste) => liste.length ? [el("h3", { className: "gruppe", textContent: name }), el("div", { className: "reihen" }, [...liste].sort(nach).map(reihe))] : [];
      const neu = this._knopf("+ Neues Event", () => this._neuAnfangen(), "haupt");
      const weg = d.geloescht || [];
      return el("div", { className: "seite" },
        el("div", { className: "oben" }, el("p", { textContent: (heute[0] ? `Gerade läuft: ${titel(heute[0]).name}. ` : "") + (kommt ? `Als Nächstes: ${titel(kommt).name}, ${zeitraum(kommt)}.` : "An diesen Tagen zeigt der Vorhang von selbst etwas Passendes.") }), neu),
        gruppe("Eingeschaltet", alle.filter((e) => e.an)), gruppe("Ausgeschaltet", alle.filter((e) => !e.an)),
        weg.length ? el("details", {}, el("summary", { textContent: `Gelöschte Festtage (${weg.length})` }), el("div", { className: "reihen" }, weg.map((e) => {
          const k = this._knopf("Wiederherstellen", () => this._tun({ aktion: "wiederherstellen", id: e.id }, k, `${e.name} ist wieder da, aber noch ausgeschaltet.`));
          return el("div", { className: "zeile" }, el("div", {}, el("b", { textContent: e.name })), k);
        }))) : null);
    }

    // ----- Ein Event: ansehen, schalten, einen Teil zum Ändern öffnen, löschen
    _heute(e) { return e.beginn && e.beginn <= e.tag && e.tag <= e.ende; }
    _wann(e) {
      if (e.immer) return `${e.von} bis ${e.bis} Uhr, auch wenn der Zeitplan aus ist`;
      return "Solange der Zeitplan den Vorhang anhat" + (this._d.plan?.an === false ? ". Der Zeitplan ist gerade aus, dann läuft das Event nicht" : "");
    }
    _wechsel(e) { return e.bilder.length < 2 ? "Kein Wechsel, es gibt nur einen Inhalt" : e.wechsel ? "Wechselt " + WECHSEL.find(([w]) => w === e.wechsel)?.[1] : "Wechselt nicht"; }
    _streifen(e) { return el("span", { className: "bilder" }, e.bilder.slice(0, 5).map((n) => this._bildchen(n))); }
    _event(e) {
      const t = titel(e), ablauf = e.art === "ablauf", laeuft = this._d.events.find((x) => x.jetzt) === e;
      const s = this._schalter(e.an, `${t.name} an oder aus`, async () => {
        if (e.an ? laeuft : this._heute(e)) {
          const ja = e.an ? await this._fragen(`${t.name} ausschalten?`, "Das Event läuft gerade am Vorhang und hört dann auf.", "Ausschalten") : await this._fragen(`${t.name} einschalten?`, "Das Event ist heute. Am Vorhang kann sich gleich das Bild ändern.", "Einschalten");
          if (!ja) return;
        }
        const um = (an) => ({ aktion: "schalten", id: e.id, an });
        this._tun(um(!e.an), s, `${t.name} ist ${e.an ? "aus" : "an"}geschaltet.`, { zurueck: () => this._tun(um(e.an), null, "Rückgängig gemacht.") });
      });
      const teil = (name, text, was, mehr) => was ? el("button", { type: "button", className: "reihe teil", onclick: () => this._aendern(e, was) }, el("span", {}, el("b", { textContent: name }), el("small", { textContent: text }), mehr)) : el("div", { className: "reihe teil fest" }, el("span", {}, el("b", { textContent: name }), el("small", { textContent: text })));
      return this._seite("Alle Events", `${t.symbol} ${t.name}`,
        el("section", { className: "kasten" + (laeuft ? " jetzt" : "") }, el("div", { className: "zeile" }, el("div", {}, el("b", { textContent: laeuft ? "Läuft gerade" : e.an ? "Eingeschaltet" : "Ausgeschaltet" }), el("small", { textContent: e.an ? "Startet an seinem Tag von selbst." : "Der Vorhang zeigt dieses Event nicht." })), s)),
        el("h3", { className: "gruppe", textContent: "Antippen zum Ändern" }),
        el("div", { className: "reihen" }, e.eigen ? teil("Name und Symbol", `${t.symbol} ${t.name}`, "name") : null,
          teil("Tag", zeitraum(e) + (e.eigen ? ", jedes Jahr" : ". Steht fest und stimmt jedes Jahr von selbst."), e.eigen ? "tag" : ""), teil("Uhrzeit", this._wann(e), "zeit"),
          teil(`Inhalte (${e.bilder.length})`, e.bilder.length > 5 ? `Die ersten 5 von ${e.bilder.length}` : "Das zeigt der Vorhang", "inhalte", this._streifen(e)),
          teil(ablauf ? "Wechsel" : "Wechsel und Gruß", this._wechsel(e) + (ablauf ? "" : e.gruss ? `, Gruß „${e.gruss}“` : ", kein Gruß"), "gruss")),
        this._knopf("▶ Vorschau hier ansehen", () => this._ansehen(e), "breit"), el("p", { textContent: "Die Vorschau läuft nur auf diesem Bildschirm, am Vorhang ändert sich nichts." }),
        this._knopf("Event löschen", (x) => this._loeschen(e, x.currentTarget), "weg breit"));
    }
    async _loeschen(e, knopf) {
      const t = titel(e), text = e.eigen ? "Name, Tag und Auswahl der Inhalte werden gelöscht. Deine Bilder selbst bleiben." : "Es verschwindet aus der Liste. Unter „Gelöschte Festtage“ kannst du es mit allen Einstellungen wiederherstellen.";
      if (!await this._fragen(`${t.name} löschen?`, (e.jetzt ? "Das Event läuft gerade und hört dann auf. " : "") + text, "Löschen", { weg: true })) return;
      this._tun({ aktion: "loeschen", id: e.id }, knopf, `${t.name} ist gelöscht.`, { danach: () => this._gehe({ art: "liste" }),
        zurueck: () => this._tun(e.eigen ? { ...this._daten(e), aktion: "anlegen", an: e.an } : { aktion: "wiederherstellen", id: e.id, an: e.an }, null, `${t.name} ist wieder da.`) });
    }
    _daten({ id, immer, von, bis, wechsel, bilder, gruss, beginn, ende, name }) { return { id, immer, von, bis, wechsel, bilder, gruss, beginn, ende, name }; }

    // ----- Einen Teil ändern. Erst „Speichern“ gilt
    _aendern(e0, was) {
      const e = this._daten(e0);
      e.bilder = [...e.bilder];
      this._gehe({ art: "teil", id: e0.id, was, e, alt: JSON.stringify(e) });
    }
    _unten(links, rechts) { return el("div", { className: "unten" + (links ? "" : " eins") }, links, rechts); }
    _teil(o, e0) {
      const voll = { ...e0, ...o.e }, name = titel(e0).name;
      if (o.hinzu) return this._hinzufuegen(o, voll);
      const speichern = this._knopf("Speichern", () => {
        const f = this._fehlt(o.was, o.e);
        if (f) return this._sagen(f, true);
        this._tun({ aktion: "speichern", ...o.e }, speichern, `${titel(o.e).name || name} ist gespeichert.`, { danach: () => this._gehe({ art: "event", id: o.id }) });
      }, "haupt");
      const neu = () => { speichern.disabled = !this._geaendert(); };
      const s = this._seite(name, o.was === "gruss" && e0.art === "ablauf" ? "Wechsel" : { name: "Name und Symbol", gruss: "Wechsel und Gruß" }[o.was] || ARTEN_NEU.find(([, w]) => w === o.was)[0], this._felder(o, voll, neu), this._unten(this._knopf("Abbrechen", () => this._zurueck()), speichern));
      neu();
      return s;
    }
    _fehlt(was, e) {
      if (was === "name") return titel(e).name.trim() && e.name.trim() ? "" : "Bitte einen Namen eintragen.";
      if (was === "tag") return !e.beginn ? "Bitte einen Tag eintragen." : e.ende && e.ende < e.beginn ? "Der letzte Tag liegt vor dem ersten." : "";
      if (was === "inhalte") return e.bilder.length ? "" : "Bitte mindestens einen Inhalt hinzufügen.";
      if (was === "gruss") return gruss(e.gruss || "").fehler;
      if (was === "zeit" && e.immer && e.id !== "silvester") {
        const lage = (t) => (Number(t.slice(0, 2)) * 60 + Number(t.slice(3)) + 1140) % 1440; // der Tag wechselt um 5 Uhr
        return !e.von || !e.bis ? "Bitte beide Uhrzeiten eintragen." : lage(e.bis) <= lage(e.von) ? "„Bis“ muss nach „Von“ liegen und spätestens 04:59 Uhr sein." : "";
      }
      return "";
    }
    /** Die Eingabefelder eines Teils. o.e wird geändert, voll hat auch das, was nur der Server weiß. */
    _felder(o, voll, neu) {
      const e = o.e, ablauf = voll.art === "ablauf", kasten = (...k) => el("section", { className: "kasten" }, k);
      const feld = (text, n, w, danach) => el("label", {}, text, el("input", { ...w, value: e[n] || "", oninput: (x) => { e[n] = x.target.value; danach?.(); neu(); } }));
      if (o.was === "name") {
        const t = e.name ? titel(e) : { symbol: "🎉", name: "" };
        const setzen = () => { e.name = t.name.trim() ? `${t.symbol} ${t.name.trim()}` : ""; neu(); };
        const auswahl = el("div", { className: "symbole", role: "group", "aria-label": "Symbol" }, [...new Set([...(SYMBOLE.includes(t.symbol) ? [] : [t.symbol]), ...SYMBOLE])].map((x) => el("button", { type: "button", textContent: x, "aria-label": `Symbol ${x}`, "aria-pressed": String(x === t.symbol), onclick: (k) => {
          t.symbol = x; setzen();
          for (const b of auswahl.children) b.setAttribute("aria-pressed", String(b === k.currentTarget));
        } })));
        return kasten(el("label", {}, "Name", el("input", { type: "text", maxLength: 24, value: t.name, placeholder: "Zum Beispiel Gartenfest", oninput: (x) => { t.name = x.target.value; setzen(); } })), el("small", { textContent: "Symbol" }), auswahl);
      }
      if (o.was === "tag") {
        const mehrere = e.ende && e.ende !== e.beginn, letzter = feld("Letzter Tag", "ende", { type: "date" });
        letzter.hidden = !mehrere;
        const haken = el("input", { type: "checkbox", checked: mehrere, onchange: () => { letzter.hidden = !haken.checked; e.ende = haken.checked ? letzter.lastChild.value : ""; neu(); } });
        const erster = feld("Tag", "beginn", { type: "date" }, () => { if (!haken.checked) e.ende = ""; });
        return kasten(erster, el("label", { className: "haken" }, haken, "Dauert mehrere Tage"), letzter, el("p", { textContent: "Das Event kommt jedes Jahr wieder. Ein Tag geht bis 5 Uhr am nächsten Morgen." }));
      }
      if (o.was === "zeit") {
        const zeiten = el("div", { className: "felder" }, feld("Von", "von", { type: "time" }), feld("Bis", "bis", { type: "time" })), dazu = el("p", { textContent: "„Bis“ darf nach Mitternacht liegen, spätestens 04:59 Uhr." });
        const stand = () => { zeiten.hidden = dazu.hidden = ablauf || !e.immer; };
        const wahl = (immer, text, klein) => el("label", { className: "wahlweise" }, el("input", { type: "radio", name: "zeit", checked: e.immer === immer, onchange: () => { e.immer = immer; stand(); neu(); } }), el("span", {}, el("b", { textContent: text }), el("small", { textContent: klein })));
        stand();
        return kasten(wahl(false, "Nach dem Zeitplan", ablauf ? "Ist der Zeitplan an Silvester aus, gibt es keinen Countdown." : "Das Event läuft, solange der Zeitplan den Vorhang anhat." + (this._d.plan?.an === false ? " Der Zeitplan ist gerade ausgeschaltet." : "")),
          wahl(true, ablauf ? `Fest von ${voll.von} bis ${voll.bis} Uhr` : "Eigene Uhrzeit", "Läuft auch dann, wenn der Zeitplan den Vorhang aus hat."), zeiten, dazu);
      }
      if (o.was === "gruss") {
        const text = el("p"), zeigen = () => { const g = gruss(e.gruss || ""); text.className = g.fehler ? "fehler" : ""; text.textContent = g.fehler || (g.worte.length ? `Erscheint beim Start Wort für Wort: ${g.worte.join(" · ")}` : "Leer heißt kein Gruß. Höchstens 4 Wörter mit je 6 Buchstaben."); };
        zeigen();
        return kasten(el("label", {}, "Inhalt wechseln", el("select", { onchange: (x) => { e.wechsel = Number(x.target.value); neu(); } }, WECHSEL.map(([w, t]) => el("option", { value: w, textContent: t, selected: w === e.wechsel })))),
          ablauf ? el("p", { textContent: `Deine Inhalte laufen von ${voll.programm?.length ? voll.von : "23:01"} bis 23:44 Uhr. Um 23:50 Uhr startet der Countdown.` }) : [feld("Gruß zum Start", "gruss", { type: "text", maxLength: 40, placeholder: "Zum Beispiel ALLES GUTE" }, zeigen), text]);
      }
      return this._gewaehlt(o, voll, neu);
    }
    /** Was gezeigt wird, in seiner Reihenfolge. */
    _gewaehlt(o, voll, neu) {
      const e = o.e, max = voll.grenze || 100, feld = el("div", { className: "stuecke" }), zahl = el("p"), ordnen = this._knopf("Sortieren", () => { o.ordnen = !o.ordnen; malen(); });
      const eng = (zeichen, name, wenn, aus = false) => el("button", { type: "button", className: "eng", textContent: zeichen, "aria-label": name, title: name, disabled: aus, onclick: wenn });
      const malen = () => {
        zahl.textContent = e.bilder.length ? `${e.bilder.length} von höchstens ${max}, laufen von oben nach unten. Ein Bild antippen zeigt es groß.` : "Noch nichts ausgewählt.";
        ordnen.hidden = e.bilder.length < 2;
        ordnen.textContent = o.ordnen ? "Fertig sortiert" : "Sortieren";
        const schieben = (i, um) => { [e.bilder[i], e.bilder[i + um]] = [e.bilder[i + um], e.bilder[i]]; malen(); neu(); feld.children[i + um].querySelectorAll(".eng")[um < 0 ? 0 : 1].focus({ preventScroll: true }); };
        feld.replaceChildren(...e.bilder.map((n, i) => {
          const x = this._inhalt(n);
          return el("div", { className: "stueck" }, el("button", { type: "button", "aria-label": `Ansehen: ${x.name}`, onclick: () => this._ansehen({ ...voll, ...e }, n) }, this._bildchen(n)), el("span", { textContent: x.name }),
            o.ordnen ? [eng("↑", `${x.name} nach oben`, () => schieben(i, -1), !i), eng("↓", `${x.name} nach unten`, () => schieben(i, 1), i === e.bilder.length - 1)] : eng("✕", `${x.name} herausnehmen`, () => {
              const vorher = [...e.bilder];
              e.bilder = e.bilder.filter((y) => y !== n); malen(); neu();
              this._sagen(`${x.name} ist herausgenommen.`, false, () => { if (this._ort.e !== e) return; e.bilder = vorher; malen(); neu(); });
            }));
        }));
        this._bilder(feld);
      };
      malen();
      this._namenLaden(malen);
      return [el("div", { className: "fuss" }, this._knopf("+ Hinzufügen", () => this._gehe({ ...o, hinzu: true }), "haupt"), ordnen), zahl, feld,
        voll.art === "ablauf" ? el("p", { textContent: `Die Auswahl läuft bis 23:44 Uhr, danach kommt der Countdown. Abläufe gehen hier nicht, damit er sicher startet.${voll.programm?.length ? " Wählst du am Abend etwas anderes, bleibt es bis zum Countdown. Zurück zum Programm: Event aus und wieder an." : ""}` }) : null];
    }
    _namenLaden(danach) {
      if (!this._auswahlen) this.designs({ aktion: "liste" }).then((d) => { this._auswahlen = d; danach(); }).catch(() => this._sagen("Die Bilderliste lädt gerade nicht.", true));
    }

    // ----- Neues Event in fünf Schritten. Angelegt wird es erst ganz am Ende
    _neuAnfangen() {
      if (!this._d.frei) return this._sagen("Alle Plätze für eigene Events sind belegt. Lösche zuerst eins, das du nicht mehr brauchst.", true);
      const e = { id: "", immer: false, von: "15:00", bis: "23:00", wechsel: 10, bilder: [], gruss: "", beginn: "", ende: "", name: "" };
      this._gehe({ art: "neu", schritt: 0, e, alt: JSON.stringify(e) });
    }
    _neu(o) {
      const voll = { ...o.e, art: "bilder", grenze: 100, eigen: true }, letzter = o.schritt === ARTEN_NEU.length;
      if (o.hinzu) return this._hinzufuegen(o, voll);
      const balken = el("div", { className: "schritte", role: "img", "aria-label": `Schritt ${o.schritt + 1} von 6` }, [0, 1, 2, 3, 4, 5].map((i) => el("i", { className: i <= o.schritt ? "war" : "" })));
      const ab = this._knopf(o.schritt ? "Zurück" : "Abbrechen", () => this._zurueck());
      if (letzter) {
        const t = titel(o.e), stand = (name, text, schritt, mehr) => el("button", { type: "button", className: "reihe teil", onclick: () => this._gehe({ ...o, schritt }) }, el("span", {}, el("b", { textContent: name }), el("small", { textContent: text }), mehr));
        const fertig = this._knopf("Event anlegen", async () => {
          const heute = new Date(Date.now() - 18000000), md = `${String(heute.getMonth() + 1).padStart(2, "0")}-${String(heute.getDate()).padStart(2, "0")}`;
          if (md >= o.e.beginn.slice(5) && md <= (o.e.ende || o.e.beginn).slice(5) && !await this._fragen("Event anlegen?", "Der Tag ist heute. Am Vorhang kann sich gleich das Bild ändern.", "Anlegen")) return;
          this._tun({ ...o.e, aktion: "anlegen", an: true }, fertig, `${t.name} ist angelegt und eingeschaltet.`, { danach: () => this._gehe({ art: "liste" }) });
        }, "haupt");
        const zeit = zeitraum({ beginn: o.e.beginn, ende: o.e.ende || o.e.beginn });
        return this._seite("Zurück", "Stimmt alles?", balken, el("div", { className: "reihen" }, stand("Name", `${t.symbol} ${t.name}`, 0), stand("Tag", zeit + ", jedes Jahr", 1), stand("Uhrzeit", this._wann(o.e), 2), stand(`Inhalte (${o.e.bilder.length})`, "Das zeigt der Vorhang", 3, this._streifen(o.e)), stand("Wechsel und Gruß", this._wechsel(o.e) + (o.e.gruss ? `, Gruß „${gruss(o.e.gruss).worte.join(" ")}“` : ", kein Gruß"), 4)),
          this._knopf("▶ Vorschau hier ansehen", () => this._ansehen(voll), "breit"), this._unten(ab, fertig));
      }
      const [name, was] = ARTEN_NEU[o.schritt];
      o.was = was;
      const weiter = this._knopf("Weiter", () => {
        const f = this._fehlt(was, o.e);
        if (f) return this._sagen(f, true);
        this._gehe({ ...o, schritt: o.schritt + 1 });
      }, "haupt");
      return this._seite(o.schritt ? "Zurück" : "Alle Events", ["Wie heißt das Event?", "Wann ist es?", "Zu welcher Uhrzeit?", "Was soll der Vorhang zeigen?", "Wechsel und Gruß"][o.schritt] || name, balken, this._felder(o, voll, () => {}), this._unten(ab, weiter));
    }
    /** Inhalte eines Events: „0270“ Design, „e…“ eigenes Bild, „a…“ Ablauf, „s…“ große Szene, „f…“ Farbe. */
    _inhalt(n) {
      const d = this._auswahlen || {}, suche = (liste, id) => (liste || []).find((x) => x.id === id);
      const teil = (this._d.events || []).flatMap((e) => e.programm || []).find((x) => x.n === n && x.name);
      if (teil) return { art: "teil", name: teil.name };
      if (/^f[0-9a-f]{6}$/.test(n)) return { art: "farbe", name: "Farbe", farbe: "#" + n.slice(1) };
      if (/^e[0-9a-f]{12}$/.test(n)) return { art: "eigene", name: suche(d.entwuerfe, n.slice(1))?.name || "Eigenes Bild" };
      if (/^a[0-9a-f]{12}$/.test(n)) return { art: "ablaeufe", name: suche(this._d.ablaeufe, n.slice(1))?.name || "Ablauf" };
      if (n[0] === "s") return { art: "szenen", name: n.slice(1), ...suche(d.szenen, n.slice(1)) };
      return { art: "designs", name: (d.designs || []).find((x) => x.nr === n)?.name || "Nr. " + n };
    }
    _bildchen(n) {
      const x = this._inhalt(n);
      if (x.art === "designs" || x.art === "eigene" || x.art === "teil") return el("img", { alt: "", title: x.name, "data-nr": n });
      return el("i", { className: "bildchen", title: x.name, "aria-hidden": "true", textContent: x.art === "ablaeufe" ? "🎬" : x.art === "szenen" ? x.e || "✨" : "",
        style: x.farbe ? `background:${x.farbe}` : x.a ? `background:linear-gradient(135deg,${x.a},${x.b})` : "" });
    }
    /** Auswählen: Antippen setzt oder entfernt den Haken, sonst passiert nichts. */
    _hinzufuegen(o, voll) {
      const e = o.e, ablauf = voll.art === "ablauf", fertig = this._knopf("", () => this._zurueck(), "haupt"), wahl = el("div", { className: "wahl" }), reiter = el("div", { className: "arten", role: "group", "aria-label": "Art" });
      const suche = el("input", { type: "search", placeholder: "Suchen, zum Beispiel Hase", "aria-label": "Inhalte suchen", oninput: () => { zahlen = SEITE; fuellen(); } });
      const Suche = customElements.get("kira-designs"), MAX = voll.grenze || 20;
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
        if (suche.value) treffer(); // die Zahl im Knopf stimmt sonst nicht mehr
      };
      const gewaehlt = () => { fertig.textContent = `Fertig (${e.bilder.length} ausgewählt)`; };
      const gefunden = () => { const w = Suche.glatt(suche.value), f = w ? Suche.finden(w, alle()) : null; return { w, f, liste: f ? f.treffer[0] : alle() }; };
      const treffer = () => {
        const { f, liste } = gefunden(), neu = f ? liste.filter((x) => !e.bilder.includes(x.n)) : [], platz = Math.min(neu.length, MAX - e.bilder.length);
        fund.hidden = !f || !liste.length;
        fund.replaceChildren(el("small", { textContent: `${liste.length} ${f?.fast ? "ähnliche Treffer" : "Treffer"}` }), platz > 1 ? this._knopf(platz < neu.length ? `${platz} davon auswählen` : `Alle ${platz} auswählen`, async () => {
          if (platz > 5 && !await this._fragen(`${platz} Inhalte auswählen?`, `Alle Treffer zu „${suche.value}“ kommen in das Event.`, "Auswählen")) return;
          e.bilder = [...e.bilder, ...neu.slice(0, platz).map((x) => x.n)];
          gewaehlt(); fuellen();
        }) : "");
      };
      const fuellen = () => {
        const { w, liste } = gefunden(), g = liste.slice(0, zahlen);
        treffer();
        mehr.hidden = liste.length <= zahlen;
        suche.hidden = art === "farbe";
        reiter.replaceChildren(...ARTEN.map(([id, titel]) => el("button", { type: "button", className: "knopf", "aria-pressed": String(id === art), textContent: titel, onclick: () => { art = id; zahlen = SEITE; suche.value = ""; fuellen(); } })));
        const leer = !this._auswahlen && art !== "ablaeufe" ? "Lädt …" : w ? "Nichts gefunden." : { eigene: "Noch keine eigenen Bilder. Male eines unter „Eigene Bilder“.", ablaeufe: "Noch keine Abläufe. Lege einen unter „Abläufe“ an.", szenen: "Keine großen Szenen gefunden." }[art] || "Nichts gefunden.";
        wahl.replaceChildren(...(g.length ? g.map(({ n }) => el("button", { type: "button", title: this._inhalt(n).name, "data-n": n, "aria-pressed": String(e.bilder.includes(n)), onclick: () => um(n) }, this._bildchen(n), art === "farbe" ? null : el("span", { textContent: this._inhalt(n).name }))) : [el("p", { textContent: leer })]));
        if (art === "farbe") {
          const f = el("input", { type: "color", value: "#2dd4bf", "aria-label": "Eigene Farbe" });
          wahl.append(el("div", { className: "misch" }, f, el("button", { type: "button", className: "knopf", textContent: "Farbe auswählen", onclick: () => { const n = "f" + f.value.slice(1).toLowerCase(); if (!e.bilder.includes(n)) um(n); } })));
        }
        this._bilder(wahl);
      };
      gewaehlt(); fuellen();
      this._namenLaden(fuellen);
      return this._seite("Zurück zur Auswahl", "Inhalte hinzufügen", el("p", { textContent: "Antippen wählt aus, nochmal antippen nimmt es wieder heraus. Am Vorhang ändert sich dabei nichts." }), reiter, suche, fund, wahl, mehr, this._unten(null, fertig));
    }
    /** Was wann läuft: [{ n, ab }]. Feste Uhrzeiten gibt es nur an Silvester. */
    _folge(e) {
      if (!e.programm?.length) return e.bilder.map((n) => ({ n }));
      const min = (t) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3)), uhr = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`, out = [];
      if (e.bilder.length) {
        const w = e.wechsel || 1440;
        for (let i = 0, m = min(e.von); m < 1380; m += w, i++) out.push({ n: e.bilder[i % e.bilder.length], ab: uhr(m) });
        for (let i = 0, m = 1380; m < 1424; m += w, i++) out.push({ n: e.bilder[i % e.bilder.length], ab: uhr(m) }); // um 23 Uhr beginnt die Auswahl von vorn
      }
      return [...out, ...e.programm];
    }
    async _film(n) {
      const da = this._filme ||= {};
      return da[n] ||= await this.designs({ aktion: "film", n });
    }
    /** Fenster mit großer, bewegter Vorschau und der ganzen Reihenfolge. Am Vorhang ändert sich nichts. */
    _ansehen(e, erstes) {
      const folge = this._folge(e);
      if (!folge.length) return this._sagen("Hier ist noch nichts ausgewählt.", true);
      let nr = Math.max(0, folge.findIndex((x) => x.n === erstes)), lauf = !erstes, uhr = 0, weiter = 0, offen = 0;
      const gross = el("div", { className: "gross" }), name = el("b"), dazu = el("small"), liste = el("div", { className: "folge" });
      const spielen = el("button", { type: "button", className: "knopf haupt", onclick: () => { lauf = !lauf; zeigen(false); } });
      const dreh = (d) => { nr = (nr + d + folge.length) % folge.length; zeigen(); };
      const d = el("dialog", { "aria-label": `Vorschau ${e.name}`, onclose: () => { offen = -1; clearTimeout(uhr); clearTimeout(weiter); d.remove(); }, onclick: (x) => { if (x.target === d) d.close(); } }, el("div", { className: "schau" },
        el("div", { className: "kopf" }, el("h2", { textContent: `${titel(e).symbol} ${titel(e).name}` }), el("button", { type: "button", className: "knopf", textContent: "Schließen", onclick: () => d.close() })),
        gross, el("div", { className: "was", role: "status" }, name, dazu),
        el("div", { className: "tasten" }, el("button", { type: "button", className: "knopf", "aria-label": "Zurück", textContent: "‹", onclick: () => dreh(-1) }), spielen, el("button", { type: "button", className: "knopf", "aria-label": "Weiter", textContent: "›", onclick: () => dreh(1) })), liste));
      const reihe = folge.map((x, i) => el("button", { type: "button", onclick: () => { nr = i; lauf = false; zeigen(); } }, el("b", { textContent: x.ab || String(i + 1) }), this._bildchen(x.n), el("span", { textContent: this._inhalt(x.n).name })));
      liste.append(...reihe);
      const zeigen = async (neu = true) => {
        spielen.textContent = lauf ? "❚❚ Anhalten" : "▶ Alles abspielen";
        clearTimeout(weiter);
        const x = folge[nr], was = this._inhalt(x.n), ich = neu ? ++offen : offen;
        const spaeter = (ms) => { if (lauf && ich === offen) weiter = setTimeout(() => dreh(1), ms); };
        if (!neu) return spaeter(1500);
        clearTimeout(uhr);
        name.textContent = was.name;
        const text = [x.ab ? `Ab ${x.ab} Uhr` : `${nr + 1} von ${folge.length}` + (folge.length > 1 && e.wechsel ? `, wechselt ${e.wechsel === 60 ? "jede Stunde" : `alle ${e.wechsel} Minuten`}` : "")];
        dazu.textContent = text[0];
        reihe.forEach((b, i) => b.setAttribute("aria-current", String(i === nr)));
        liste.scrollTop = reihe[nr].offsetTop - liste.offsetTop - liste.clientHeight / 2 + 24;
        if (!["designs", "eigene", "teil"].includes(was.art)) {
          gross.replaceChildren(this._bildchen(x.n));
          if (was.art !== "farbe") dazu.textContent += ". Davon gibt es keine Vorschau.";
          return spaeter(2500);
        }
        try {
          const f = await this._film(x.n);
          const bilder = await Promise.all(f.bilder.map(async (b) => { const i = new Image(); i.src = b.png ? "data:image/png;base64," + b.png : punkte(b.rgb); await i.decode(); return { i, ms: b.ms }; }));
          if (ich !== offen) return;
          const c = el("canvas", { width: 40, height: 26, role: "img", "aria-label": was.name }), stift = c.getContext("2d");
          gross.replaceChildren(c);
          if (f.bewegt) dazu.textContent += ". Am Vorhang bewegt es sich, hier siehst du ein Standbild.";
          let k = 0;
          const bild = () => {
            const b = bilder[k++ % bilder.length];
            stift.clearRect(0, 0, 40, 26);
            stift.drawImage(b.i, 0, 0, 40, 26);
            if (bilder.length > 1) uhr = setTimeout(bild, b.ms);
          };
          if (bilder.length) bild();
          const summe = bilder.reduce((s, b) => s + b.ms, 0);
          spaeter(bilder.length < 2 ? 2500 : Math.max(summe, summe < 2500 ? 3000 : 0));
        } catch (err) {
          if (ich !== offen) return;
          gross.replaceChildren(el("i", { className: "bildchen", textContent: "?" }));
          dazu.textContent = err?.message || "Die Vorschau lädt gerade nicht.";
          spaeter(2500);
        }
      };
      this.shadowRoot.append(d);
      d.showModal();
      zeigen();
      this._bilder(liste);
      if (!this._auswahlen) this.designs({ aktion: "liste" }).then((l) => { this._auswahlen = l; reihe.forEach((b, i) => { b.lastChild.textContent = this._inhalt(folge[i].n).name; }); name.textContent = this._inhalt(folge[nr].n).name; }).catch(() => {}); // dann bleiben die Nummern
    }
    async _bilder(wo) {
      const da = this._bild ||= {}, b = [...wo.querySelectorAll("img[data-nr]")], fehlt = [...new Set(b.map((x) => x.dataset.nr))].filter((n) => !(n in da));
      const setzen = () => { for (const x of b) if (da[x.dataset.nr] && !x.src) x.src = da[x.dataset.nr]; };
      setzen();
      for (let i = 0; i < fehlt.length; i += 40) {
        const teil = fehlt.slice(i, i + 40), eigene = teil.filter((n) => n[0] === "e").map((n) => n.slice(1));
        try {
          const d = await this.designs({ aktion: "bilder", nrn: teil.filter((n) => /^[0-9]/.test(n)), entwuerfe: eigene });
          for (const [n, x] of Object.entries(d.bilder)) da[n] = "data:image/png;base64," + x;
          for (const [n, x] of Object.entries(d.entwuerfe || {})) da["e" + n] = punkte(x);
          for (const n of teil.filter((n) => n[0] === "p")) { const f = await this._film(n), b = f?.bilder[f.bilder.length - 1]; if (b) da[n] = b.png ? "data:image/png;base64," + b.png : punkte(b.rgb); }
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
      const s = p.an == null ? null : this._schalter(p.an, "Zeitplan an oder aus", async () => {
        if (!await this._fragen(p.an ? "Zeitplan ausschalten?" : "Zeitplan einschalten?", p.an ? "Der Vorhang geht dann nicht mehr von selbst an und aus. Events ohne eigene Uhrzeit laufen nicht." : "Der Vorhang geht dann wieder von selbst an und aus.", p.an ? "Ausschalten" : "Einschalten")) return;
        this._tun({ aktion: "plan_schalten", an: !p.an }, s, `Der Zeitplan ist ${p.an ? "aus" : "an"}geschaltet.`);
      });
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

  // Karte für das Dashboard in Home Assistant
  class Karte extends HTMLElement {
    setConfig() {}
    connectedCallback() { this._laden(); }
    set hass(h) {
      this._hass = h;
      const s = h.states["sensor.lichtvorhang_events"];
      if (s !== this._sensor) { this._sensor = s; this._laden(); }
    }
    async _ruf(art, anfrage) {
      try { return await this._hass.callWS({ type: "kiraportal/" + art, anfrage }); }
      catch (e) { throw e?.message ? e : new Error("Keine Verbindung."); } // ist die Leitung weg, kommt nur eine Nummer
    }
    async _laden() {
      if (!this._hass || !this.isConnected) return;
      if (!this._e) {
        this.style.cssText = "display:block;box-sizing:border-box;width:100%;padding:16px;--unten:12px";
        this._e = el("kira-events");
        this._e.api = (b) => this._ruf("events", b);
        this._e.designs = (b) => this._ruf("designs", b);
        this.append(this._e);
      }
      try { this._e.daten = await this._ruf("events", { aktion: "liste" }); clearTimeout(this._nochmal); }
      catch { clearTimeout(this._nochmal); this._nochmal = setTimeout(() => this._laden(), 6000); } // KiraPortal lädt vielleicht gerade neu
    }
    getCardSize() { return 14; }
    getGridOptions() { return { columns: "full" }; }
  }
  customElements.define("kiraportal-events", Karte);
  (window.customCards = window.customCards || []).push({ type: "kiraportal-events", name: "KiraPortal Events", description: "Events am Lichtvorhang anlegen, ändern und löschen" });
})();
