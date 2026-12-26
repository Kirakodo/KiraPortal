// Fan-Designs für den Lichtvorhang: suchen, starten, merken.
// Läuft im Portal und als Karte „custom:kiraportal-designs“ im Dashboard. Beide geben nur an, wohin die Befehle gehen (api).
(() => {
  if (customElements.get("kira-designs")) return;
  const SEITE = 48;
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith("on") ? e.addEventListener(n.slice(2), v) : n in e ? e[n] = v : e.setAttribute(n, v);
    e.append(...k.filter((x) => x != null));
    return e;
  };
  function herz() {
    const ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg"), p = document.createElementNS(ns, "path");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("aria-hidden", "true");
    p.setAttribute("d", "M12 20S4 15 4 9.200A4.200 4.200 0 0 1 12 7a4.200 4.200 0 0 1 8 2.200C20 15 12 20 12 20Z");
    s.append(p);
    return s;
  }
  const STIL = `
:host { display: block; color: #e6edf6; font: 16px/1.45 Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; --blau: #3b82f6; --tuerkis: #2dd4bf; --leise: #a9b6c6; --rand: #2b3646; --panel: #131a24; --tief: #0a0d12; }
* { box-sizing: border-box; } [hidden] { display: none !important; } button, input { font: inherit; color: inherit; } button { cursor: pointer; }
:focus-visible { outline: 2px solid var(--tuerkis); outline-offset: 2px; }
.alles { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); }
input { width: 100%; min-height: 48px; padding: 0 14px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; }
.arten { display: flex; gap: 8px; overflow-x: auto; padding: 2px 2px 6px; scrollbar-width: thin; }
.arten button { flex: none; min-height: 42px; padding: 0 14px; white-space: nowrap; color: var(--leise); background: var(--panel); border: 1px solid var(--rand); border-radius: 999px; }
.arten button[aria-pressed=true] { color: #0e1116; background: var(--tuerkis); border-color: var(--tuerkis); font-weight: 600; }
.feld { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; }
.feld > div { position: relative; min-width: 0; }
.start { display: grid; gap: 8px; align-content: start; width: 100%; height: 100%; padding: 8px 8px 12px; text-align: left; background: var(--panel); border: 1px solid var(--rand); border-radius: 13px; }
.start:hover { border-color: var(--blau); } .start:disabled { cursor: default; } .start.an { border-color: var(--tuerkis); box-shadow: inset 0 0 0 1px var(--tuerkis); } .start.laeuft { opacity: .6; }
.bild { display: block; width: 100%; aspect-ratio: 40 / 26; object-fit: contain; image-rendering: pixelated; background: #07090d; border-radius: 8px; }
.start b { padding-right: 34px; font-weight: 600; font-size: .93rem; line-height: 1.25; hyphens: auto; overflow-wrap: anywhere; } .start small { color: var(--leise); }
.herz { position: absolute; right: 2px; bottom: 4px; display: grid; place-items: center; width: 44px; height: 44px; padding: 0; color: var(--leise); background: none; border: 0; }
.herz svg { width: 21px; height: 21px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linejoin: round; } .herz[aria-pressed=true] { color: #f472b6; } .herz[aria-pressed=true] svg { fill: currentColor; }
p { margin: 0; color: var(--leise); } .mehr { justify-self: center; min-height: 46px; padding: 0 22px; background: var(--panel); border: 1px solid var(--rand); border-radius: 10px; }
.meldung { position: fixed; pointer-events: none; z-index: 9; left: 16px; right: 16px; bottom: calc(92px + env(safe-area-inset-bottom)); max-width: 480px; margin: 0 auto; padding: 10px 14px; color: #ccfbf1; background: #0f2f2c; border: 1px solid var(--tuerkis); border-radius: 10px; }
.meldung.schlecht { color: #fecaca; background: #3b1d1d; border-color: #f87171; }
@media (max-width: 420px) { .feld { grid-template-columns: 1fr 1fr; gap: 9px; } }
`;

  class Designs extends HTMLElement {
    connectedCallback() {
      if (this._da) return;
      this._da = true;
      this._alle = [];
      this._bilder = {};
      this._art = "";
      this._zahl = SEITE;
      this._bauen();
      if (this._api) this._holen();
    }
    set api(f) {
      const erst = !this._api;
      this._api = f;
      if (erst && this._da) this._holen();
    }
    async _befehl(d) {
      try { return await this._api(d); } catch (e) {
        this._sagen(e?.message || "Keine Verbindung.", true);
        return null;
      }
    }
    async _holen() {
      const d = await this._befehl({ aktion: "liste" });
      if (!d) return;
      this._alle = d.designs;
      this._senden = d.senden;
      this._arten = d.arten;
      if (this._alle.some((x) => x.herz)) this._art = "herz";
      this._reiter();
      this._zeigen();
    }
    _sagen(text, schlecht = false, bleibt = false) {
      const m = this._f.meldung;
      m.textContent = text;
      m.hidden = false;
      m.classList.toggle("schlecht", schlecht);
      clearTimeout(this._uhr);
      if (!bleibt) this._uhr = setTimeout(() => { m.hidden = true; }, 5000);
    }
    _reiter() {
      const zahl = (f) => this._alle.filter(f).length;
      this._f.arten.replaceChildren(...[{ id: "", titel: `Alle (${this._alle.length})` }, { id: "herz", titel: `Lieblinge (${zahl((x) => x.herz)})` }, ...this._arten.map((a) => ({ id: a.id, titel: `${a.titel} (${zahl((x) => x.art === a.id)})` }))].map((a) =>
        el("button", { type: "button", textContent: a.titel, "aria-pressed": String(a.id === this._art), onclick: () => { this._art = a.id; this._zahl = SEITE; this._reiter(); this._zeigen(); } })));
    }
    _treffer() {
      const wort = this._f.suche.value.trim().toLowerCase();
      return this._alle.filter((x) => wort ? `${x.name} ${x.titel}`.toLowerCase().includes(wort) : !this._art || (this._art === "herz" ? x.herz : x.art === this._art));
    }
    async _zeigen() {
      const f = this._f, alle = this._treffer(), sicht = alle.slice(0, this._zahl);
      f.nichts.hidden = alle.length > 0;
      f.nichts.textContent = !this._alle.length ? "Es sind noch keine Fan-Designs eingelesen." : f.suche.value.trim() ? "Nichts gefunden." : "Noch keine Lieblinge. Tippe bei einem Design auf das Herz.";
      f.hinweis.hidden = this._senden || !this._alle.length;
      f.mehr.hidden = alle.length <= this._zahl;
      f.feld.replaceChildren(...sicht.map((x) => {
        const start = el("button", { type: "button", className: "start" + (x.nr === this._laeuft ? " an" : ""), disabled: !this._senden, title: x.titel, onclick: () => this._starten(x, start) },
          el("img", { className: "bild", alt: "", "data-nr": x.nr }), el("b", { textContent: x.name }), el("small", { textContent: x.anzahl > 1 ? "Animation" : "Bild" }));
        const h = el("button", { type: "button", className: "herz", "aria-pressed": String(x.herz), "aria-label": `${x.name} als Liebling`, onclick: async () => {
          const an = !x.herz;
          if (!await this._befehl({ aktion: "herz", nr: x.nr, an })) return;
          x.herz = an;
          h.setAttribute("aria-pressed", String(an));
          this._reiter();
        } }, herz());
        return el("div", {}, start, h);
      }));
      const fehlt = sicht.filter((x) => !(x.nr in this._bilder)).map((x) => x.nr);
      this._einsetzen();
      for (let i = 0; i < fehlt.length; i += SEITE) {
        const d = await this._befehl({ aktion: "bilder", nrn: fehlt.slice(i, i + SEITE) });
        if (!d) return;
        Object.assign(this._bilder, d.bilder);
        this._einsetzen();
      }
    }
    _einsetzen() {
      for (const b of this._f.feld.querySelectorAll("img:not([src])")) if (this._bilder[b.dataset.nr]) b.src = "data:image/png;base64," + this._bilder[b.dataset.nr];
    }
    async _starten(x, knopf) {
      if (this._arbeit) return;
      this._arbeit = true;
      knopf.classList.add("laeuft");
      this._sagen(`„${x.name}“ wird an den Vorhang geschickt, das dauert ein paar Sekunden …`, false, true);
      const r = await this._befehl({ aktion: "starten", nr: x.nr });
      this._arbeit = false;
      knopf.classList.remove("laeuft");
      if (!r) return;
      this._laeuft = x.nr;
      for (const b of this._f.feld.querySelectorAll(".start")) b.classList.toggle("an", b === knopf);
      this._sagen(`„${x.name}“ ist unterwegs zum Vorhang.`);
    }
    _bauen() {
      const f = this._f = {};
      f.meldung = el("div", { className: "meldung", role: "status", hidden: true });
      f.suche = el("input", { type: "search", placeholder: "Suchen, zum Beispiel Schneemann", "aria-label": "Fan-Designs durchsuchen", oninput: () => { this._zahl = SEITE; clearTimeout(this._tippt); this._tippt = setTimeout(() => this._zeigen(), 200); } });
      f.arten = el("div", { className: "arten" });
      f.feld = el("div", { className: "feld" });
      f.nichts = el("p", { hidden: true });
      f.hinweis = el("p", { hidden: true, textContent: "Das Senden an den Vorhang ist noch nicht eingerichtet. Ansehen und merken geht schon." });
      f.mehr = el("button", { type: "button", className: "mehr", textContent: "Mehr zeigen", hidden: true, onclick: () => { this._zahl += SEITE; this._zeigen(); } });
      this.attachShadow({ mode: "open" }).append(el("style", { textContent: STIL }), el("div", { className: "alles" }, f.meldung, f.suche, f.arten, f.hinweis, f.nichts, f.feld, f.mehr));
    }
  }
  customElements.define("kira-designs", Designs);

  // Karte für das Dashboard in Home Assistant
  class Karte extends HTMLElement {
    setConfig(c) {
      if (c.rand) this.style.cssText = "display:block;box-sizing:border-box;width:100%;max-width:1100px;margin:0 auto;padding:20px 16px"; // für Ansichten mit nur dieser Karte
    }
    set hass(h) {
      this._hass = h;
      if (this._d) return;
      this._d = el("kira-designs");
      this._d.api = (d) => this._hass.callWS({ type: "kiraportal/designs", anfrage: d });
      this.append(this._d);
    }
    getCardSize() { return 14; }
    getGridOptions() { return { columns: "full" }; }
  }
  customElements.define("kiraportal-designs", Karte);
  (window.customCards = window.customCards || []).push({ type: "kiraportal-designs", name: "KiraPortal Fan-Designs", description: "Fan-Designs für den Lichtvorhang mit Vorschau" });
})();
