// Abläufe für den Lichtvorhang: Schritte aneinanderreihen, Startzeit festlegen, Vorschau ansehen.
// Läuft im Portal und als Karte „custom:kiraportal-ablaeufe“ in Home Assistant. Beide geben nur an, wohin die Befehle gehen (api).
(() => {
  if (customElements.get("kira-ablaeufe")) return;
  const B = 40, H = 26, P = 6;
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith("on") ? e.addEventListener(n.slice(2), v) : n in e && n !== "list" ? e[n] = v : e.setAttribute(n, v);
    e.append(...k.flat().filter((x) => x != null));
    return e;
  };
  const GOLD = "#ffb432", WEISS = "#ffffff";
  const text = (t, m = {}) => ({ typ: "text", text: t, farbe: GOLD, hinter: "", lauf: false, sek: 60, ...m }), effekt = (e, sek) => ({ typ: "effekt", effekt: e, sek });
  // Bausteine: Titel, was beim Hinzufügen drinsteht
  const TYPEN = {
    text: ["Text", () => text("Hallo")], countdown: ["Countdown", () => ({ typ: "countdown", ziel: "00:00", farbe: GOLD, danach: "{jahr}" })],
    effekt: ["Animation", () => effekt("feuerwerk", 60)], uhr: ["Uhrzeit", () => ({ typ: "uhr", farbe: GOLD, hinter: "", sek: 300 })],
    tage: ["Tage zählen", () => ({ typ: "tage", ziel: naechster(12, 24), text: "bis Weihnachten", farbe: GOLD, hinter: "schnee", sek: 60 })], wetter: ["Wetter", () => ({ typ: "wetter", sek: 60 })],
    entwurf: ["Eigenes Bild", (d) => ({ typ: "entwurf", entwurf: d.entwuerfe[0]?.id || "", sek: 60 })], design: ["Design", (d) => ({ typ: "design", nr: d.designs[0]?.id || "", sek: 60 })],
    szene: ["Szene ohne Vorschau", (d) => ({ typ: "szene", szene: d.szenen[0]?.id || "", sek: 60 })], zufall: ["Zufälliger Liebling", () => ({ typ: "zufall", sek: 300 })], aus: ["Ausschalten", () => ({ typ: "aus" })],
  };
  const QUELLE = { entwurf: "entwuerfe", design: "designs", szene: "szenen" };
  const FELD = { entwurf: "entwurf", design: "nr", szene: "szene" };
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const heute = () => iso(new Date());
  function naechster(monat, tag) { const d = new Date(), z = new Date(d.getFullYear(), monat - 1, tag); if (iso(z) < iso(d)) z.setFullYear(z.getFullYear() + 1); return iso(z); }
  const aus = { an: false, art: "einmal", datum: "", uhr: "20:00", tage: [], trotz: false };
  const VORLAGEN = [
    ["🎆", "Silvester", "Countdown bis Mitternacht, Feuerwerk und die neue Jahreszahl", () => ({ name: "Silvester", plan: { an: true, art: "einmal", datum: naechster(12, 31), uhr: "23:30", tage: [], trotz: true }, schritte: [text("Guten Rutsch", { hinter: "sterne", sek: 300 }),
      { typ: "countdown", ziel: "00:00", farbe: GOLD, danach: "{jahr}" }, effekt("feuerwerk", 120), text("{jahr}", { farbe: WEISS, hinter: "feuerwerk", sek: 600 }), text("Frohes neues Jahr", { hinter: "konfetti", lauf: true, sek: 600 }), text("{jahr}", { hinter: "goldregen", sek: 3600 }), { typ: "aus" }] })],
    ["🎂", "Geburtstag", "Glückwunsch mit Konfetti, Herzen und Feuerwerk", () => ({ name: "Geburtstag", wiederholen: true, schritte: [text("Happy Birthday", { hinter: "konfetti", farbe: WEISS }), effekt("feuerwerk", 45), text("Alles Gute", { farbe: "#ff5096", hinter: "herzen" }), effekt("konfetti", 45)] })],
    ["🎄", "Advent", "Tage bis Weihnachten, Schnee und die Uhr", () => ({ name: "Advent", wiederholen: true, plan: { ...aus, art: "taeglich", uhr: "17:00" }, schritte: [{ typ: "tage", ziel: naechster(12, 24), text: "bis Weihnachten", farbe: "#ff3c28", hinter: "schnee", sek: 120 }, effekt("schnee", 300), { typ: "uhr", farbe: GOLD, hinter: "schnee", sek: 300 }] })],
    ["🕗", "Uhr und Wetter", "Uhrzeit und Temperatur im Wechsel", () => ({ name: "Uhr und Wetter", wiederholen: true, schritte: [{ typ: "uhr", farbe: GOLD, hinter: "", sek: 600 }, { typ: "wetter", sek: 120 }] })],
    ["💖", "Lieblinge im Wechsel", "Alle paar Minuten ein anderer Liebling", () => ({ name: "Lieblinge im Wechsel", wiederholen: true, schritte: [{ typ: "zufall", sek: 600 }] })],
    ["🪩", "Party", "Bunte Animationen im Wechsel", () => ({ name: "Party", wiederholen: true, schritte: [effekt("regenbogen", 120), text("Party", { farbe: WEISS, hinter: "konfetti" }), effekt("feuerwerk", 120), effekt("konfetti", 120)] })],
    ["💌", "Liebesgruß", "Dein Text vor schwebenden Herzen", () => ({ name: "Liebesgruß", schritte: [effekt("herzen", 30), text("Ich ❤ dich", { farbe: "#ff3c64", hinter: "herzen", sek: 600 })] })],
    ["🌙", "Gute Nacht", "Sternenhimmel, danach geht der Vorhang aus", () => ({ name: "Gute Nacht", plan: { ...aus, art: "taeglich", uhr: "22:30" }, schritte: [text("Gute Nacht", { farbe: "#9bbcff", hinter: "sterne" }), effekt("sterne", 1800), { typ: "aus" }] })],
    ["🔔", "Durchsage", "Wort für Wort, zum Beispiel „Essen ist fertig“", () => ({ name: "Essen ist fertig", schritte: [text("Essen ist fertig", { lauf: true, sek: 120 }), { typ: "aus" }] })],
    ["➕", "Leer beginnen", "Alles selbst zusammenstellen", () => ({ name: "", schritte: [] })],
  ];
  const DAUERN = [30, 60, 120, 300, 600, 1800, 3600, 7200, 14400];
  const lang = (s) => s < 60 ? `${s} Sekunden` : s === 60 ? "1 Minute" : s < 3600 ? `${s / 60} Minuten` : s === 3600 ? "1 Stunde" : `${s / 3600} Stunden`;
  const wann = (s) => new Date(s).toLocaleString("de-DE", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  const lesen = (s) => Uint8ClampedArray.from(atob(s), (c) => c.charCodeAt(0));
  const STIL = `
:host { display: block; box-sizing: border-box; color: #e6edf6; font: 16px/1.45 Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color-scheme: dark; --blau: #3b82f6; --tuerkis: #2dd4bf; --leise: #a9b6c6; --rand: #2b3646; --panel: #131a24; --tief: #0a0d12; }
* { box-sizing: border-box; } [hidden] { display: none !important; } h2, h3, p { margin: 0; } h2 { font-size: 1.05rem; } h3 { font-size: 1rem; } p, small { color: var(--leise); }
button, input, select { font: inherit; color: inherit; } button { cursor: pointer; } button:disabled { opacity: .4; cursor: default; }
:focus-visible { outline: 2px solid var(--tuerkis); outline-offset: 2px; }
.alles, .ed { display: grid; gap: 16px; grid-template-columns: minmax(0, 1fr); }
input:not([type=checkbox]):not([type=color]), select { width: 100%; min-width: 0; min-height: 46px; padding: 0 12px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; }
input[type=color] { width: 100%; min-width: 56px; height: 46px; padding: 4px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; }
input[type=checkbox] { width: 22px; height: 22px; accent-color: var(--tuerkis); }
.suchwahl { display: grid; gap: 6px; grid-template-columns: minmax(0, 1fr); } label { display: grid; grid-template-columns: minmax(0, 1fr); gap: 5px; min-width: 0; color: var(--leise); font-size: .88rem; } label.ja { display: flex; align-items: center; gap: 10px; min-height: 44px; color: inherit; font-size: 1rem; }
.kasten { display: grid; gap: 12px; grid-template-columns: minmax(0, 1fr); padding: 14px; background: var(--panel); border: 1px solid var(--rand); border-radius: 14px; } .kasten.lauf { border-color: var(--tuerkis); }
.reihe { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; } .reihe > .weit { flex: 1; min-width: 140px; }
.knopf { min-height: 44px; padding: 0 16px; white-space: nowrap; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .knopf:hover:enabled { border-color: var(--blau); }
.knopf.haupt { background: #2563eb; border-color: #2563eb; color: #fff; font-weight: 600; } .knopf.rund { width: 44px; padding: 0; } .knopf.weg { color: #fca5a5; }
.vorlagen { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 10px; }
.vorlage { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 0 12px; align-items: center; padding: 12px; text-align: left; background: var(--panel); border: 1px solid var(--rand); border-radius: 14px; } .vorlage:hover { border-color: var(--blau); }
.vorlage span { grid-row: span 2; font-size: 1.7rem; } .vorlage b { align-self: end; } .vorlage small { align-self: start; line-height: 1.3; }
.schritt { display: grid; gap: 12px; grid-template-columns: 150px minmax(0, 1fr); align-items: start; } .schritt canvas, .gross canvas { display: block; width: 100%; background: #07090d; border: 1px solid var(--rand); border-radius: 8px; }
.kopf { display: flex; align-items: center; gap: 8px; grid-column: 1 / -1; } .kopf h3 { flex: 1; } .kopf .nr { display: grid; place-items: center; width: 28px; height: 28px; border-radius: 50%; background: var(--tuerkis); color: #0e1116; font-weight: 700; font-size: .9rem; }
.felder { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); align-items: end; } .felder .ganz { grid-column: 1 / -1; }
.gross { max-width: 520px; width: 100%; margin: 0 auto; } .tage { display: flex; flex-wrap: wrap; gap: 6px; } .tage button { min-width: 44px; min-height: 44px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .tage button[aria-pressed=true] { background: var(--tuerkis); color: #0e1116; font-weight: 600; }
.meldung { position: fixed; pointer-events: none; z-index: 9; left: 16px; right: 16px; bottom: calc(92px + env(safe-area-inset-bottom)); max-width: 480px; margin: 0 auto; padding: 10px 14px; color: #ccfbf1; background: #0f2f2c; border: 1px solid var(--tuerkis); border-radius: 10px; } .meldung.schlecht { color: #fecaca; background: #3b1d1d; border-color: #f87171; }
@media (max-width: 520px) { .schritt { grid-template-columns: minmax(0, 1fr); } .schritt > canvas { max-width: 220px; } }
`;
  function malen(c, px) {
    const g = c.getContext("2d");
    g.fillStyle = "#07090d";
    g.fillRect(0, 0, c.width, c.height);
    for (let y = 0; y < H; y++) for (let x = 0; x < B; x++) {
      const i = (y * B + x) * 3, an = px && px[i] + px[i + 1] + px[i + 2] > 24;
      g.fillStyle = an ? `rgb(${px[i]},${px[i + 1]},${px[i + 2]})` : "#161c26";
      g.beginPath();
      g.arc((x + 0.5) * P, (y + 0.5) * P, P * 0.38, 0, 7);
      g.fill();
    }
  }
  const leinwand = (name) => { const c = el("canvas", { width: B * P, height: H * P, role: "img", "aria-label": name }); malen(c, null); return c; };

  class Ablaeufe extends HTMLElement {
    connectedCallback() {
      if (!this._f) this._bauen();
      this._uhr = setInterval(() => { if (!document.hidden && !this._a) this._holen(); }, 10000);
      this._takt = setInterval(() => this._bewegen(), 100);
      if (this._api) this._holen();
    }
    disconnectedCallback() { clearInterval(this._uhr); clearInterval(this._takt); clearTimeout(this._bald); }
    set api(f) { const erst = !this._api; this._api = f; if (erst && this._f && this.isConnected) this._holen(); }
    async _befehl(d) {
      try { return await this._api(d); } catch (e) { this._sagen(e?.message || "Keine Verbindung.", true); return null; }
    }
    _sagen(t, schlecht = false) {
      const m = this._f.meldung;
      m.textContent = t; m.hidden = false; m.classList.toggle("schlecht", schlecht);
      clearTimeout(this._weg); this._weg = setTimeout(() => { m.hidden = true; }, 5000);
    }
    async _holen() { const d = await this._befehl({ aktion: "liste" }); if (d) this._stand(d); }
    _stand(d) { const neu = JSON.stringify(d); this._d = d; if (this._a || neu === this._alt) return; this._alt = neu; this._liste(); }

    // ----- Übersicht
    _planText(a) {
      const p = a.plan, z = a.naechster ? ` · nächstes Mal ${wann(a.naechster)}` : "";
      return !p.an ? "Startet nur von Hand" : (p.art === "taeglich" ? (p.tage.length && p.tage.length < 7 ? "An ausgewählten Tagen" : "Jeden Tag") : p.art === "jaehrlich" ? "Jedes Jahr" : "Einmal") + (p.trotz ? ", auch gegen den Zeitplan" : "") + z;
    }
    _liste() {
      const d = this._d, f = this._f;
      const tun = async (befehl, t) => { const r = await this._befehl(befehl); if (r) { this._alt = ""; this._stand(r); this._sagen(t); } };
      const l = d.laeuft, la = l && d.ablaeufe.find((a) => a.id === l.id);
      f.alles.replaceChildren(...[
        d.senden ? null : el("p", { textContent: "Das Senden an den Vorhang ist noch nicht eingerichtet. Zusammenstellen und ansehen geht schon." }),
        l ? el("section", { className: "kasten lauf" }, el("div", { className: "reihe" }, el("div", { className: "weit" }, el("h2", { textContent: `Läuft: ${l.name}` }), el("p", { textContent: la ? `Schritt ${l.schritt + 1} von ${la.schritte.length}: ${this._titel(la.schritte[l.schritt])}` : "" })),
          el("button", { type: "button", className: "knopf", textContent: "Ablauf beenden", onclick: () => tun({ aktion: "stoppen" }, "Ablauf beendet. Das letzte Bild bleibt stehen.") }))) : null,
        d.meldung ? el("p", { role: "status", textContent: d.meldung }) : null,
        d.ablaeufe.length ? el("h2", { textContent: "Deine Abläufe" }) : null,
        ...d.ablaeufe.map((a) => {
          const weg = el("button", { type: "button", className: "knopf weg", textContent: "Löschen", hidden: !a.mein, onclick: () => {
            if (weg.dataset.sicher) return tun({ aktion: "loeschen", id: a.id }, `„${a.name}“ gelöscht.`);
            weg.dataset.sicher = "1"; weg.textContent = "Wirklich löschen?"; setTimeout(() => { delete weg.dataset.sicher; weg.textContent = "Löschen"; }, 4000);
          } });
          return el("section", { className: "kasten" }, el("div", {}, el("h2", { textContent: a.name }), el("p", { textContent: this._planText(a) }), el("small", { textContent: a.schritte.map((s) => this._titel(s)).join(" · ") + (a.wiederholen ? " · von vorn" : "") })),
            el("div", { className: "reihe" }, el("button", { type: "button", className: "knopf haupt", disabled: !d.senden, textContent: "Jetzt starten", onclick: () => tun({ aktion: "starten", id: a.id }, `„${a.name}“ startet in ein paar Sekunden.`) }),
              el("button", { type: "button", className: "knopf", textContent: a.mein ? "Bearbeiten" : "Kopie bearbeiten", onclick: () => this._oeffnen(structuredClone(a)) }), weg));
        }),
        el("h2", { textContent: "Neuer Ablauf" }),
        el("div", { className: "vorlagen" }, VORLAGEN.map(([z, t, u, m]) => el("button", { type: "button", className: "vorlage", onclick: () => this._oeffnen({ id: "", wiederholen: false, plan: { ...aus }, ...m() }) }, el("span", { "aria-hidden": "true", textContent: z }), el("b", { textContent: t }), el("small", { textContent: u })))),
      ].filter(Boolean));
    }
    _titel(s) {
      const quelle = QUELLE[s.typ], name = quelle && this._d[quelle].find((x) => x.id === s[FELD[s.typ]])?.name;
      return s.typ === "text" ? `„${s.text}“` : s.typ === "countdown" ? `Countdown bis ${s.ziel}` : s.typ === "effekt" ? this._d.effekte.find((e) => e.id === s.effekt)?.titel || "Animation" : name || TYPEN[s.typ][0];
    }

    // ----- Bearbeiten
    _oeffnen(a) {
      this._a = { id: a.id, name: a.name, wiederholen: a.wiederholen, schritte: a.schritte, plan: a.plan };
      this._filme = [];
      this._editor();
      this.scrollIntoView?.({ block: "start" });
    }
    _zu() { this._a = null; this._spielt = null; this._alt = ""; this._holen(); }
    _neu() { this._spielt = null; this._editor(); }
    _vorschauBald() { clearTimeout(this._bald); this._bald = setTimeout(() => this._vorschau(), 400); }
    async _vorschau() {
      const a = this._a;
      if (!a) return;
      const nr = this._vnr = (this._vnr || 0) + 1, gut = a.schritte.map((s) => this._fertig(s)), schritte = a.schritte.filter((_, i) => gut[i]);
      if (!schritte.length) return;
      try {
        const d = await this._api({ aktion: "vorschau", ablauf: { ...a, name: a.name.trim() || "x", schritte, plan: a.plan.an && a.plan.art !== "taeglich" && !a.plan.datum ? { ...a.plan, an: false } : a.plan } });
        if (nr !== this._vnr || this._a !== a) return;
        let k = 0;
        this._filme = gut.map((g) => g ? d.schritte[k++] : {}).map((x, i) => this._film(a.schritte[i], x));
      } catch { /* die Vorschau ist nur eine Hilfe, Speichern nennt den Fehler */ }
    }
    _film(s, x) {
      if (x?.bilder) return x.bilder.map((b) => ({ ms: s.typ === "countdown" && b.ms > 1000 ? 1200 : b.ms, px: lesen(b.rgb) }));
      if (s.typ === "aus") return [{ ms: 1000, px: null }];
      return this._fremderFilm(s);
    }
    _fremderFilm(s) { // eigene Bilder und Fan-Designs holt, wer die Karte einbaut
      const k = s.typ + (s.entwurf || s.nr || ""), c = this._geholt ||= {};
      if (!(k in c)) {
        c[k] = null;
        if (this.bilder && (s.typ === "entwurf" || s.typ === "design")) this.bilder(s.typ, s.entwurf || s.nr).then((b) => { c[k] = b; this._vorschauBald(); }).catch(() => {});
      }
      return c[k];
    }
    _fertig(s) { return s.typ === "text" ? !!s.text.trim() : s.typ === "tage" ? !!s.ziel : s.typ === "countdown" ? !!s.ziel : !FELD[s.typ] || !!s[FELD[s.typ]]; }
    _feld(name, e, ganz) { return el("label", { className: ganz ? "ganz" : "" }, name, e); }
    _wahl(s, k, liste, name) {
      const e = el("select", { "aria-label": name, onchange: () => { s[k] = typeof s[k] === "number" ? Number(e.value) : e.value; this._vorschauBald(); } }, liste.map(([v, t]) => el("option", { value: v, textContent: t })));
      if (!liste.some(([v]) => String(v) === String(s[k]))) e.prepend(el("option", { value: s[k], textContent: s[k] ? "Nicht mehr da" : "Bitte wählen" }));
      e.value = s[k];
      return e;
    }
    /** Auswahl mit Suche darüber, für die vielen Designs. */
    _suchwahl(s, k, liste, name) {
      const wahl = this._wahl(s, k, liste.map((x) => [x.id, x.name]), name), Suche = customElements.get("kira-designs");
      if (liste.length < 13 || !Suche?.finden) return wahl;
      const alle = [...wahl.options], such = liste.map((x) => ({ id: x.id, name: x.name, such: Suche.glatt(`${x.name} ${x.such || ""}`) }));
      const suche = el("input", { type: "search", placeholder: "Suchen, zum Beispiel Hase", "aria-label": name + " suchen", oninput: () => {
        const w = Suche.glatt(suche.value), g = w ? Suche.finden(w, such) : null, t = g?.treffer[0];
        wahl.replaceChildren(...(t ? [...(t.some((x) => x.id === s[k]) ? [] : [el("option", { value: s[k], textContent: !t.length ? "Nichts gefunden" : `${t.length} ${g.fast ? "ähnliche" : "Treffer"}, hier auswählen` })]), ...t.map((x) => el("option", { value: x.id, textContent: x.name }))] : alle));
        wahl.value = s[k];
      } });
      return el("div", { className: "suchwahl" }, suche, wahl);
    }
    _eingabe(s, k, w) { const e = el("input", { ...w, value: s[k], oninput: () => { s[k] = e.value; this._vorschauBald(); } }); return e; }
    _schritt(s, i) {
      const a = this._a, d = this._d, letzter = i === a.schritte.length - 1, felder = [];
      const hinter = () => this._feld("Hintergrund", this._wahl(s, "hinter", [["", "Keiner"], ...d.effekte.map((e) => [e.id, e.titel])], "Hintergrund"));
      const farbe = () => this._feld("Farbe", this._eingabe(s, "farbe", { type: "color" }));
      if (s.typ === "text") felder.push(this._feld("Text", this._eingabe(s, "text", { type: "text", maxLength: 60 }), true), farbe(), hinter(),
        el("label", { className: "ja" }, el("input", { type: "checkbox", checked: s.lauf, onchange: (e) => { s.lauf = e.target.checked; this._vorschauBald(); } }), "Wort für Wort"), el("small", { className: "ganz", textContent: "{jahr}, {datum} und {uhr} werden beim Abspielen ersetzt." }));
      if (s.typ === "countdown") felder.push(this._feld("Bis um", this._eingabe(s, "ziel", { type: "time" })), farbe(), this._feld("Bei null zeigen", this._eingabe(s, "danach", { type: "text", maxLength: 20 }), true), el("small", { className: "ganz", textContent: "Zählt bis zur Uhrzeit, die letzten Sekunden groß. Danach geht es mit dem nächsten Schritt weiter." }));
      if (s.typ === "effekt") felder.push(this._feld("Animation", this._wahl(s, "effekt", d.effekte.map((e) => [e.id, e.titel]), "Animation")));
      if (s.typ === "uhr") felder.push(farbe(), hinter());
      if (s.typ === "tage") felder.push(this._feld("Bis zum", this._eingabe(s, "ziel", { type: "date" })), this._feld("Text dahinter", this._eingabe(s, "text", { type: "text", maxLength: 20 })), farbe(), hinter());
      if (s.typ === "wetter") felder.push(el("small", { className: "ganz", textContent: "Zeigt die Temperatur draußen, dazu Regen, Schnee oder Sterne." }));
      if (s.typ === "zufall") felder.push(el("small", { className: "ganz", textContent: "Nimmt eine deiner Szenen oder Designs mit Herz." }));
      if (QUELLE[s.typ]) felder.push(this._feld(TYPEN[s.typ][0], this._suchwahl(s, FELD[s.typ], d[QUELLE[s.typ]], TYPEN[s.typ][0]), true));
      if ("sek" in s) felder.push(this._feld("Dauer", this._wahl(s, "sek", [...new Set([...DAUERN, ...(s.sek ? [s.sek] : [])])].sort((x, y) => x - y).map((x) => [x, lang(x)]).concat(letzter && !a.wiederholen || !s.sek ? [[0, "Bleibt stehen"]] : []), "Dauer")));
      const ruecken = (n) => { [a.schritte[i], a.schritte[i + n]] = [a.schritte[i + n], a.schritte[i]]; [this._filme[i], this._filme[i + n]] = [this._filme[i + n], this._filme[i]]; this._neu(); this._vorschauBald(); };
      const bild = leinwand(`Vorschau Schritt ${i + 1}`);
      this._bilder[i] = bild;
      return el("section", { className: "kasten schritt" }, el("div", { className: "kopf" }, el("span", { className: "nr", textContent: i + 1 }), el("h3", { textContent: TYPEN[s.typ][0] }),
        el("button", { type: "button", className: "knopf rund", textContent: "↑", disabled: !i, "aria-label": "Nach oben", onclick: () => ruecken(-1) }), el("button", { type: "button", className: "knopf rund", textContent: "↓", disabled: letzter, "aria-label": "Nach unten", onclick: () => ruecken(1) }),
        el("button", { type: "button", className: "knopf rund weg", textContent: "✕", "aria-label": "Schritt entfernen", onclick: () => { a.schritte.splice(i, 1); this._filme.splice(i, 1); this._neu(); } })), bild, el("div", { className: "felder" }, felder));
    }
    _editor() {
      const a = this._a, p = a.plan, d = this._d;
      this._bilder = [];
      const plan = el("section", { className: "kasten" });
      const planen = () => {
        const art = el("select", { "aria-label": "Wie oft", onchange: () => { p.art = art.value; planen(); this._vorschauBald(); } }, [["einmal", "Einmal"], ["taeglich", "Jeden Tag oder Wochentage"], ["jaehrlich", "Jedes Jahr"]].map(([v, t]) => el("option", { value: v, textContent: t })));
        art.value = p.art;
        plan.replaceChildren(el("label", { className: "ja" }, el("input", { type: "checkbox", checked: p.an, onchange: (e) => { p.an = e.target.checked; if (p.an && !p.datum) p.datum = heute(); planen(); this._vorschauBald(); } }), "Von selbst starten"),
          ...(p.an ? [el("div", { className: "felder" }, this._feld("Wie oft", art), p.art === "taeglich" ? null : this._feld("Am", this._eingabe(p, "datum", { type: "date" })), this._feld("Um", this._eingabe(p, "uhr", { type: "time" }))),
            p.art === "taeglich" ? el("div", { className: "tage", role: "group", "aria-label": "Wochentage" }, ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"].map((t, n) => { const an = !p.tage.length || p.tage.includes(n); return el("button", { type: "button", textContent: t, "aria-pressed": String(an), onclick: () => { let x = p.tage.length ? p.tage : [0, 1, 2, 3, 4, 5, 6]; x = x.includes(n) ? x.filter((y) => y !== n) : [...x, n]; p.tage = x.length === 7 || !x.length ? [] : x; planen(); } }); })) : null,
            el("label", { className: "ja" }, el("input", { type: "checkbox", checked: !!p.trotz, onchange: (e) => { p.trotz = e.target.checked; planen(); } }), "Zeitplan ignorieren"),
            el("p", { textContent: p.trotz ? "Ja: Startet immer und bleibt an, auch wenn der Vorhang laut Zeitplan aus sein soll." : "Nein: Startet nur, wenn der Vorhang laut Zeitplan an ist, und endet, wenn der Zeitplan ihn ausschaltet." }),
            el("p", { textContent: "Läuft in Home Assistant, dein Handy oder PC muss nicht an sein." })].filter(Boolean) : [el("p", { textContent: "Startet nur, wenn du auf „Jetzt starten“ drückst." })]));
      };
      planen();
      const dazu = Object.entries(TYPEN).filter(([t]) => !QUELLE[t] || d[QUELLE[t]].length).map(([t, [titel, m]]) => el("button", { type: "button", className: "knopf", textContent: "+ " + titel, disabled: a.schritte.length >= 30, onclick: () => { a.schritte.push(m(d)); this._neu(); this._vorschau(); } }));
      const gross = this._gross = leinwand("Vorschau des ganzen Ablaufs"), sagt = this._sagt = el("p", { textContent: "Zeigt alle Schritte im Zeitraffer." });
      const name = el("input", { type: "text", maxLength: 40, placeholder: "Name des Ablaufs", value: a.name, "aria-label": "Name des Ablaufs", oninput: () => { a.name = name.value; } });
      this._f.alles.replaceChildren(el("div", { className: "ed" }, el("div", { className: "reihe" }, el("div", { className: "weit" }, name), el("button", { type: "button", className: "knopf", textContent: "Zurück", onclick: () => this._zu() }), el("button", { type: "button", className: "knopf haupt", textContent: "Speichern", onclick: () => this._speichern() })),
        el("section", { className: "kasten" }, el("div", { className: "gross" }, gross), el("div", { className: "reihe" }, el("button", { type: "button", className: "knopf", textContent: "Vorschau abspielen", disabled: !a.schritte.length, onclick: () => { this._spielt = { nr: 0, seit: performance.now() }; } }), sagt)),
        a.schritte.map((s, i) => this._schritt(s, i)),
        el("h2", { textContent: "Schritt hinzufügen" }), el("div", { className: "reihe" }, dazu),
        el("label", { className: "ja" }, el("input", { type: "checkbox", checked: a.wiederholen, onchange: (e) => { a.wiederholen = e.target.checked; } }), "Danach von vorn beginnen"), plan));
      if (!this._filme.length) this._vorschau();
    }
    async _speichern() {
      const a = this._a;
      if (!a.name.trim()) return this._sagen("Gib dem Ablauf bitte einen Namen.", true);
      if (!a.schritte.length) return this._sagen("Füge bitte mindestens einen Schritt hinzu.", true);
      const r = await this._befehl({ aktion: "speichern", ablauf: a });
      if (!r) return;
      this._a = null; this._alt = ""; this._stand(r);
      const n = r.ablaeufe.find((x) => x.id === r.id)?.naechster;
      this._sagen(n ? `Gespeichert. Startet ${wann(n)} Uhr.` : "Gespeichert.");
      this.scrollIntoView?.({ block: "start" });
    }
    _bewegen() {
      if (!this._a || document.hidden) return;
      const t = performance.now(), ruhig = matchMedia("(prefers-reduced-motion: reduce)").matches;
      const punkt = (film, seit) => {
        if (!film?.length) return null;
        let rest = seit % film.reduce((s, b) => s + b.ms, 0), nr = 0;
        while (rest >= film[nr].ms && nr < film.length - 1) rest -= film[nr++].ms;
        return film[nr].px;
      };
      this._bilder.forEach((c, i) => { const px = punkt(this._filme[i], ruhig ? 0 : t); if (px !== c._px) { c._px = px; malen(c, px); } });
      const s = this._spielt, a = this._a;
      if (!s) { const px = punkt(this._filme[0], ruhig ? 0 : t); if (px !== this._gross._px) { this._gross._px = px; malen(this._gross, px); } return; }
      const film = this._filme[s.nr], dauer = a.schritte[s.nr]?.typ === "countdown" ? film?.reduce((x, b) => x + b.ms, 0) || 3000 : 4000;
      if (t - s.seit > dauer) { s.nr++; s.seit = t; }
      if (s.nr >= a.schritte.length) { this._spielt = null; this._sagt.textContent = "Zeigt alle Schritte im Zeitraffer."; return; }
      this._sagt.textContent = `Schritt ${s.nr + 1} von ${a.schritte.length}: ${this._titel(a.schritte[s.nr])}`;
      const px = punkt(this._filme[s.nr], t - s.seit);
      if (px !== this._gross._px) { this._gross._px = px; malen(this._gross, px); }
    }
    _bauen() {
      const f = this._f = { meldung: el("div", { className: "meldung", role: "status", hidden: true }), alles: el("div", { className: "alles" }) };
      this.attachShadow({ mode: "open" }).append(el("style", { textContent: STIL }), f.meldung, f.alles);
    }
  }
  customElements.define("kira-ablaeufe", Ablaeufe);

  // Bilder zu eigenen Entwürfen und Fan-Designs. „ruf“ schickt einen Befehl an designer oder designs
  window.kiraVorhangBilder = (ruf) => async (typ, nr) => {
    if (typ === "entwurf") return (await ruf("designer", { aktion: "lesen", id: nr })).entwurf.bilder.map((b) => ({ ms: b.ms, px: lesen(b.rgb) }));
    const b64 = (await ruf("designs", { aktion: "bilder", nrn: [nr] })).bilder[nr], bild = new Image();
    bild.src = "data:image/png;base64," + b64;
    await bild.decode();
    const c = el("canvas", { width: B, height: H }).getContext("2d");
    c.drawImage(bild, 0, 0, B, H);
    const d = c.getImageData(0, 0, B, H).data, px = new Uint8ClampedArray(B * H * 3);
    for (let i = 0; i < B * H; i++) px.set(d.subarray(i * 4, i * 4 + 3), i * 3);
    return [{ ms: 1000, px }];
  };

  // Karte für das Dashboard in Home Assistant
  class Karte extends HTMLElement {
    setConfig(c) {
      if (c.rand) this.style.cssText = "display:block;box-sizing:border-box;width:100%;max-width:932px;margin:0 auto;padding:20px 16px"; // für Ansichten mit nur dieser Karte
    }
    set hass(h) {
      this._hass = h;
      if (this._d) return;
      const ruf = (was, d) => this._hass.callWS({ type: "kiraportal/" + was, anfrage: d });
      this._d = el("kira-ablaeufe");
      this._d.api = (d) => ruf("ablaeufe", d);
      this._d.bilder = window.kiraVorhangBilder(ruf);
      this.append(this._d);
    }
    getCardSize() { return 14; }
    getGridOptions() { return { columns: "full" }; }
  }
  customElements.define("kiraportal-ablaeufe", Karte);
  (window.customCards = window.customCards || []).push({ type: "kiraportal-ablaeufe", name: "KiraPortal Abläufe", description: "Countdown, Uhr, Text und Animationen für den Lichtvorhang" });
})();
