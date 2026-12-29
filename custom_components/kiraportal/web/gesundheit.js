// Gesundheit+: Tabletten, Bedarf, Messwerte, Blutwerte und Schmerz-Tagebuch der angemeldeten Person. Gerechnet und erinnert wird in Home Assistant.
(() => {
  if (customElements.get("kira-gesundheit")) return;
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith("on") ? e.addEventListener(n.slice(2), v) : n in e && n !== "list" ? e[n] = v : e.setAttribute(n, v);
    e.append(...k.flat().filter((x) => x != null));
    return e;
  };
  const svg = (tag, w = {}, ...k) => {
    const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [n, v] of Object.entries(w)) n.startsWith("on") ? e.addEventListener(n.slice(2), v) : e.setAttribute(n, v);
    e.append(...k);
    return e;
  };
  const uhr = (d) => new Date(d).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  const tagKurz = (d) => new Date(d).toLocaleDateString("de-DE", { day: "numeric", month: "short" });
  const zahl = (x, n = 1) => x.toLocaleString("de-DE", { maximumFractionDigits: n });
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const wannText = (d) => { const heute = iso(new Date()), t = new Date(d); return (iso(t) === heute ? "heute" : tagKurz(t)) + ", " + uhr(t); };
  const mal = (n, eins, viele) => `${n} ${n === 1 ? eins : viele}`;
  // Zustand einer Einnahme: Zeichen, Text und Klasse. Farbe steht nie allein
  const STATUS = { due: ["!", "Jetzt fällig", "jetzt"], snoozed: ["↻", "Verschoben", "jetzt"], bereit: ["○", "Kannst du schon nehmen", ""], spaeter: ["○", "Später", ""], taken: ["✓", "Genommen", "gut"], missed: ["✕", "Verpasst", "schlecht"], skipped: ["–", "Ausgelassen", "leise"] };
  const OFFEN = new Set(["due", "snoozed", "bereit"]);
  const STUFEN = { underweight: "Untergewicht", normal: "Normal", overweight: "Übergewicht", obese_1: "Adipositas Grad I", obese_2: "Adipositas Grad II", obese_3: "Adipositas Grad III", optimal: "Optimal", high_normal: "Hoch normal", grade_1: "Hypertonie Grad 1", grade_2: "Hypertonie Grad 2", grade_3: "Hypertonie Grad 3" };
  const FELD = { systolic: "Oberer Wert", diastolic: "Unterer Wert", pulse: "Puls" };
  const ZUSATZ = { fasting: "nüchtern", after_meal: "nach dem Essen" };
  const REIHE = ["#3b82f6", "#d97706"];
  const BLUT = { blood_glucose: "Blutzucker", ketone: "Keton", uric_acid: "Harnsäure", cholesterol: "Cholesterin", hemoglobin: "Hämoglobin", hematocrit: "Hämatokrit" };
  const GERAET = { bereit: "Bereit", verbinde: "Verbindet sich gerade", liest: "Liest gerade die Messungen", fehler: "Das letzte Auslesen hat nicht geklappt", uhr_falsch: "Die Uhr am Gerät geht falsch. Stell sie bitte richtig." };
  const ZIEL = { "mg/dL": [70, 180], "mmol/L": [3.9, 10] }; // Zielbereich für Blutzucker bei Diabetes, wie in Gesundheit+
  // Blutzucker steht immer in beiden Einheiten, vorne die des Sensors. 18,0156 mg/dL sind 1 mmol/L, wie in Home Assistant
  const MMOL = 18.0156;
  const wertZahl = (key, w, einheit) => key !== "blood_glucose" ? zahl(w) : einheit === "mg/dL" ? zahl(w, 0) : w.toLocaleString("de-DE", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const zweit = (key, w, einheit) => key !== "blood_glucose" || w == null ? "" : einheit === "mg/dL" ? `${wertZahl(key, w / MMOL, "mmol/L")} mmol/L` : einheit === "mmol/L" ? `${wertZahl(key, w * MMOL, "mg/dL")} mg/dL` : "";
  const klein = (text) => text ? el("small", { textContent: text }) : null;
  const ZEITRAUM = [[30, "30 Tage"], [90, "3 Monate"], [365, "1 Jahr"]];

  // Körper von vorn: links im Bild ist die rechte Körperseite
  const MITTE = { hals: [[108, 76], [132, 76], [134, 92], [106, 92]], brust: [[88, 96], [152, 96], [150, 158], [90, 158]], bauch: [[90, 162], [150, 162], [148, 214], [92, 214]], becken: [[90, 218], [150, 218], [156, 254], [84, 254]] };
  const SEITE = { schulter: [[54, 102], [84, 96], [88, 130], [58, 128]], oberarm: [[58, 134], [88, 136], [80, 194], [54, 190]], unterarm: [[54, 198], [80, 202], [70, 264], [46, 258]], hand: [[45, 268], [70, 274], [66, 306], [40, 300]], oberschenkel: [[86, 258], [119, 258], [116, 352], [88, 352]], knie: [[88, 356], [116, 356], [116, 388], [90, 388]], unterschenkel: [[90, 392], [116, 392], [112, 482], [94, 482]], fuss: [[92, 486], [116, 486], [118, 510], [82, 510]] };
  const gross = (s) => s[0].toUpperCase() + s.slice(1).replace("fuss", "fuß");
  const pfad = (p) => "M" + p.map((x) => x.join(" ")).join("L") + "Z";
  const REGIONEN = { kopf: ["Kopf", "M94 42a26 32 0 1 0 52 0a26 32 0 1 0 -52 0Z"] };
  for (const [k, p] of Object.entries(MITTE)) REGIONEN[k] = [gross(k), pfad(p)];
  for (const [k, p] of Object.entries(SEITE)) {
    const n = k === "fuss" ? "Fuß" : gross(k);
    REGIONEN[k + "-r"] = [n + " rechts", pfad(p)];
    REGIONEN[k + "-l"] = [n + " links", pfad(p.map(([x, y]) => [240 - x, y]))];
  }
  const regionName = (k) => REGIONEN[k]?.[0] || k;
  const schmerzFarbe = (n) => n ? `color-mix(in srgb, #ef4444 ${20 + n * 8}%, #263345)` : "#263345";

  const STIL = `
:host { display: block; overflow-x: clip; width: 100%; color: #e6edf6; font: 16px/1.45 Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color-scheme: dark; --blau: #3b82f6; --tuerkis: #2dd4bf; --leise: #a9b6c6; --rand: #2b3646; --panel: #131a24; --tief: #0a0d12; --rot: #f87171; }
* { box-sizing: border-box; } [hidden] { display: none !important; } h2, h3, p, ul { margin: 0; padding: 0; } h2 { font-size: 1.1rem; } h3 { font-size: 1rem; } p, small { color: var(--leise); font-size: .9rem; } ul { list-style: none; }
button, input, textarea { font: inherit; color: inherit; } button { cursor: pointer; } button:disabled { opacity: .5; cursor: default; } :focus-visible { outline: 2px solid var(--tuerkis); outline-offset: 2px; }
.karte { display: grid; gap: 12px; grid-template-columns: minmax(0, 1fr); padding: 18px; background: var(--panel); border: 1px solid var(--rand); border-radius: 14px; }
.kopf { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 12px; }
.knopf { min-height: 44px; padding: 0 14px; white-space: nowrap; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .knopf:hover:enabled { border-color: var(--blau); } .knopf.haupt { background: #2563eb; border-color: #2563eb; color: #fff; font-weight: 600; } .knopf.sicher { background: #b91c1c; border-color: #ef4444; color: #fff; }
.zeit { padding-top: 12px; border-top: 1px solid var(--rand); } .zeit:first-of-type { padding-top: 0; border-top: 0; }
.dose { display: grid; grid-template-columns: 28px minmax(0, 1fr); gap: 2px 12px; padding: 10px 0; } .dose > i { grid-row: span 2; display: grid; place-items: center; width: 28px; height: 28px; font-style: normal; font-weight: 700; color: var(--leise); border: 1px solid var(--rand); border-radius: 50%; }
.dose b, .dose small { overflow-wrap: anywhere; } .dose small { white-space: pre-line; } .jetzt > i { color: #0e1116; background: #fbbf24; border-color: #fbbf24; } .gut > i { color: #0e1116; background: var(--tuerkis); border-color: var(--tuerkis); } .schlecht > i { color: var(--rot); border-color: var(--rot); } .leise b { color: var(--leise); }
.tun { grid-column: 2; display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
.woche { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px; } .woche li { display: grid; gap: 2px; justify-items: center; padding: 8px 2px; font-variant-numeric: tabular-nums; border: 1px solid var(--rand); border-radius: 10px; } .woche small { font-size: .8rem; } .woche .weg b { color: var(--rot); } @media (max-width: 480px) { .woche { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
.posten { padding: 12px 0; border-top: 1px solid var(--rand); display: grid; gap: 8px; grid-template-columns: minmax(0, 1fr); } .posten .kopf > div { flex: 1 1 150px; min-width: 0; } .posten b, .posten small { display: block; overflow-wrap: anywhere; } .posten small.warnung { color: #fbbf24; }
.einnahmen { display: flex; flex-wrap: wrap; gap: 8px; } .einnahmen span { display: inline-flex; align-items: center; gap: 4px; padding-left: 12px; background: var(--tief); border: 1px solid var(--rand); border-radius: 99px; } .einnahmen button { min-width: 44px; min-height: 40px; padding: 0 12px; white-space: nowrap; background: none; border: 0; border-radius: 99px; color: var(--leise); } .einnahmen button.sicher { background: #b91c1c; color: #fff; }
.werte { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 12px; } .werte span { white-space: nowrap; } .werte b { font-size: 2rem; line-height: 1.2; font-weight: 600; }
.wahl { display: flex; flex-wrap: wrap; gap: 4px; padding: 4px; background: var(--tief); border: 1px solid var(--rand); border-radius: 12px; } .wahl button { flex: 1; min-height: 40px; padding: 0 6px; white-space: nowrap; color: var(--leise); background: none; border: 0; border-radius: 9px; } .wahl button[aria-pressed=true] { color: #0e1116; font-weight: 600; background: var(--tuerkis); }
.bild { position: relative; } .bild svg { display: block; width: 100%; height: auto; touch-action: pan-y; } .bild text { fill: var(--leise); font-size: 12px; } .tipp { position: absolute; top: 0; padding: 6px 10px; pointer-events: none; white-space: nowrap; font-size: .85rem; background: var(--tief); border: 1px solid var(--rand); border-radius: 8px; } .tipp b { display: block; }
.legende { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: .85rem; color: var(--leise); } .legende i { display: inline-block; width: 14px; height: 3px; margin-right: 6px; vertical-align: middle; border-radius: 2px; }
details summary { min-height: 44px; display: flex; align-items: center; color: var(--leise); cursor: pointer; } summary::before { content: "›"; width: 18px; font-size: 1.3rem; line-height: 1; } details[open] > summary::before { transform: rotate(90deg); transform-origin: 4px 60%; } details table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; font-size: .9rem; } td, th { padding: 6px 4px; text-align: right; border-top: 1px solid var(--rand); } td:first-child, th:first-child { text-align: left; } th { color: var(--leise); font-weight: 500; }
form { display: flex; flex-wrap: wrap; align-items: end; gap: 10px; } label { flex: 1 1 110px; display: grid; grid-template-columns: minmax(0, 1fr); gap: 5px; min-width: 0; color: var(--leise); font-size: .88rem; }
input:not([type=range]), textarea { width: 100%; min-width: 0; min-height: 46px; padding: 10px 12px; color: #e6edf6; font-size: 1rem; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } input[type=range] { width: 100%; height: 44px; accent-color: var(--tuerkis); }
.tagebuch { display: grid; grid-template-columns: 150px minmax(0, 1fr); gap: 16px; } .tagebuch > div { display: grid; gap: 12px; align-content: start; grid-template-columns: minmax(0, 1fr); } .koerper { width: 100%; max-height: 380px; } .koerper path { cursor: pointer; stroke: var(--panel); stroke-width: 2; } .koerper path[aria-pressed=true] { stroke: #fff; stroke-width: 3; } .koerper path:focus-visible { outline: none; stroke: var(--tuerkis); stroke-width: 4; }
.marken { display: flex; flex-wrap: wrap; gap: 6px; } .marken button, .marken span { min-height: 36px; display: inline-flex; align-items: center; padding: 0 12px; font-size: .9rem; white-space: nowrap; background: var(--tief); border: 1px solid var(--rand); border-radius: 99px; } .marken button[aria-pressed=true] { border-color: var(--tuerkis); }
.rueck li { padding: 10px 0; border-top: 1px solid var(--rand); display: grid; grid-template-columns: minmax(0, 1fr); gap: 6px; } .rueck p { overflow-wrap: anywhere; white-space: pre-line; }
.zahlen { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 8px; margin: 0; } .zahlen div { padding: 8px 12px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .zahlen dt { font-size: .85rem; color: var(--leise); } .zahlen small, .messungen span small { display: block; font-weight: 400; } .zahlen dd { margin: 0; font-weight: 600; font-variant-numeric: tabular-nums; }
.leerwert { border-top: 1px solid var(--rand); } .leerwert > summary { gap: 6px; min-height: 52px; color: inherit; } .leerwert b { flex: 1; font-weight: 600; } .leerwert form { padding: 2px 0 14px; } .kurz { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 8px; } .kurz li { display: grid; grid-template-columns: minmax(0, 1fr); align-content: start; padding: 10px 12px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .kurz b { font-size: 1.15rem; }
.messungen li { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; align-items: center; gap: 10px; padding: 8px 0; border-top: 1px solid var(--rand); } .messungen b, .messungen small { display: block; } .messungen span { text-align: right; font-weight: 600; white-space: nowrap; font-variant-numeric: tabular-nums; } .messungen .aus b, .messungen .aus span { font-weight: 400; color: var(--leise); } .messungen .aus span { text-decoration: line-through; } .messungen .knopf { min-width: 44px; padding: 0 12px; }
.leer { grid-column: 1 / -1; padding: 32px 16px; text-align: center; }
.meldung { position: fixed; pointer-events: none; z-index: 9; left: 16px; right: 16px; bottom: calc(92px + env(safe-area-inset-bottom)); max-width: 480px; margin: 0 auto; padding: 10px 14px; color: #ccfbf1; font-size: 1rem; background: #0f2f2c; border: 1px solid var(--tuerkis); border-radius: 10px; } .meldung.schlecht { color: #fecaca; background: #3b1d1d; border-color: #f87171; }
@media (max-width: 420px) { .tagebuch { grid-template-columns: 120px minmax(0, 1fr); gap: 12px; } }
`;

  class Gesundheit extends HTMLElement {
    constructor() {
      super();
      this._alles = el("div", { className: "alles" });
      this._meldung = el("p", { className: "meldung", role: "status", hidden: true });
      this.attachShadow({ mode: "open" }).append(el("style", { textContent: STIL + window.kiraMedikamente.STIL }), this._alles, this._meldung);
      this._teile = {};
      this._medis = window.kiraMedikamente({
        el, uhr, wannText, STATUS, OFFEN, wurzel: this.shadowRoot, tun: (b, t) => this._tun(b, t), senden: (b) => this._senden(b), sagen: (t, schlecht) => this._sagen(t, schlecht),
        sicher: (...a) => this._sicher(...a), nehmen: (liste) => this._nehmen(liste), zumPlan: () => this._an.zu("medikationsplan"),
      });
      this._tage = {}; // Messwert -> gewählter Zeitraum
    }
    set daten(d) {
      if (this._laeuft) return; // die Antwort auf den eigenen Befehl ist neuer
      this._setzen(d);
    }
    _setzen(d) {
      this._d = d;
      if (d.fehler) { this._teile = {}; this._an = null; this.bereit?.(null); this._alles.replaceChildren(el("p", { className: "leer", textContent: d.fehler })); return; }
      if (!this._an) {
        this._an = window.kiraAnordnung({ reiter: [{ id: "heute", titel: "Heute" }, { id: "medikamente", titel: "Medikamente" }, { id: "medikationsplan", titel: "Medikationsplan" }, { id: "messwerte", titel: "Messwerte" }, { id: "tagebuch", titel: "Tagebuch" }], min: 400, ...this.anordnung });
        this._alles.replaceChildren(this._an.feld);
        this.bereit?.(this._an);
      }
      const woche = d.tage.some((t) => t.genommen + t.verpasst + t.ausgelassen);
      this._teil("dosen", d.dosen, () => d.dosen.length || woche ? this._dosen(d.dosen) : null);
      this._teil("fragen", d.medikamente, () => d.medikamente ? this._medis.fragen(d.medikamente) : null);
      this._teil("medikamente", [d.medikamente, d.dosen, d.plan?.zeilen, iso(new Date())], () => d.medikamente ? this._medis.liste(d.medikamente, d.dosen, d.plan) : null);
      this._teil("medikationsplan", d.plan && { ...d.plan, stand: d.plan.stand.slice(0, 10) }, () => d.plan ? this._medis.plan(d.plan) : null);
      this._teil("bedarf", d.bedarf, () => this._bedarf(d.bedarf));
      this._teil("woche", d.tage, () => woche ? this._woche(d.tage) : null);
      // Blutwerte ohne einen Wert teilen sich eine Karte, mit dem ersten Wert bekommt jeder seine eigene
      const leer = d.messwerte.filter((m) => m.blut && !m.felder[0].werte.length), voll = d.messwerte.filter((m) => !leer.includes(m));
      for (const m of voll) this._teil("m-" + m.key, m, () => this._messwert(m));
      for (const k of Object.keys(this._teile)) if (k.startsWith("m-") && !voll.some((m) => "m-" + m.key === k)) { this._teile[k].e?.remove(); delete this._teile[k]; }
      const blut = d.messwerte.filter((m) => m.blut && m.felder[0].werte.length);
      this._teil("blut", blut, () => blut.length ? this._blutKurz(blut) : null);
      this._teil("blutleer", [leer, !!d.blut], () => leer.length ? this._blutLeer(leer, !!d.blut) : null);
      this._teil("messungen", d.blut?.messungen, () => d.blut ? this._messungen(d.blut.messungen) : null);
      this._teil("messgeraet", d.blut?.geraete, () => d.blut ? this._messgeraet(d.blut.geraete) : null);
      this._teil("schmerz", [d.schmerz, iso(new Date())], () => this._schmerz(d.schmerz));
      this._ordnen();
    }
    _ordnen() {
      const d = this._d, t = this._teile, blutTitel = t.blutleer?.e?.querySelector("h2").textContent;
      this._an.setzen([["fragen", "Fragen zu Medikamenten", "heute"], ["dosen", "Tabletten heute", "heute"], ["bedarf", "Bei Bedarf", "heute"], ["woche", "Letzte 7 Tage", "heute"], ["blut", "Blutwerte", "heute"],
        ["medikamente", "Medikamente", "medikamente"], ["medikationsplan", "Medikationsplan", "medikationsplan"],
        ...d.messwerte.filter((m) => !m.blut).map((m) => ["m-" + m.key, m.name, "messwerte"]),
        ...d.messwerte.filter((m) => m.blut).map((m) => ["m-" + m.key, m.name, "messwerte"]), ["blutleer", blutTitel, "messwerte"], ["messungen", "Messungen vom Gerät", "messwerte"], ["messgeraet", "Messgerät", "messwerte"], ["schmerz", "Schmerz-Tagebuch", "tagebuch"]]
        .filter(([id]) => t[id]?.e).map(([id, titel, reiter]) => ({ id, titel, reiter, e: t[id].e })), "In Gesundheit+ ist noch nichts eingerichtet.");
    }
    /** Baut eine Karte nur neu, wenn sich ihre Daten geändert haben und dort niemand etwas eingibt. */
    _teil(name, daten, bauen, sofort = false) {
      const stand = JSON.stringify(daten), t = this._teile[name] ||= {};
      if (!sofort && (t.stand === stand || t.offen || t.e?.contains(this.shadowRoot.activeElement?.closest("input, textarea")))) return;
      t.stand = stand;
      t.e = bauen();
    }
    _sagen(t, schlecht = false) {
      const m = this._meldung;
      m.textContent = t; m.hidden = false; m.classList.toggle("schlecht", schlecht);
      clearTimeout(this._weg); this._weg = setTimeout(() => { m.hidden = true; }, 5000);
    }
    /** Schickt einen Befehl und zeigt den neuen Stand. Wirft, wenn es nicht geklappt hat. */
    async _senden(befehl, teil = "") {
      if (this._laeuft) throw new Error("Einen Moment, das Letzte wird noch gespeichert.");
      this._laeuft = true;
      this._alles.inert = true;
      try {
        const d = await this.api(befehl);
        if (teil && this._teile[teil]) this._teile[teil].offen = false;
        this._setzen(d);
      } finally {
        this._laeuft = false;
        this._alles.inert = false;
      }
    }
    async _tun(befehl, text, teil = "") {
      if (this._laeuft) return false;
      try {
        await this._senden(befehl, teil);
        this._sagen(text);
        return true;
      } catch (e) {
        this._sagen(e instanceof TypeError ? "Keine Verbindung. Bitte prüfen, ob es gespeichert wurde." : e?.message || "Das hat nicht geklappt.", true);
        return false;
      }
    }
    /** Ein Knopf, der erst beim zweiten Tippen etwas tut. */
    _sicher(text, frage, tun, name = "") {
      let uhr;
      const zurueck = () => { clearTimeout(uhr); k.classList.remove("sicher"); k.textContent = text; };
      const k = el("button", { type: "button", className: "knopf", textContent: text, onblur: zurueck, onclick: () => {
        if (k.classList.contains("sicher")) { zurueck(); return tun(); }
        k.classList.add("sicher"); k.textContent = frage;
        uhr = setTimeout(zurueck, 4000);
      } });
      if (name) k.title = name;
      return k;
    }

    // ----- Tabletten
    _nehmen(liste) { return this._tun({ aktion: "genommen", dosen: liste.map((d) => d.id) }, liste.length > 1 ? `${liste.length} Einnahmen eingetragen` : `${liste[0].name} eingetragen`); }
    _dosen(dosen) {
      const zeiten = new Map();
      for (const d of dosen) zeiten.set(d.wann, [...(zeiten.get(d.wann) || []), d]);
      const nehmen = (liste) => this._nehmen(liste);
      const fertig = dosen.filter((d) => d.status === "taken").length;
      return el("section", { className: "karte" }, el("div", { className: "kopf" }, el("h2", { textContent: "Tabletten heute" }), el("small", { textContent: dosen.length ? `${fertig} von ${dosen.length} genommen` : "Heute nichts geplant" })),
        ...[...zeiten].map(([wann, liste]) => {
          const offen = liste.filter((d) => OFFEN.has(d.status)), heute = iso(new Date(wann)) === iso(new Date());
          return el("div", { className: "zeit" }, el("div", { className: "kopf" }, el("h3", { textContent: (heute ? "" : tagKurz(wann) + ", ") + uhr(wann) + " Uhr" }),
            offen.length > 1 ? el("button", { type: "button", className: "knopf haupt", textContent: `Alle ${offen.length} genommen`, onclick: () => nehmen(offen) }) : null),
          el("ul", {}, ...liste.map((d) => {
            const [zeichen, text, klasse] = STATUS[d.status] || STATUS.spaeter;
            const mehr = d.genommen ? `Genommen um ${uhr(d.genommen)} Uhr` : d.bis ? `Verschoben bis ${uhr(d.bis)} Uhr` : text;
            return el("li", { className: "dose " + klasse }, el("i", { "aria-hidden": "true", textContent: zeichen }), el("b", { textContent: d.name }), el("small", { textContent: [d.zusatz, [d.dosierung, mehr].filter(Boolean).join(" · ")].filter(Boolean).join("\n") }),
              OFFEN.has(d.status) ? el("div", { className: "tun" }, el("button", { type: "button", className: "knopf" + (offen.length > 1 ? "" : " haupt"), "aria-label": `${d.name} genommen`, textContent: "Genommen", onclick: () => nehmen([d]) }),
                d.status === "bereit" ? null : el("button", { type: "button", className: "knopf", "aria-label": `${d.name} später`, textContent: "Später", onclick: () => this._tun({ aktion: "spaeter", dosen: [d.id] }, "Du wirst später nochmal erinnert") }),
                this._sicher("Auslassen", "Wirklich auslassen?", () => this._tun({ aktion: "auslassen", dosen: [d.id] }, `${d.name} heute ausgelassen`), d.name))
                : d.status === "missed" ? el("div", { className: "tun" }, this._sicher("Doch genommen", "Ja, genommen", () => nehmen([d]), d.name))
                : d.zurueck ? el("div", { className: "tun" }, el("button", { type: "button", className: "knopf", "aria-label": `${d.name} zurücknehmen`, textContent: "Zurücknehmen", onclick: () => this._tun({ aktion: "med_zurueck", id: d.id.split("@")[0] }, `${d.name}: zurückgenommen`) })) : null);
          })));
        }));
    }
    _woche(tage) {
      return el("section", { className: "karte" }, el("h2", { textContent: "Letzte 7 Tage" }),
        el("ul", { className: "woche", "aria-label": "Letzte 7 Tage" }, ...tage.map((t) => {
          const alle = t.genommen + t.verpasst + t.ausgelassen, tag = new Date(t.tag + "T12:00");
          return el("li", { className: t.verpasst ? "weg" : "", title: `${tagKurz(tag)}: ${t.genommen} genommen, ${t.verpasst} verpasst, ${t.ausgelassen} ausgelassen` }, el("small", { textContent: tag.toLocaleDateString("de-DE", { weekday: "short" }) }),
            el("b", { textContent: alle ? `${t.genommen}/${alle}` : "–" }));
        })), el("small", { textContent: "Genommen von geplant" }));
    }

    // ----- Bei Bedarf
    _bedarf(liste) {
      if (!liste.length) return null;
      return el("section", { className: "karte" }, el("h2", { textContent: "Bei Bedarf" }), el("ul", {}, ...liste.map((m) => {
        const heute = m.heute.length, tagVoll = m.max_tag && heute >= m.max_tag, monatVoll = m.max_tage && m.tage_monat >= m.max_tage;
        const nehmen = this._sicher("Eintragen", tagVoll || monatVoll ? "Trotzdem eintragen?" : "Jetzt genommen?", () => this._tun({ aktion: "bedarf", id: m.id }, `${m.name} eingetragen`), m.name);
        return el("li", { className: "posten" }, el("div", { className: "kopf" }, el("div", {}, el("b", { textContent: m.name }), m.zusatz ? el("small", { textContent: m.zusatz }) : null, m.dosierung ? el("small", { textContent: m.dosierung }) : null,
          el("small", { textContent: `Heute ${heute}${m.max_tag ? ` von höchstens ${m.max_tag}` : ""} · im Monat ${m.max_tage ? `${m.tage_monat} von höchstens ${m.max_tage} Tagen` : `an ${mal(m.tage_monat, "Tag", "Tagen")}`}` }),
          tagVoll || monatVoll ? el("small", { className: "warnung", textContent: tagVoll ? "⚠ Deine Grenze für heute ist erreicht." : "⚠ Deine Grenze für diesen Monat ist erreicht." }) : null,
          !heute && m.letzte ? el("small", { textContent: `Zuletzt ${wannText(m.letzte)}` }) : null), nehmen),
        heute ? el("div", { className: "einnahmen" }, ...m.heute.map((e) => {
          const weg = this._sicher("✕", "Löschen?", () => this._tun({ aktion: "bedarf_weg", id: m.id, einnahme: e.id }, "Einnahme gelöscht"));
          weg.setAttribute("aria-label", `Einnahme um ${uhr(e.wann)} Uhr löschen`);
          weg.className = "";
          return el("span", {}, uhr(e.wann), weg);
        })) : null);
      })));
    }

    // ----- Messwerte
    _messwert(m) {
      const name = "m-" + m.key, mehrere = m.felder.length > 1, feldName = (f) => FELD[f.key] || (mehrere ? f.name : m.name);
      const letzter = m.felder.map((f) => f.werte.at(-1)), wann = letzter[0]?.[0];
      // Blutdruck steht als 128/82, der Puls mit seiner Einheit daneben
      const gruppen = new Map();
      m.felder.forEach((f, i) => gruppen.set(f.einheit, [...(gruppen.get(f.einheit) || []), [f, letzter[i]]]));
      const werte = wann ? [...gruppen].map(([einheit, l]) => [l.filter(([, w]) => w && Math.abs(w[0] - wann) < 60).map(([f, w]) => wertZahl(f.key, w[1], einheit)).join("/"), einheit]).filter(([w]) => w) : [];
      const tage = this._tage[m.key] || 30, reihe = m.felder[0].werte, alt = reihe.filter((w) => w[0] <= wann - 27 * 86400).at(-1);
      const diff = !mehrere && alt && wann - alt[0] < 60 * 86400 ? letzter[0][1] - alt[1] : null;
      const info = [wann ? wannText(wann * 1000) : "", ZUSATZ[letzter[0]?.[2]], m.bmi != null ? `BMI ${zahl(m.bmi)}` : "", STUFEN[m.stufe] || m.stufe || "", diff != null ? `${diff > 0 ? "+" : diff < 0 ? "−" : "±"}${wertZahl(m.key, Math.abs(diff), m.felder[0].einheit)} ${m.felder[0].einheit} seit ${tagKurz(alt[0] * 1000)}` : ""].filter(Boolean);
      const eingaben = m.felder.map((f) => [f, el("input", { inputMode: "decimal", autocomplete: "off", placeholder: letzter[0] ? wertZahl(f.key, f.werte.at(-1)?.[1] ?? 0, f.einheit) : "", "aria-label": feldName(f), oninput: () => { this._teile[name].offen = eingaben.some(([, e]) => e.value.trim()); } })]);
      const form = this._eingabe(m, name, feldName, eingaben);
      const punkte = [...gruppen.values()].map((l) => l.map(([f]) => f)), da = reihe.length > 1;
      const zeilen = reihe.slice(-10).reverse(), andere = zweit(m.key, 1, m.felder[0].einheit).split(" ")[1];
      return el("section", { className: "karte" }, el("div", { className: "kopf" }, el("h2", { textContent: m.name })),
        werte.length ? el("div", { className: "werte" }, ...werte.map(([w, e]) => el("span", {}, el("b", { textContent: w }), " " + e)), klein(zweit(m.key, letzter[0][1], m.felder[0].einheit))) : null,
        el("p", { textContent: info.join(" · ") || "Noch kein Wert eingetragen." }),
        da ? el("div", { className: "wahl", role: "group", "aria-label": "Zeitraum" }, ...(m.blut ? [[7, "7 Tage"], ...ZEITRAUM] : ZEITRAUM).map(([n, t]) => el("button", { type: "button", "aria-pressed": String(n === tage), textContent: t, onclick: () => {
          this._tage[m.key] = n;
          const alteWerte = eingaben.map(([, e]) => e.value), offen = this._teile[name].offen;
          this._teil(name, m, () => this._messwert(m), true);
          this._ordnen();
          this._teile[name].e.querySelectorAll("form input").forEach((e, i) => { e.value = alteWerte[i]; });
          this._teile[name].offen = offen;
          this._teile[name].e.querySelector(".wahl [aria-pressed=true]").focus();
        } }))) : null,
        ...(da ? punkte.map((felder) => this._bild(felder, tage, feldName)) : []),
        m.blut && da ? this._statistik(m.felder[0], tage) : null,
        form,
        zeilen.length ? el("details", {}, el("summary", { textContent: "Letzte Werte" }), el("table", {}, el("tr", {}, el("th", { textContent: "Wann" }), ...m.felder.map((f) => el("th", { textContent: mehrere ? feldName(f) : f.einheit })), andere ? el("th", { textContent: andere }) : null),
          ...zeilen.map(([z, w, c]) => el("tr", {}, el("td", { textContent: [wannText(z * 1000), ZUSATZ[c]].filter(Boolean).join(", ") }), ...m.felder.map((f) => el("td", { textContent: f.werte.find((w) => Math.abs(w[0] - z) < 2) ? wertZahl(f.key, f.werte.find((w) => Math.abs(w[0] - z) < 2)[1], f.einheit) : "–" })), andere ? el("td", { textContent: zweit(m.key, w, m.felder[0].einheit).split(" ")[0] }) : null))),
        this._sicher("Letzten Wert löschen", "Wirklich löschen?", () => this._tun({ aktion: "messung_weg", key: m.key }, "Letzter Wert gelöscht", name))) : null);
    }
    /** Eingabefelder mit Speichern. eingaben: [[Feld, input]], teil: die Karte, in der sie stehen. */
    _eingabe(m, teil, feldName, eingaben) {
      return el("form", { onsubmit: async (ev) => {
        ev.preventDefault();
        const neu = {};
        for (const [f, e] of eingaben) {
          const t = e.value.trim();
          if (!t) continue;
          const w = Number(t.replace(",", "."));
          if (!Number.isFinite(w)) { e.focus(); return this._sagen("Bitte eine Zahl eintragen.", true); }
          if ((f.min != null && w < f.min) || (f.max != null && w > f.max)) { e.focus(); return this._sagen(`${feldName(f)}: möglich ist ${zahl(f.min)} bis ${zahl(f.max)} ${f.einheit}.`, true); }
          neu[f.key] = w;
        }
        if (!Object.keys(neu).length) { eingaben[0][1].focus(); return this._sagen("Bitte zuerst einen Wert eintragen.", true); }
        await this._tun({ aktion: "messen", key: m.key, werte: neu }, `${m.name} gespeichert`, teil);
      } }, ...eingaben.map(([f, e]) => el("label", {}, `${eingaben.length > 1 ? feldName(f) : "Neuer Wert"}${f.einheit ? ` (${f.einheit})` : ""}`, e)), el("button", { className: "knopf haupt", textContent: "Speichern" }));
    }
    // ----- Blutwerte
    _blutLeer(liste, geraet) {
      return el("section", { className: "karte" }, el("h2", { textContent: this._d.messwerte.some((m) => m.blut && m.felder[0].werte.length) ? "Weitere Blutwerte" : "Blutzucker und Blutwerte" }),
        el("p", { textContent: geraet ? "Diese Werte kommen von selbst, sobald du sie mit deinem Messgerät misst. Von Hand eintragen geht auch." : "Hier steht noch nichts. Tippe auf einen Wert, um ihn von Hand einzutragen. Mit einem verbundenen Blutmessgerät kommen die Werte von selbst." }),
        el("div", {}, ...liste.map((m) => {
          const f = m.felder[0], e = el("input", { inputMode: "decimal", autocomplete: "off", "aria-label": m.name, oninput: (ev) => { this._teile.blutleer.offen = [...ev.target.closest("section").querySelectorAll("input")].some((x) => x.value.trim()); } });
          return el("details", { className: "leerwert" }, el("summary", {}, el("b", { textContent: m.name }), el("small", { textContent: "Noch kein Wert" })), this._eingabe(m, "blutleer", () => m.name, [[f, e]]));
        })));
    }
    _statistik(f, tage) {
      const w = f.werte.filter((x) => x[0] >= Date.now() / 1000 - tage * 86400).map((x) => x[1]);
      if (w.length < 2) return null;
      return el("dl", { className: "zahlen" }, ...[["Durchschnitt", w.reduce((a, b) => a + b, 0) / w.length], ["Niedrigster", Math.min(...w)], ["Höchster", Math.max(...w)]].map(([n, x]) => el("div", {}, el("dt", { textContent: n }), el("dd", {}, wertZahl(f.key, x, f.einheit) + (f.key === "blood_glucose" ? ` ${f.einheit}` : ""), klein(zweit(f.key, x, f.einheit))))), el("div", {}, el("dt", { textContent: "Messungen" }), el("dd", { textContent: String(w.length) })));
    }
    _blutKurz(liste) {
      return el("section", { className: "karte" }, el("h2", { textContent: "Blutwerte" }), el("ul", { className: "kurz" }, ...liste.map((m) => {
        const f = m.felder[0], [wann, wert, zusatz] = f.werte.at(-1), woche = f.werte.filter((w) => w[0] >= Date.now() / 1000 - 7 * 86400), schnitt = woche.reduce((a, w) => a + w[1], 0) / woche.length;
        return el("li", {}, el("small", { textContent: m.name }), el("b", { textContent: `${wertZahl(m.key, wert, f.einheit)} ${f.einheit}` }), klein(zweit(m.key, wert, f.einheit)), el("small", { textContent: [wannText(wann * 1000), ZUSATZ[zusatz]].filter(Boolean).join(", ") }),
          m.key === "blood_glucose" && woche.length > 1 ? el("small", { textContent: `Ø 7 Tage ${wertZahl(m.key, schnitt, f.einheit)} ${f.einheit} · ${zweit(m.key, schnitt, f.einheit)}` }) : null);
      })));
    }
    _messungen(liste) {
      const zeile = (m) => {
        const name = BLUT[m.art] || "Unbekannte Messart", wert = m.wert == null ? `Rohwert ${m.roh}` : `${wertZahl(m.art, m.wert, m.einheit)} ${m.einheit}`;
        const aus = m.kontrolle ? "Kontrolle, zählt nicht" : m.uhr_falsch ? "Uhr am Gerät falsch, zählt nicht" : m.wert == null ? "zählt nicht" : "";
        const weg = this._sicher("✕", "Löschen?", () => this._tun({ aktion: "blut_weg", id: m.id }, "Messung gelöscht"));
        weg.setAttribute("aria-label", `${name}, ${wannText(m.wann)} löschen`);
        return el("li", { className: aus ? "aus" : "" }, el("div", {}, el("b", { textContent: name }), el("small", { textContent: [wannText(m.wann), ZUSATZ[m.mahlzeit], aus].filter(Boolean).join(" · ") })), el("span", {}, wert, klein(zweit(m.art, m.wert, m.einheit))), weg);
      };
      const rest = liste.slice(10);
      return el("section", { className: "karte" }, el("h2", { textContent: "Messungen vom Gerät" }),
        liste.length ? el("ul", { className: "messungen" }, ...liste.slice(0, 10).map(zeile)) : el("p", { textContent: "Noch keine Messung vom Gerät." }),
        rest.length ? el("details", {}, el("summary", { textContent: `${rest.length} ältere` }), el("ul", { className: "messungen" }, ...rest.map(zeile))) : null,
        liste.length ? el("small", { textContent: "Löschen entfernt den Wert für immer, auch aus dem Verlauf. Von Hand eingetragene Werte stehen nur im Verlauf." }) : null);
    }
    _messgeraet(liste) {
      return el("section", { className: "karte" }, el("h2", { textContent: "Messgerät" }), ...liste.map((g) => el("div", { className: "kopf" },
        el("div", {}, el("b", { textContent: GERAET[g.status] || "Nicht erreichbar" }), el("p", { textContent: g.gelesen ? `Zuletzt gelesen ${wannText(g.gelesen)}` : "Noch nie gelesen" })),
        el("button", { type: "button", className: "knopf", textContent: "Jetzt auslesen", disabled: g.status === "verbinde" || g.status === "liest", onclick: () => this._tun({ aktion: "blut_lesen", geraet: g.id }, "Das Messgerät wird ausgelesen") }))),
        el("small", { textContent: "Nach dem Messen kommen die Werte von selbst. Das Gerät muss dafür zu Hause in der Nähe von Home Assistant liegen." }));
    }

    /** Linien einer Einheit über der Zeit. Mit Finger oder Maus zeigt der nächste Tag seinen Wert. */
    _bild(felder, tage, feldName) {
      const jetzt = Date.now() / 1000, ab = jetzt - tage * 86400, B = Math.max(260, Math.min(560, (this._alles.clientWidth > 848 ? this._alles.clientWidth / 2 : this._alles.clientWidth) - 70)), H = 190, L = 40, R = 14, O = 12, U = 24;
      const reihen = felder.map((f) => f.werte.filter((w) => w[0] >= ab)), alle = reihen.flat();
      if (alle.length < 2) return el("p", { textContent: `${felder.map(feldName).join(", ")}: In diesem Zeitraum gibt es zu wenige Werte für ein Bild.` });
      let min = Math.min(...alle.map((w) => w[1])), max = Math.max(...alle.map((w) => w[1]));
      const roh = Math.max((max - min) / 3, 0.2), p = 10 ** Math.floor(Math.log10(roh)), schritt = [1, 2, 5, 10].map((x) => x * p).find((x) => x >= roh);
      min = Math.floor(min / schritt) * schritt; max = Math.ceil(max / schritt) * schritt;
      if (min === max) max += schritt;
      const x = (t) => L + (t - ab) / (jetzt - ab) * (B - L - R), y = (w) => O + (max - w) / (max - min) * (H - O - U);
      const bild = svg("svg", { viewBox: `0 0 ${B} ${H}`, role: "img", "aria-label": `Verlauf ${felder.map(feldName).join(" und ")}, ${zahl(min)} bis ${zahl(max)} ${felder[0].einheit}` });
      const ziel = felder[0].key === "blood_glucose" && ZIEL[felder[0].einheit], oben = ziel && Math.min(ziel[1], max), unten = ziel && Math.max(ziel[0], min);
      if (ziel && oben > unten) bild.append(svg("rect", { x: L, width: B - L - R, y: y(oben), height: y(unten) - y(oben), fill: "#2dd4bf", opacity: .12 }));
      for (let w = min; w <= max + schritt / 9; w += schritt) {
        const t = svg("text", { x: L - 6, y: y(w) + 4, "text-anchor": "end" });
        t.textContent = zahl(w, 2);
        bild.append(svg("line", { x1: L, x2: B - R, y1: y(w), y2: y(w), stroke: "#222a36" }), t);
      }
      for (const [t, a] of [[ab, "start"], [jetzt, "end"]]) {
        const s = svg("text", { x: x(t), y: H - 6, "text-anchor": a });
        s.textContent = a === "end" ? "Heute" : tagKurz(t * 1000);
        bild.append(s);
      }
      reihen.forEach((r, i) => {
        bild.append(svg("polyline", { points: r.map((w) => `${x(w[0]).toFixed(1)},${y(w[1]).toFixed(1)}`).join(" "), fill: "none", stroke: REIHE[i % 2], "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
        const e = r.at(-1);
        if (e) bild.append(svg("circle", { cx: x(e[0]), cy: y(e[1]), r: 4, fill: REIHE[i % 2], stroke: "#131a24", "stroke-width": 2 }));
      });
      const strich = svg("line", { y1: O, y2: H - U, stroke: "#a9b6c6", visibility: "hidden" }), punkte = reihen.map((_, i) => svg("circle", { r: 5, fill: REIHE[i % 2], stroke: "#fff", "stroke-width": 2, visibility: "hidden" }));
      bild.append(strich, ...punkte);
      const tipp = el("div", { className: "tipp", hidden: true }), feld = el("div", { className: "bild" }, bild, tipp);
      const zeiten = [...new Set(alle.map((w) => w[0]))].sort((a, b) => a - b);
      const zeigen = (ev) => {
        const r = bild.getBoundingClientRect(), t = ab + ((ev.clientX - r.left) / r.width * B - L) / (B - L - R) * (jetzt - ab);
        const z = zeiten.reduce((a, b) => Math.abs(b - t) < Math.abs(a - t) ? b : a);
        strich.setAttribute("x1", x(z)); strich.setAttribute("x2", x(z)); strich.setAttribute("visibility", "visible");
        const zeilen = felder.flatMap((f, i) => {
          const w = reihen[i].find((q) => q[0] === z) || reihen[i].find((q) => Math.abs(q[0] - z) < 2);
          punkte[i].setAttribute("visibility", w ? "visible" : "hidden");
          if (!w) return [];
          punkte[i].setAttribute("cx", x(z)); punkte[i].setAttribute("cy", y(w[1]));
          return [el("b", { textContent: `${felder.length > 1 ? feldName(f) + ": " : ""}${wertZahl(f.key, w[1], f.einheit)} ${f.einheit}` }), ...(f.key === "blood_glucose" ? [el("b", { textContent: zweit(f.key, w[1], f.einheit) })] : [])];
        });
        tipp.replaceChildren(...zeilen, wannText(z * 1000));
        tipp.hidden = false;
        tipp.style.left = Math.max(0, Math.min(r.width - tipp.offsetWidth, x(z) / B * r.width - tipp.offsetWidth / 2)) + "px";
      };
      const weg = () => { tipp.hidden = true; for (const e of [strich, ...punkte]) e.setAttribute("visibility", "hidden"); };
      bild.addEventListener("pointermove", zeigen); bild.addEventListener("pointerdown", zeigen); bild.addEventListener("pointerleave", weg);
      const zielText = ziel ? el("div", { className: "legende" }, el("span", {}, el("i", { style: "height:10px;background:rgba(45,212,191,.3)" }), `Zielbereich bei Diabetes: ${[felder[0].einheit, ...Object.keys(ZIEL).filter((e) => e !== felder[0].einheit)].map((e) => `${zahl(ZIEL[e][0])} bis ${zahl(ZIEL[e][1])} ${e}`).join(" · ")}`)) : null;
      return el("div", {}, zielText, felder.length > 1 ? el("div", { className: "legende" }, ...felder.map((f, i) => el("span", {}, el("i", { style: `background:${REIHE[i % 2]}` }), feldName(f)))) : this._einzeln(felder[0], feldName), feld);
    }
    _einzeln(f, feldName) { return FELD[f.key] ? el("div", { className: "legende", textContent: `${feldName(f)} (${f.einheit})` }) : null; }

    // ----- Schmerz-Tagebuch
    _schmerz(s) {
      if (!s) return null;
      const heute = iso(new Date()), alt = s.eintraege.find((e) => e.datum === heute), t = this._teile.schmerz;
      const werte = { ...(alt?.werte || {}) };
      let wahl = Object.keys(werte)[0] || "";
      const geaendert = () => { t.offen = true; speichern.disabled = false; };
      const name = el("h3"), regler = el("input", { type: "range", min: 0, max: 10, step: 1, oninput: () => { regler.value === "0" ? delete werte[wahl] : werte[wahl] = Number(regler.value); geaendert(); malen(); } });
      const marken = el("div", { className: "marken" }), teile = {};
      const waehlen = (k) => { wahl = k; malen(); };
      const koerper = svg("svg", { class: "koerper", viewBox: "34 4 172 512", role: "group", "aria-label": "Körper von vorn" }, ...Object.entries(REGIONEN).map(([k, [n, d]]) => {
        const e = teile[k] = svg("path", { d, tabindex: 0, role: "button", "aria-label": n, onclick: () => waehlen(k), onkeydown: (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); waehlen(k); } } });
        return e;
      }));
      const notiz = el("textarea", { rows: 2, maxLength: 1000, value: alt?.notiz || "", placeholder: "Zum Beispiel: nach dem Aufstehen", "aria-label": "Notiz", oninput: geaendert });
      const speichern = el("button", { type: "button", className: "knopf haupt", textContent: "Für heute speichern", disabled: true, onclick: async () => {
        await this._tun({ aktion: "schmerz", werte, notiz: notiz.value, datum: heute }, "Tagebuch gespeichert", "schmerz");
      } });
      const malen = () => {
        for (const [k, e] of Object.entries(teile)) { e.setAttribute("fill", schmerzFarbe(werte[k])); e.setAttribute("aria-pressed", String(k === wahl)); }
        name.textContent = wahl ? `${regionName(wahl)}: ${werte[wahl] || 0} von 10` : "Tippe auf eine Stelle am Körper.";
        regler.hidden = !wahl;
        regler.value = werte[wahl] || 0;
        regler.setAttribute("aria-label", wahl ? `Schmerz ${regionName(wahl)}, 0 bis 10` : "Schmerz");
        marken.replaceChildren(...Object.entries(werte).map(([k, n]) => el("button", { type: "button", "aria-pressed": String(k === wahl), textContent: `${regionName(k)} ${n}`, onclick: () => waehlen(k) })));
      };
      malen();
      const vorher = s.eintraege.filter((e) => e.datum !== heute);
      return el("section", { className: "karte" }, el("div", { className: "kopf" }, el("h2", { textContent: "Schmerz-Tagebuch" }), el("small", { textContent: alt ? "Heute eingetragen" : "Heute noch nichts eingetragen" })),
        el("div", { className: "tagebuch" }, koerper, el("div", {}, name, regler, marken, notiz, speichern)),
        el("small", { textContent: "Von vorn gesehen: Links im Bild ist deine rechte Seite." }),
        vorher.length ? el("details", {}, el("summary", { textContent: `Letzte 30 Tage: ${mal(vorher.length, "Eintrag", "Einträge")}` }), el("ul", { className: "rueck" }, ...vorher.map((e) => el("li", {}, el("b", { textContent: new Date(e.datum + "T12:00").toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "long" }) }),
          el("div", { className: "marken" }, ...(Object.keys(e.werte).length ? Object.entries(e.werte).map(([k, n]) => el("span", { textContent: `${regionName(k)} ${n}` })) : [el("span", { textContent: "Keine Schmerzen" })])), e.notiz ? el("p", { textContent: e.notiz }) : null)))) : null);
    }
  }
  customElements.define("kira-gesundheit", Gesundheit);
})();
