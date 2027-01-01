// Arbeitszeit: stempeln, Rest und Überstunden sehen, Zeiten berichtigen, Stundenzettel senden. Gerechnet wird in Home Assistant (arbeitszeit.py).
(() => {
  if (customElements.get("kira-arbeitszeit")) return;
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith("on") ? e.addEventListener(n.slice(2), v) : n in e && n !== "list" ? e[n] = v : e.setAttribute(n, v);
    e.append(...k.flat().filter((x) => x != null));
    return e;
  };
  const WOCHE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], TAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"];
  const ARTEN = [["urlaub", "Urlaub"], ["krank", "Krank"], ["feiertag", "Feiertag"], ["ausgleich", "Überstunden frei"]];
  const LAENDER = { "": "Nur bundesweite", keine: "Keine", BW: "Baden-Württemberg", BY: "Bayern", BE: "Berlin", BB: "Brandenburg", HB: "Bremen", HH: "Hamburg", HE: "Hessen", MV: "Mecklenburg-Vorpommern", NI: "Niedersachsen", NW: "Nordrhein-Westfalen", RP: "Rheinland-Pfalz", SL: "Saarland", SN: "Sachsen", ST: "Sachsen-Anhalt", SH: "Schleswig-Holstein", TH: "Thüringen" };
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const mittag = (tag) => new Date(tag + "T12:00");
  const plus = (tag, n) => { const d = mittag(tag); d.setDate(d.getDate() + n); return iso(d); };
  const uhr = (s) => new Date(s * 1000).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  const datum = (tag) => mittag(tag).toLocaleDateString("de-DE", { day: "numeric", month: "short", year: "numeric" });
  const langTag = (tag) => mittag(tag).toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
  const monatName = (m) => mittag(m + "-01").toLocaleDateString("de-DE", { month: "long", year: "numeric" });
  const monatPlus = (m, n) => { const d = mittag(m + "-01"); d.setMonth(d.getMonth() + n); return iso(d).slice(0, 7); };
  const monatEnde = (m) => plus(monatPlus(m, 1) + "-01", -1);
  const hm = (min) => `${Math.floor(min / 60)}:${String(min % 60).padStart(2, "0")}`;
  const dauer = (s) => hm(Math.floor(s / 60)), auf = (s) => hm(Math.ceil(s / 60));
  const mitZeichen = (s) => { const m = Math.trunc(s / 60); return (m < 0 ? "−" : m > 0 ? "+" : "") + hm(Math.abs(m)); };
  const klasse = (s) => s <= -60 ? "minus" : s >= 60 ? "plus" : "";
  /** „7:42“, „7,7“ oder „8“ in Minuten, sonst NaN. */
  function minuten(text) {
    const t = text.trim(), a = /^([+-]?)(\d{1,4}):([0-5]\d)$/.exec(t);
    if (a) return (a[1] === "-" ? -1 : 1) * (a[2] * 60 + +a[3]);
    return /^[+-]?\d{1,4}([.,]\d{1,2})?$/.test(t) ? Math.round(Number(t.replace(",", ".")) * 60) : NaN;
  }
  const spanne = ([von, bis]) => `${von} bis ${bis} Uhr`;
  /** „Neujahr: Feiertag, arbeitsfrei“ oder „Frauentag: Feiertag in Berlin, kein freier Tag“ */
  const anteil = (p) => p === 50 ? "halber Arbeitstag" : p === 100 ? "normaler Arbeitstag" : p ? `zählt zu ${p} %` : "arbeitsfrei";
  const feiertag = (f) => f.anteil != null ? `${f.name}: ${anteil(f.anteil)}` : `${f.name ? f.name + ": " : ""}Feiertag${f.land ? ` in ${LAENDER[f.land]}` : ""}, ${f.frei ? "arbeitsfrei" : "kein freier Tag"}`;
  /** Was an einem Tag gegen Kernzeit und erlaubte Arbeitszeit spricht. */
  const verstoesse = (t) => [t.kern_fehlt >= 60 && `${dauer(t.kern_fehlt)} Kernarbeitszeit gefehlt`, t.ausserhalb >= 60 && `${dauer(t.ausserhalb)} außerhalb der erlaubten Zeit${t.gekappt ? ", zählt nicht" : ""}`, t.zu_lang >= 60 && `${dauer(t.zu_lang)} über der Höchstzeit am Tag`].filter(Boolean);
  const STATUS = [["geplant", "Geplant"], ["eingereicht", "Eingereicht"], ["genehmigt", "Genehmigt"], ["abgelehnt", "Abgelehnt"]], TITEL = { urlaub: "Urlaub", ausgleich: "Überstunden abbauen" };
  const zahl = (n) => String(n).replace(".", ","), tage = (n, was = "Tag") => `${zahl(n)} ${was}${n === 1 ? "" : "e"}`;
  const kurzTag = (tag, jahr = false) => mittag(tag).toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "short", ...(jahr ? { year: "numeric" } : {}) });
  const zeitraum = (von, bis) => von === bis ? kurzTag(von) : `${kurzTag(von)} bis ${kurzTag(bis)}`;
  const ZEICHEN = { ein: "▶", pause: "❚❚", aus: "■" };

  const STIL = `
:host { display: block; overflow-x: clip; width: 100%; color: #e6edf6; font: 16px/1.45 Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color-scheme: dark; --blau: #3b82f6; --tuerkis: #2dd4bf; --leise: #a9b6c6; --rand: #2b3646; --panel: #131a24; --tief: #0a0d12; --rot: #f87171; --gelb: #fbbf24; }
* { box-sizing: border-box; } [hidden] { display: none !important; } h2, h3, p, ul, dl, dd, fieldset { margin: 0; padding: 0; } h2 { font-size: 1.1rem; } h3 { font-size: 1rem; } p, small { color: var(--leise); font-size: .9rem; } ul { list-style: none; } fieldset { border: 0; min-width: 0; }
button, input, select, textarea { font: inherit; color: inherit; } button { cursor: pointer; } button:disabled { opacity: .5; cursor: default; } :focus-visible { outline: 2px solid var(--tuerkis); outline-offset: 2px; }
.karte, .stapel { display: grid; gap: 12px; grid-template-columns: minmax(0, 1fr); } .karte { padding: 18px; background: var(--panel); border: 1px solid var(--rand); border-radius: 14px; }
.kopf { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 12px; } .kopf > h2 { min-width: 0; overflow-wrap: anywhere; } .reihe { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; } .ende { justify-content: flex-end; } .ende .links { margin-right: auto; }
.knopf { display: inline-flex; align-items: center; justify-content: center; min-height: 44px; min-width: 44px; padding: 0 14px; white-space: nowrap; color: inherit; text-decoration: none; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .knopf:hover:enabled, a.knopf:hover { border-color: var(--blau); } .knopf.haupt { background: #2563eb; border-color: #2563eb; color: #fff; font-weight: 600; } .knopf.sicher { background: #b91c1c; border-color: #ef4444; color: #fff; }
.status { display: inline-flex; align-items: center; gap: 8px; font-weight: 600; } .status::before { content: ""; width: 12px; height: 12px; border: 2px solid var(--leise); border-radius: 50%; } .status.an { color: var(--tuerkis); } .status.an::before { background: var(--tuerkis); border-color: var(--tuerkis); } .status.pause { color: var(--gelb); } .status.pause::before { background: var(--gelb); border-color: var(--gelb); border-radius: 2px; }
.rest b { display: block; font-size: clamp(2.6rem, 14vw, 3.6rem); line-height: 1.1; font-weight: 600; font-variant-numeric: tabular-nums; } .rest span { color: var(--leise); }
.balken { height: 10px; background: var(--tief); border: 1px solid var(--rand); border-radius: 6px; overflow: hidden; } .balken i { display: block; height: 100%; background: var(--tuerkis); }
.stempel { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 10px; } .stempel button { display: flex; align-items: center; flex-direction: column; justify-content: center; gap: 2px; min-height: 76px; padding: 6px; font-size: 1.05rem; font-weight: 600; white-space: nowrap; border: 1px solid var(--rand); border-radius: 14px; background: var(--tief); } .stempel .ein { color: #0e1116; background: var(--tuerkis); border-color: var(--tuerkis); } .stempel .pause { color: #0e1116; background: var(--gelb); border-color: var(--gelb); } .stempel .aus { border-color: var(--rot); } .stempel i { font-style: normal; font-size: .9rem; }
.zahlen { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; } .zahlen div { min-width: 0; padding: 8px 10px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .zahlen dt { font-size: .85rem; color: var(--leise); } .zahlen dd { font-weight: 600; font-variant-numeric: tabular-nums; } .plus { color: var(--tuerkis); } .minus { color: var(--gelb); }
.hinweis { padding: 12px; color: #fde68a; border: 1px solid var(--gelb); border-radius: 12px; } .info { padding: 12px 14px; color: #ccfbf1; background: #0f2f2c; border: 1px solid #1d5f57; border-radius: 12px; }
.woche { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px; } .woche li { display: grid; gap: 4px; justify-items: center; padding: 8px 2px; font-variant-numeric: tabular-nums; border: 1px solid var(--rand); border-radius: 10px; } .woche small { font-size: .8rem; } .woche .feiertext { color: #c4b5fd; } .woche .heute { border-color: var(--tuerkis); } .woche .ruhig b { color: var(--leise); font-weight: 400; } @media (max-width: 480px) { .woche { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
.feier { padding: 12px 14px; font-weight: 600; font-size: 1rem; border: 1px solid #a78bfa; border-radius: 12px; color: #ddd6fe; background: #241f3d; } .feier.frei { color: #0e1116; background: #c4b5fd; }
.gehen { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; } .gehen > div { min-width: 0; padding: 10px 12px; background: var(--tief); border: 1px solid var(--tuerkis); border-radius: 12px; } .gehen > .muss { border-color: var(--gelb); } .gehen > :only-child { grid-column: 1 / -1; } .gehen dt { font-size: .85rem; color: var(--leise); } .gehen dd b { display: block; font-size: 1.3rem; line-height: 1.4; white-space: nowrap; font-variant-numeric: tabular-nums; } .gehen small { display: block; font-size: .8rem; }
.kalender { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 4px; } .kalender > span { text-align: center; font-size: .8rem; color: var(--leise); } .kalender button { display: grid; align-content: center; justify-items: center; min-height: 48px; min-width: 0; padding: 2px 0; line-height: 1.25; font-variant-numeric: tabular-nums; background: var(--tief); border: 1px solid var(--rand); border-radius: 9px; } .kalender button small { min-height: 1.2em; font-size: .72rem; } .kalender .ruhe { color: var(--leise); background: none; } .kalender .heute { border: 2px solid var(--tuerkis); } .kalender .feiertag { border-color: #a78bfa; background: #241f3d; } .kalender .feiertag.heute { border-color: var(--tuerkis); } .kalender .feiertag.frei, .kalender .feiertag.frei small { color: #0e1116; background: #c4b5fd; } .kalender .weg, .kalender .weg small { color: #ccfbf1; background: #1d5f57; }
.antrag { display: grid; gap: 8px; grid-template-columns: minmax(0, 1fr); padding: 12px; background: #0e1116; border: 1px solid var(--rand); border-left: 4px solid var(--leise); border-radius: 12px; } .antrag b, .antrag small { display: block; overflow-wrap: anywhere; } .antrag.eingereicht { border-left-color: var(--gelb); } .antrag.genehmigt { border-left-color: var(--tuerkis); } .antrag.abgelehnt { border-left-color: var(--rot); } .antrag .marke { flex: none; } .marke { padding: 3px 10px; font-size: .85rem; font-weight: 600; white-space: nowrap; border: 1px solid var(--leise); border-radius: 99px; } .eingereicht .marke { color: var(--gelb); border-color: var(--gelb); } .genehmigt .marke { color: #0e1116; background: var(--tuerkis); border-color: var(--tuerkis); } .abgelehnt .marke { color: var(--rot); border-color: var(--rot); }
.kalender .plan { border: 2px dashed var(--gelb); } .jahr { display: grid; grid-template-columns: repeat(auto-fill, minmax(125px, 1fr)); gap: 14px 12px; } .jahr h3 { margin-bottom: 4px; font-size: .9rem; } .mini { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 2px; } .mini i, .legende i { font-style: normal; } .mini i { display: grid; place-items: center; aspect-ratio: 1; font-size: .7rem; font-variant-numeric: tabular-nums; border: 1px solid transparent; border-radius: 4px; } .mini .x { color: #7d8a9b; } .mini .f, .legende .f { color: #0e1116; background: #c4b5fd; } .mini .g, .legende .g { border: 1px solid #a78bfa; } .mini .h, .legende .h { background: linear-gradient(135deg, #a78bfa 50%, transparent 50%); } .mini .u, .legende .u { color: #0e1116; background: var(--tuerkis); } .mini .a, .legende .a { color: #fff; background: #2563eb; } .mini .k { color: #fff; background: #b91c1c; } .mini .e, .legende .e { color: #0e1116; background: var(--gelb); } .mini .p, .legende .p { border: 1px dashed var(--gelb); } .mini .da { outline: 2px solid #fff; }
.legende { display: flex; flex-wrap: wrap; gap: 6px 14px; font-size: .85rem; color: var(--leise); } .legende li { display: inline-flex; align-items: center; gap: 6px; } .legende i { width: 14px; height: 14px; border-radius: 4px; }
.tagzeile { display: grid; grid-template-columns: 52px minmax(0, 1fr) auto; gap: 2px 12px; align-items: center; width: 100%; min-height: 56px; padding: 8px 4px; text-align: left; background: none; border: 0; border-top: 1px solid var(--rand); } .tagzeile:hover { background: #1a2331; } .tagzeile b, .tagzeile small { display: block; overflow-wrap: anywhere; } .tagzeile > :last-child { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; } .tagzeile.ruhig { min-height: 44px; } .tagzeile.ruhig b { font-weight: 400; color: var(--leise); } .tagzeile .offen { color: var(--tuerkis); }
.eintrag { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 0; border-top: 1px solid var(--rand); } .eintrag > div { min-width: 0; } .eintrag b, .eintrag small { display: block; overflow-wrap: anywhere; }
.wahl { display: flex; flex-wrap: wrap; gap: 4px; padding: 4px; background: var(--tief); border: 1px solid var(--rand); border-radius: 12px; } .wahl button { flex: 1; min-height: 44px; padding: 0 8px; white-space: nowrap; color: var(--leise); background: none; border: 0; border-radius: 9px; } .wahl button[aria-pressed=true] { color: #0e1116; font-weight: 600; background: var(--tuerkis); }
.tage { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px; } .tage button { min-height: 44px; padding: 0; color: var(--leise); background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .tage [aria-pressed=true] { color: #0e1116; font-weight: 600; background: var(--tuerkis); border-color: var(--tuerkis); }
form { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); } label { display: grid; grid-template-columns: minmax(0, 1fr); gap: 5px; align-content: start; min-width: 0; color: var(--leise); font-size: .88rem; } .paar { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; align-items: end; } .drei { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr)); gap: 10px; }
input, select, textarea { width: 100%; min-width: 0; min-height: 46px; padding: 10px 12px; color: #e6edf6; font-size: 1rem; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .paar input, .pausen input { padding: 10px 8px; } .stufe .paar input { font-size: .95rem; } .pausen { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) 44px; gap: 8px; align-items: end; } .pausen .knopf { min-height: 46px; padding: 0; }
.jetag { display: grid; gap: 8px; grid-template-columns: minmax(0, 1fr); } .jetag label { grid-template-columns: minmax(0, 1fr) 110px; align-items: center; color: #e6edf6; font-size: 1rem; }
.stufe { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; padding: 12px; background: #0e1116; border: 1px solid var(--rand); border-radius: 12px; } .stufe.jetzt { border-color: var(--tuerkis); }
.schalter { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 48px; width: 100%; padding: 0; background: none; border: 0; text-align: left; } .schalter span { flex: none; min-width: 64px; text-align: center; padding: 6px 14px; font-weight: 600; border: 1px solid var(--rand); border-radius: 99px; color: var(--leise); background: var(--tief); } .schalter[aria-checked=true] span { color: #0e1116; background: var(--tuerkis); border-color: var(--tuerkis); }
.fehltext { color: var(--rot); } details summary { min-height: 44px; display: flex; align-items: center; color: var(--leise); cursor: pointer; } summary::before { content: "›"; width: 18px; font-size: 1.3rem; line-height: 1; } details[open] > summary::before { transform: rotate(90deg); transform-origin: 4px 60%; }
dialog { width: min(520px, calc(100vw - 24px)); max-height: calc(100dvh - 24px); padding: 18px; overflow: auto; overscroll-behavior: contain; color: inherit; background: var(--panel); border: 1px solid var(--rand); border-radius: 16px; } dialog::backdrop { background: rgba(0,0,0,.65); }
.meldung { position: fixed; pointer-events: none; z-index: 9; left: 16px; right: 16px; bottom: calc(92px + env(safe-area-inset-bottom)); max-width: 480px; margin: 0 auto; padding: 10px 14px; color: #ccfbf1; font-size: 1rem; background: #0f2f2c; border: 1px solid var(--tuerkis); border-radius: 10px; } .meldung.schlecht { color: #fecaca; background: #3b1d1d; border-color: #f87171; }
`;

  class Arbeitszeit extends HTMLElement {
    constructor() {
      super();
      this._alles = el("div");
      this._meldung = el("p", { className: "meldung", role: "status", hidden: true });
      this.attachShadow({ mode: "open" }).append(el("style", { textContent: STIL }), this._alles, this._meldung);
      this._teile = {};
    }
    connectedCallback() { this._takt = setInterval(() => this._ticken(), 1000); }
    disconnectedCallback() { clearInterval(this._takt); }
    set daten(d) {
      if (this._laeuft) return; // die Antwort auf den eigenen Befehl ist neuer
      if (this._d && this._d.planer.jahr !== d.planer.jahr) d = { ...d, planer: this._d.planer };
      if (this._d && this._d.monat.monat !== d.monat.monat) d = { ...d, monat: this._d.monat }; // wer zurückgeblättert hat, bleibt dort
      this._setzen(d);
    }
    _setzen(d) {
      this._d = d;
      this._seit = performance.now();
      if (!this._an) {
        this._an = window.kiraAnordnung({ reiter: [{ id: "stempeln", titel: "Stempeln" }, { id: "zeiten", titel: "Zeiten" }, { id: "urlaub", titel: "Urlaub" }, { id: "einstellungen", titel: "Einstellungen" }], min: 400, ...this.anordnung });
        this._alles.replaceChildren(this._an.feld);
        this.bereit?.(this._an);
      }
      const heute = iso(new Date()), s = d.stellen.find((x) => x.ab === this._stelle) || d.stellen.find((x) => x.ab === d.stelle), dort = [s.ab, s.bis, d.stellen.length];
      this._teil("stempel", [d.laeuft, d.heute, d.hinweise, d.rueck, d.einst.urlaub.tausch], () => this._stempel(d));
      this._teil("woche", [d.woche, heute], () => this._woche(d.woche, heute));
      this._teil("konto", d.konto, () => this._konto(d.konto));
      this._teil("zettel", [d.monat, d.stellen], () => this._zettel(d.monat));
      this._teil("tage", [d.monat, heute], () => this._tage(d.monat, heute));
      this._teil("urlaub", [d.planer, d.stellen, heute], () => this._urlaub(d.planer, heute));
      this._teil("antraege", [d.planer, d.stellen, heute], () => this._antraege(d.planer, heute));
      this._teil("vorschlaege", d.planer, () => this._vorschlaege(d.planer));
      this._teil("jahr", [d.planer.jahr, d.planer.tage, heute], () => this._jahr(d.planer, heute));
      this._teil("kalender", d.kalender, () => this._kalenderwahl(d.kalender));
      this._teil("stellen", [d.stellen, s.ab], () => this._stellen(d, s));
      this._teil("urlaubsregeln", [dort, s.urlaub, s.bilanz], () => this._urlaubsregeln(s));
      this._teil("modell", [dort, d.einst.modelle, !!d.konto.ab, heute], () => this._modell(d.einst.modelle, heute, s));
      this._teil("stufen", [d.einst.stufen, heute], () => this._stufen(d.einst.stufen, heute));
      this._teil("grenzen", [dort, s.grenzen], () => this._grenzen(s.grenzen));
      this._teil("angaben", [dort, s.person, s.arbeitgeber], () => this._angaben(s));
      this._teil("rechnen", [dort, s.rechnen], () => this._rechnen(s.rechnen));
      if (this.adresse && Date.now() - this._unterschrieben > 3600000) this._neuUnterschreiben(); // in Home Assistant laufen die Adressen ab
      this._an.setzen([["stempel", "Stempeln", "stempeln"], ["woche", "Diese Woche", "stempeln"], ["konto", "Überstunden", "stempeln"], ["zettel", "Stundenzettel", "zeiten"], ["tage", "Tage", "zeiten"],
        ["urlaub", "Urlaubskonto", "urlaub"], ["antraege", "Anträge", "urlaub"], ["vorschlaege", "Vorschläge", "urlaub"], ["jahr", "Jahreskalender", "urlaub"], ["stellen", "Arbeitgeber", "einstellungen"], ["urlaubsregeln", "Urlaub", "einstellungen"], ["kalender", "Kalender", "einstellungen"],
        ["modell", "Arbeitszeit", "einstellungen"], ["grenzen", "Kernzeit und erlaubte Zeit", "einstellungen"], ["stufen", "Wiedereingliederung", "einstellungen"], ["angaben", "Angaben für den Stundenzettel", "einstellungen"], ["rechnen", "Pausen, Feiertage, Überstunden", "einstellungen"]]
        .map(([id, titel, reiter]) => ({ id, titel, reiter, e: this._teile[id].e })));
      this._ticken();
    }
    /** Baut eine Karte nur neu, wenn sich ihre Daten geändert haben und dort niemand etwas eingibt. */
    _teil(name, daten, bauen) {
      const stand = JSON.stringify(daten), t = this._teile[name] ||= {};
      if (t.stand === stand || t.offen) return;
      t.stand = stand;
      t.e = bauen();
    }
    _offeneStelle() { return (this._d.stellen.find((x) => x.ab === this._stelle) || { ab: this._d.stelle }).ab; }
    _offen(name) { this._teile[name].offen = true; }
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
        const d = await this.api({ monat: this._d.monat.monat, jahr: this._d.planer.jahr, ...befehl });
        if (teil) this._teile[teil].offen = false;
        this._setzen(d);
      } catch (e) {
        throw e instanceof TypeError ? new Error("Keine Verbindung. Bitte prüfen, ob es gespeichert wurde.") : e;
      } finally {
        this._laeuft = false;
        this._alles.inert = false;
      }
    }
    async _tun(befehl, text, teil = "") {
      try {
        await this._senden(befehl, teil);
        if (text) this._sagen(text);
      } catch (e) { this._sagen(e?.message || "Das hat nicht geklappt.", true); }
    }
    /** Ein Knopf, der erst beim zweiten Tippen etwas tut. */
    _sicher(text, frage, tun, klasse = "") {
      let uhr;
      const zurueck = () => { clearTimeout(uhr); k.classList.remove("sicher"); k.textContent = text; };
      const k = this._knopf(text, () => {
        if (k.classList.contains("sicher")) { zurueck(); return tun(); }
        k.classList.add("sicher"); k.textContent = frage;
        uhr = setTimeout(zurueck, 4000);
      }, klasse, { onblur: zurueck });
      return k;
    }
    _knopf(text, tun, klasse = "", mehr = {}) { return el("button", { type: "button", className: "knopf " + klasse, textContent: text, onclick: tun, ...mehr }); }
    _wahl(name, liste, da, tun) {
      const w = el("div", { className: "wahl", role: "group", "aria-label": name }, ...liste.map(([id, t]) => el("button", { type: "button", "aria-pressed": String(id === da), textContent: t, onclick: (e) => {
        for (const b of w.children) b.setAttribute("aria-pressed", String(b === e.currentTarget));
        tun(id);
      } })));
      return w;
    }
    _wochentage(da, tun) {
      const an = new Set(da);
      return el("div", { className: "tage", role: "group", "aria-label": "Arbeitstage" }, ...WOCHE.map((t, i) => el("button", { type: "button", "aria-pressed": String(an.has(i)), "aria-label": TAGE[i], textContent: t, onclick: (e) => {
        an.delete(i) || an.add(i);
        e.currentTarget.setAttribute("aria-pressed", String(an.has(i)));
        tun([...an].sort());
      } })));
    }
    _schalter(text, an, tun) {
      const s = el("span", { textContent: an ? "An" : "Aus" });
      const k = el("button", { type: "button", className: "schalter", role: "switch", "aria-checked": String(an), onclick: () => {
        an = !an;
        k.setAttribute("aria-checked", String(an));
        s.textContent = an ? "An" : "Aus";
        tun(an);
      } }, text, s);
      return k;
    }
    /** Ein Fenster mit Formular. speichern() gibt einen Fehlertext zurück oder [Befehl, Meldung]. */
    _fenster(titel, inhalt, speichern, links = null) {
      const fehler = el("p", { className: "fehltext", role: "alert", hidden: true });
      const zeigen = (t) => { fehler.textContent = t; fehler.hidden = false; fehler.scrollIntoView({ block: "nearest" }); };
      const f = { zu: () => d.close(), tun: async (befehl, text) => {
        form.inert = true;
        try { await this._senden(befehl); d.close(); this._sagen(text); } catch (e) { zeigen(e?.message || "Das hat nicht geklappt."); } finally { form.inert = false; }
      } };
      const form = el("form", { noValidate: true, onsubmit: (ev) => {
        ev.preventDefault();
        const x = speichern();
        typeof x === "string" ? zeigen(x) : f.tun(...x);
      } }, el("h2", { textContent: titel }), ...inhalt, fehler, el("div", { className: "reihe ende" }, links?.(f), this._knopf(speichern ? "Abbrechen" : "Schließen", f.zu), speichern ? el("button", { className: "knopf haupt", textContent: "Speichern" }) : null));
      const d = el("dialog", { "aria-label": titel, onclose: () => d.remove() }, form);
      this.shadowRoot.append(d);
      d.showModal();
      return f;
    }

    // ----- Stempeln
    _stempel(d) {
      const l = d.laeuft, h = d.heute, st = h.stufe;
      const knopf = (art, text, aktion, meldung) => el("button", { type: "button", className: art, onclick: () => this._tun({ aktion }, meldung) }, el("i", { "aria-hidden": "true", textContent: ZEICHEN[art] }), text);
      const status = el("span", { className: "status" + (l ? l.pause ? " pause" : " an" : ""), textContent: l ? l.pause ? `Pause seit ${uhr(l.pause)} Uhr` : `Eingestempelt seit ${uhr(l.von)} Uhr` : "Nicht eingestempelt" });
      this._live = { rest: el("b"), dazu: el("span"), balken: el("i"), ist: el("dd"), pause: el("dd"), kann: el("b"), muss: el("b") };
      const z = this._live;
      const dann = st && this._d.einst.stufen.liste[st.nr];
      return el("section", { className: "karte" }, el("div", { className: "kopf" }, status, h.tag !== iso(new Date()) ? el("small", { textContent: `Begonnen am ${datum(h.tag)}` }) : null),
        h.feiertag ? el("p", { className: "feier" + (h.feiertag.frei ? " frei" : ""), textContent: feiertag(h.feiertag) }) : null,
        h.feiertag?.anteil != null && d.einst.urlaub.tausch ? el("p", { textContent: `Arbeitest du ${h.tag.endsWith("24") ? "Heiligabend" : "Silvester"} ganz, hast du ${h.tag.endsWith("24") ? "Silvester" : "Heiligabend"} frei. Das stellst du im Reiter „Urlaub“ ein.` }) : null,
        el("div", { className: "rest" }, z.rest, z.dazu), h.soll ? el("div", { className: "balken" }, z.balken) : null,
        el("div", { className: "stempel" }, ...(!l ? [knopf("ein", "Einstempeln", "kommen", "Eingestempelt")] : [l.pause ? knopf("ein", "Pause beenden", "weiter", "Weiter geht’s") : knopf("pause", "Pause machen", "pause", "Pause läuft"), knopf("aus", "Ausstempeln", "gehen", "Ausgestempelt")])),
        ...d.hinweise.map((t) => el("p", { className: "hinweis", textContent: "⚠ " + t })),
        el("dl", { className: "zahlen" }, el("div", {}, el("dt", { textContent: "Gearbeitet" }), z.ist), el("div", {}, el("dt", { textContent: "Pause" }), z.pause), el("div", {}, el("dt", { textContent: "Soll" }), el("dd", { textContent: dauer(h.soll) }))),
        ...this._feierabend(d.feierabend),
        h.kern || h.erlaubt ? el("p", { textContent: [h.kern && `Kernarbeitszeit ${spanne(h.kern)}`, h.erlaubt && `Erlaubt ${spanne(h.erlaubt)}`].filter(Boolean).join(" · ") }) : null,
        h.abzug >= 60 ? el("p", { textContent: `${dauer(h.abzug)} Pflichtpause ist schon abgezogen, weil die eingetragene Pause zu kurz ist.` }) : null,
        st ? el("p", { className: "info", textContent: `Wiedereingliederung, Stufe ${st.nr} von ${st.von_allen}: ${hm(st.min)} Std. am Tag${st.woche ? `, höchstens ${hm(st.woche)} in der Woche` : ""} bis ${datum(st.bis)}.${st.woche ? ` Diese Woche noch ${auf(Math.max(0, st.woche * 60 - st.woche_ist))}.` : ""}${dann ? ` Danach ${hm(dann.min)} Std.` : ""}` }) : null,
        l || d.rueck ? el("div", { className: "reihe" }, d.rueck ? this._knopf("Letzten Stempel zurücknehmen", () => this._tun({ aktion: "rueckgaengig" }, "Zurückgenommen")) : null,
          l ? this._knopf("Zeit berichtigen", () => this._eintrag(h.tag, h.zeiten.find((x) => x.id === l.id))) : null) : null);
    }
    /** Wann man gehen kann und gehen muss. Die Uhrzeiten setzt _ticken() ein. */
    _feierabend(f) {
      const z = this._live;
      if (!f || !f.kann && !f.muss) return [];
      const mit = (x) => x.grund + (x.fehlt >= 60 ? `, mit ${auf(x.fehlt)} Pause, die noch fehlt` : "");
      const feld = (art, name, x, ziel) => el("div", { className: art }, el("dt", { textContent: name }), el("dd", {}, ziel, el("small", { textContent: mit(x) })));
      // Reicht die Zeit nicht für das Soll oder ist beides gleich, zählt nur, wann Schluss sein muss
      const zugleich = f.kann && f.muss && f.kann.zeit >= f.muss.zeit - 59;
      return [f.da ? null : el("p", { textContent: "Wenn du jetzt einstempelst:" }),
        el("dl", { className: "gehen" }, f.kann && !zugleich ? feld("kann", "Feierabend frühestens", f.kann, z.kann) : null, f.muss ? feld("muss", zugleich ? "Feierabend" : "Feierabend spätestens", f.muss, z.muss) : null),
        zugleich && f.kann.zeit > f.muss.zeit + 59 ? el("p", { textContent: "Dein Soll für heute schaffst du bis dahin nicht." }) : null,
        f.pause_bis ? el("p", { textContent: `Pause spätestens um ${uhr(Math.floor(f.pause_bis / 60) * 60)} Uhr, nach 6 Stunden Arbeit am Stück.` }) : null].filter(Boolean);
    }
    /** Zwischen zwei Abfragen zählt die Uhr hier weiter. */
    _ticken() {
      const d = this._d, z = this._live;
      if (!d || !z || document.hidden) return;
      const s = (performance.now() - this._seit) / 1000, l = d.laeuft, h = d.heute, arbeit = l && !l.pause && l.zaehlt ? s : 0, rest = Math.max(0, h.rest - arbeit), ist = h.ist + arbeit;
      z.rest.textContent = h.soll ? rest ? auf(rest) : mitZeichen(ist - h.soll) || "0:00" : dauer(ist);
      z.dazu.textContent = h.soll ? rest ? "Stunden Rest heute" : ist - h.soll >= 60 ? "Stunden mehr als dein Soll" : "Dein Soll für heute ist geschafft" : (h.name ? `Heute: ${h.name}. ` : "Heute kein Soll. ") + "Gearbeitete Stunden";
      z.balken.style.width = Math.min(100, h.soll ? ist / h.soll * 100 : 0) + "%";
      z.ist.textContent = dauer(ist);
      z.pause.textContent = dauer(h.pause + (l?.pause ? s : 0));
      for (const n of ["kann", "muss"]) {
        const x = d.feierabend?.[n];
        if (!x) continue;
        const um = x.zeit + (!x.fest && (!l || l.pause && !x.fehlt) ? s : 0);
        z[n].textContent = x.erreicht || um <= d.jetzt + s ? n === "kann" ? "Ab jetzt" : "Jetzt" : (n === "kann" ? uhr(Math.ceil(um / 60) * 60) : uhr(Math.floor(um / 60) * 60)) + " Uhr";
      }
    }
    _woche(w, heute) {
      return el("section", { className: "karte" }, el("h2", { textContent: "Diese Woche" }),
        el("dl", { className: "zahlen" }, ...[["Rest", auf(w.rest)], ["Gearbeitet", dauer(w.ist)], ["Soll", dauer(w.soll)]].map(([n, t]) => el("div", {}, el("dt", { textContent: n }), el("dd", { textContent: t })))),
        el("ul", { className: "woche" }, ...w.tage.map((t, i) => el("li", { className: (t.tag === heute ? "heute " : "") + (t.ist ? "" : "ruhig"), title: `${langTag(t.tag)}${t.feiertag ? ", " + feiertag(t.feiertag) : t.name ? ", " + t.name : ""}: ${dauer(t.ist)} von ${dauer(t.soll)}` },
          el("small", { textContent: WOCHE[i] }), el("b", { textContent: t.ist ? dauer(t.ist) : "–" }), el("small", { textContent: t.art ? { urlaub: "Urlaub", krank: "Krank", feiertag: "Feiertag", ausgleich: "Frei" }[t.art] : t.soll ? dauer(t.soll) : "frei" }), t.feiertag ? el("small", { className: "feiertext", textContent: t.art === "feiertag" ? "frei" : t.feiertag.anteil != null ? "anteilig" : "Feiertag" }) : null))),
        el("small", { textContent: "Oben gearbeitet, darunter dein Soll." }));
    }
    _konto(k) {
      return el("section", { className: "karte" }, el("h2", { textContent: "Überstunden" }),
        k.stand == null ? el("p", { textContent: "Gezählt wird ab deinem ersten Arbeitstag mit Stempel." }) : [el("div", { className: "rest " + klasse(k.stand) }, el("b", { textContent: mitZeichen(k.stand) })), el("p", { textContent: `Stunden, gezählt vom ${datum(k.ab)} bis gestern.` })]);
    }

    // ----- Zeiten
    _blaettern(m) {
      const zu = (n) => this._tun({ aktion: "monat", monat: monatPlus(m.monat, n) });
      return el("div", { className: "reihe" }, this._knopf("‹", () => zu(-1), "", { "aria-label": "Monat zurück" }), this._knopf("›", () => zu(1), "", { "aria-label": "Monat weiter" }));
    }
    /** Der Arbeitgeber an diesem Tag. */
    _bei(tag) { return this._d.stellen.findLast((s) => s.ab <= tag); }
    _zettel(m) {
      // Wechselt im Monat der Arbeitgeber, geht es erst einmal um den neuen. Der soll die Zeiten davor nicht sehen
      const ende = monatEnde(m.monat), wechsel = this._d.stellen.findLast((s) => s.ab > m.monat + "-01" && s.ab <= ende), anfang = wechsel?.ab || m.monat + "-01";
      let von = anfang, bis = ende;
      const mehrere = this._d.stellen.length > 1, gemischt = () => this._bei(von) !== this._bei(bis);
      const teilbar = (() => { try { return navigator.canShare?.({ files: [new File([""], "a.pdf", { type: "application/pdf" })] }); } catch { return false; } })();
      const url = (art, mehr = "") => `/api/arbeitszeit/zeiten.${art}?von=${von}&bis=${bis}${mehr}`;
      let lauf = 0;
      const zeit = () => von === m.monat + "-01" && bis === ende ? monatName(m.monat) : `${datum(von)} bis ${datum(bis)}`;
      const links = [["PDF ansehen", "pdf", "", { className: "knopf haupt", target: "_blank", rel: "noopener" }], ["PDF speichern", "pdf", "&laden=1", { className: "knopf", download: "" }], ["Für Excel (CSV)", "csv", "", { className: "knopf", download: "" }]].map(([t, art, mehr, w]) => [el("a", { ...w, textContent: t }), art, mehr]);
      const setzen = () => {
        const s = this._bei(bis);
        fuer.className = gemischt() ? "minus" : "";
        fuer.textContent = gemischt() ? `Am ${datum(s.ab)} wechselt dein Arbeitgeber. Bitte für jeden einen eigenen Zeitraum wählen.` : `Für ${zeit()}${mehrere && s.arbeitgeber.firma ? `, ${s.arbeitgeber.firma}` : ""}`;
        for (const k of knoepfe) k.disabled = gemischt();
        if (gemischt()) { lauf++; for (const [a] of links) a.removeAttribute("href"); return; }
        if (!this.adresse) { for (const [a, art, mehr] of links) a.href = url(art, mehr); return; }
        const nr = ++lauf;
        this._unterschrieben = Date.now();
        for (const [a, art, mehr] of links) {
          a.removeAttribute("href"); // nie die Datei des vorigen Zeitraums
          this.adresse(url(art, mehr)).then((u) => { if (nr === lauf) a.href = u; }, () => { if (nr === lauf) this._unterschrieben = 0; });
        }
      };
      this._neuUnterschreiben = setzen;
      const senden = async (ev) => {
        const b = ev.currentTarget;
        b.disabled = true;
        try {
          const r = await fetch(this.adresse ? await this.adresse(url("pdf")) : url("pdf"));
          if (!r.ok) throw new Error("Das PDF ließ sich nicht erstellen.");
          await navigator.share({ files: [new File([await r.blob()], `Arbeitszeit_${von}_bis_${bis}.pdf`, { type: "application/pdf" })], title: `Arbeitszeit ${zeit()}` });
        } catch (e) { if (e?.name !== "AbortError") this._sagen(e instanceof TypeError ? "Keine Verbindung." : e?.message || "Das hat nicht geklappt.", true); }
        finally { b.disabled = false; }
      };
      const mailen = () => {
        links[1][0].click(); // das PDF liegt danach bei den Downloads
        const { arbeitgeber: { email }, person: { name } } = this._bei(bis), text = `Guten Tag,\n\nim Anhang ist mein Arbeitszeitnachweis für ${zeit()}.\n\nViele Grüße${name ? "\n" + name : ""}`;
        setTimeout(() => { location.href = `mailto:${encodeURIComponent(email).replace("%40", "@")}?subject=${encodeURIComponent(`Arbeitszeitnachweis ${zeit()}`)}&body=${encodeURIComponent(text)}`; }, 600);
        this._sagen("Das PDF wird gespeichert. Hänge es an die E-Mail an.");
      };
      const knoepfe = [teilbar ? this._knopf("Senden", senden) : null, this._bei(bis).arbeitgeber.email || !teilbar ? this._knopf("Per E-Mail", mailen) : null].filter(Boolean);
      const fuer = el("p"), eVon = el("input", { type: "date", value: von }), eBis = el("input", { type: "date", value: bis });
      const neu = () => {
        if (!eVon.value || !eBis.value || eVon.value > eBis.value) return;
        [von, bis] = [eVon.value, eBis.value];
        this._offen("zettel");
        setzen();
      };
      eVon.onchange = eBis.onchange = neu;
      setzen();
      return el("section", { className: "karte" }, el("div", { className: "kopf" }, el("h2", { textContent: "Stundenzettel" })), fuer,
        el("div", { className: "reihe" }, ...links.map(([a]) => a), ...knoepfe), wechsel ? el("small", { textContent: `Die Zeit vor dem ${datum(wechsel.ab)} beim vorigen Arbeitgeber wählst du unter „Anderer Zeitraum“.` }) : null,
        el("details", { ontoggle: (e) => { // zugeklappt gilt wieder der Monat
          if (e.target.open) return;
          this._teile.zettel.offen = false;
          [von, bis] = [eVon.value, eBis.value] = [anfang, ende];
          setzen();
        } }, el("summary", { textContent: "Anderer Zeitraum" }), el("div", { className: "paar" }, el("label", {}, "Von", eVon), el("label", {}, "Bis", eBis))));
    }
    _tage(m, heute) {
      const zeilen = m.tage.filter((t) => t.tag <= heute || t.art || t.zeiten.length).reverse();
      const zeile = (t) => {
        const offen = t.zeiten.some((z) => z.bis == null), wann = t.zeiten.map((z) => `${uhr(z.von)}–${z.bis ? uhr(z.bis) : "jetzt"}`).join(", "), notiz = t.zeiten.map((z) => z.notiz).filter(Boolean).join(", ");
        const was = [t.feiertag ? feiertag(wann || t.art !== "feiertag" ? t.feiertag : { ...t.feiertag, name: "" }) : "", t.art !== "feiertag" ? t.name : "", t.pause >= 60 ? `Pause ${dauer(t.pause)}` : "", t.stufe && (t.soll || t.ist) ? `Stufe ${t.stufe.nr}` : "", notiz].filter(Boolean).join(" · ");
        return el("button", { type: "button", className: "tagzeile" + (t.zeiten.length || t.art ? "" : " ruhig"), "aria-label": `${langTag(t.tag)} öffnen`, onclick: () => this._tag(t.tag) },
          el("span", {}, el("b", { textContent: mittag(t.tag).getDate() + "." }), el("small", { textContent: WOCHE[(mittag(t.tag).getDay() + 6) % 7] })),
          el("span", {}, el("b", { textContent: wann || t.name || (t.soll ? "Nichts eingetragen" : "Frei") }), wann && was || !wann && was && was !== t.name ? el("small", { textContent: was }) : null, ...verstoesse(t).map((x) => el("small", { className: "minus", textContent: "⚠ " + x }))),
          el("span", {}, t.zeiten.length ? el("b", { className: offen ? "offen" : "", textContent: dauer(t.ist) }) : null, t.diff && (t.zeiten.length || t.soll) ? el("small", { className: klasse(t.diff), textContent: mitZeichen(t.diff) }) : null));
      };
      return el("section", { className: "karte" }, el("div", { className: "kopf" }, el("h2", { textContent: monatName(m.monat) }), this._blaettern(m)),
        el("dl", { className: "zahlen" }, ...[["Gearbeitet", dauer(m.ist), ""], ["Soll", dauer(m.soll), ""], [m.monat < heute.slice(0, 7) ? "Differenz" : "Bis gestern", mitZeichen(m.diff) || "0:00", klasse(m.diff)]].map(([n, t, k]) => el("div", {}, el("dt", { textContent: n }), el("dd", { className: k, textContent: t })))),
        el("div", { className: "reihe" }, this._knopf("+ Zeit nachtragen", () => this._eintrag(m.monat === heute.slice(0, 7) ? heute : m.monat + "-01")), this._knopf("Urlaub, krank …", () => this._frei(heute))),
        this._kalender(m, heute),
        zeilen.length ? el("div", {}, ...zeilen.map(zeile)) : el("p", { textContent: "In diesem Monat steht noch nichts." }));
    }
    _kalender(m, heute) {
      const tage = m.tage.map((t) => {
        const f = t.feiertag, kurz = t.zeiten.length ? dauer(t.ist) : f && f.anteil == null ? "Feiert." : f && !t.art && !t.plan ? f.anteil + " %" : { urlaub: "Urlaub", krank: "Krank", ausgleich: "Frei" }[t.art] || (t.plan ? t.plan.status === "geplant" ? "Plan" : "Antrag" : "");
        return el("button", { type: "button", className: [t.tag === heute && "heute", f && "feiertag", f?.frei && "frei", !f && t.art && "weg", t.plan && "plan", !t.soll && !t.art && !f && !t.zeiten.length && "ruhe"].filter(Boolean).join(" "),
          "aria-label": `${langTag(t.tag)}: ${[f && feiertag(f), !f && t.name, t.plan && `${TITEL[t.plan.art]} ${t.plan.status}`, t.zeiten.length && `gearbeitet ${dauer(t.ist)}`].filter(Boolean).join(", ") || (t.soll ? "nichts eingetragen" : "frei")}`, onclick: () => this._tag(t.tag) }, el("b", { textContent: mittag(t.tag).getDate() }), el("small", { textContent: kurz }));
      });
      tage[0].style.gridColumnStart = (mittag(m.tage[0].tag).getDay() + 6) % 7 + 1;
      const feiertage = m.tage.filter((t) => t.feiertag);
      return [el("div", { className: "kalender" }, ...WOCHE.map((t) => el("span", { textContent: t })), ...tage),
        feiertage.length ? el("ul", { className: "stapel" }, ...feiertage.map((t) => el("li", {}, el("b", { textContent: `${mittag(t.tag).getDate()}. ` }), feiertag(t.feiertag)))) : null];
    }
    _tag(tag) {
      const t = this._d.monat.tage.find((x) => x.tag === tag), eigene = t.art;
      const f = this._fenster(langTag(tag), [
        t.feiertag ? el("p", { className: "feier" + (t.feiertag.frei ? " frei" : ""), textContent: feiertag(t.feiertag) }) : null,
        el("p", { textContent: [t.art !== "feiertag" ? t.name : "", `Gearbeitet ${dauer(t.ist)}`, `Soll ${dauer(t.soll)}`, t.abzug >= 60 ? `${dauer(t.abzug)} Pflichtpause abgezogen` : ""].filter(Boolean).join(" · ") }),
        t.plan ? el("p", { className: "minus", textContent: `${TITEL[t.plan.art]} ist ${t.plan.status}, aber noch nicht genehmigt.` }) : null,
        t.termin && (t.termin.grund !== "eigen" || t.termin.art !== t.art) ? el("p", { textContent: `Im Kalender steht „${t.termin.titel}“${{ "": ".", eigen: ", hier gilt aber deine eigene Angabe.", stufe: ". In der Wiedereingliederung zählt trotzdem deine Stufe.", frei: ". Du hättest an dem Tag ohnehin nicht gearbeitet." }[t.termin.grund]}` }) : null,
        ...verstoesse(t).map((x) => el("p", { className: "minus", textContent: "⚠ " + x })),
        t.zeiten.length ? el("div", {}, ...t.zeiten.map((z) => el("div", { className: "eintrag" }, el("div", {}, el("b", { textContent: `${uhr(z.von)} bis ${z.bis ? uhr(z.bis) : "jetzt"}` }),
          el("small", { textContent: [...z.pausen.map(([a, b]) => `Pause ${uhr(a)}–${b ? uhr(b) : "jetzt"}`), z.notiz].filter(Boolean).join(" · ") || "Ohne Pause" })), this._knopf("Ändern", () => { f.zu(); this._eintrag(tag, z); })))) : null,
        tag <= iso(new Date()) ? el("div", { className: "reihe" }, this._knopf("+ Zeit nachtragen", () => { f.zu(); this._eintrag(tag); })) : null,
        el("h3", { textContent: "Dieser Tag ist" }), this._wahl("Dieser Tag ist", [["", "Normal"], ...ARTEN, ...(t.termin?.grund === "eigen" && t.termin.art !== t.art ? [["kalender", "Wie im Kalender"]] : [])], eigene || "", (art) => f.tun({ aktion: "tage", von: tag, bis: tag, art }, art && art !== "kalender" ? `${ARTEN.find(([a]) => a === art)[1]} eingetragen` : "Gespeichert")),
      ]);
    }
    _frei(heute) {
      let art = "urlaub";
      const von = el("input", { type: "date", value: heute }), bis = el("input", { type: "date", value: heute });
      von.onchange = () => { if (bis.value < von.value) bis.value = von.value; };
      this._fenster("Urlaub, krank und freie Tage", [this._wahl("Art", [...ARTEN, ["", "Löschen"]], art, (a) => { art = a; }), el("div", { className: "paar" }, el("label", {}, "Von", von), el("label", {}, "Bis", bis)),
        el("small", { textContent: "Bei mehreren Tagen werden nur deine Arbeitstage eingetragen. Urlaub, krank und Feiertag zählen wie gearbeitet, „Überstunden frei“ zieht vom Überstundenkonto ab." })],
      () => !von.value || !bis.value ? "Bitte Anfang und Ende wählen." : [{ aktion: "tage", von: von.value, bis: bis.value, art }, art ? "Eingetragen" : "Gelöscht"]);
    }
    _eintrag(tag, z = null) {
      const zeit = (w, name) => el("input", { type: "time", value: w, "aria-label": name });
      const datumE = el("input", { type: "date", value: tag, max: iso(new Date()) }), von = zeit(z ? uhr(z.von) : "", "Kommen"), bis = zeit(z?.bis ? uhr(z.bis) : "", "Gehen"), notiz = el("input", { value: z?.notiz || "", maxLength: 200, placeholder: "zum Beispiel Homeoffice" });
      const pausen = el("div", { className: "stapel" });
      const dazu = (a = "", b = "") => {
        const p = el("div", { className: "pausen" }, el("label", {}, "Pause von", zeit(a, "Pause von")), el("label", {}, "bis", zeit(b, "Pause bis")), this._knopf("✕", () => p.remove(), "", { "aria-label": "Pause entfernen" }));
        pausen.append(p);
      };
      for (const [a, b] of z?.pausen || []) dazu(uhr(a), b ? uhr(b) : "");
      this._fenster(z ? "Zeit ändern" : "Zeit nachtragen", [el("label", {}, "Datum", datumE), el("div", { className: "paar" }, el("label", {}, "Kommen", von), el("label", {}, "Gehen", bis)),
        z && z.bis == null ? el("small", { textContent: "Gehen leer lassen, wenn du noch arbeitest." }) : el("small", { textContent: "Liegt das Gehen vor dem Kommen, gilt der nächste Tag." }),
        pausen, el("div", { className: "reihe" }, this._knopf("+ Pause", () => dazu())), el("label", {}, "Notiz, steht auch im PDF", notiz)],
      () => {
        const p = [...pausen.children].map((x) => [...x.querySelectorAll("input")].map((e) => e.value)).filter(([a, b]) => a || b);
        if (!datumE.value) return "Bitte ein Datum wählen.";
        if (!von.value || (!bis.value && (!z || z.bis != null))) return "Bitte Kommen und Gehen eintragen.";
        return [{ aktion: "eintrag", ...(z ? { id: z.id } : {}), datum: datumE.value, von: von.value, bis: bis.value, pausen: p, notiz: notiz.value }, "Zeit gespeichert"];
      }, z ? (f) => this._sicher("Löschen", "Wirklich löschen?", () => f.tun({ aktion: "eintrag_weg", id: z.id }, "Eintrag gelöscht"), "links") : null);
    }

    // ----- Urlaub
    _urlaub(p, heute) {
      const b = p.bilanz, k = p.konto, zu = (n) => this._tun({ aktion: "planer", jahr: p.jahr + n }), da = +heute.slice(0, 4);
      const zahlen = (w) => el("dl", { className: "zahlen" }, ...w.map(([n, t, art = ""]) => el("div", {}, el("dt", { textContent: n }), el("dd", { className: art, textContent: t }))));
      return el("section", { className: "karte" }, el("div", { className: "kopf" }, el("h2", { textContent: `Urlaub ${p.jahr}` }), el("div", { className: "reihe" }, this._knopf("‹", () => zu(-1), "", { "aria-label": "Jahr zurück", disabled: p.jahr <= da - 1 }), this._knopf("›", () => zu(1), "", { "aria-label": "Jahr weiter", disabled: p.jahr >= da + 2 }))),
        p.weitere.length ? el("p", { textContent: this._firma(b.stelle) }) : null,
        b.eingestellt ? [el("div", { className: "rest " + (b.uebrig < 0 ? "minus" : "") }, el("b", { textContent: zahl(b.uebrig).replace("-", "−") }), el("span", { textContent: b.uebrig < 0 ? "Urlaubstage zu viel verplant" : "Urlaubstage noch frei zu planen" })),
          zahlen([["Genommen", zahl(b.genommen)], ["Genehmigt", zahl(b.genehmigt)], ["Eingereicht", zahl(b.eingereicht)], ["Geplant", zahl(b.geplant)], [b.anteilig ? "Anteilig" : "Im Jahr", zahl(b.anspruch)], [p.jahr > da ? "Rest, etwa" : "Resturlaub", zahl(b.rest)]]),
          b.verfaellt ? el("p", { className: "hinweis", textContent: `⚠ ${tage(b.verfaellt)} Resturlaub ${b.verfaellt === 1 ? "verfällt" : "verfallen"} nach dem ${datum(b.verfall)}, wenn du bis dahin keinen Urlaub nimmst.` }) : null,
          b.verfallen ? el("p", { textContent: `${tage(b.verfallen)} Resturlaub ${b.verfallen === 1 ? "ist" : "sind"} seit dem ${datum(b.verfall)} verfallen.` }) : null]
          : el("p", { className: "hinweis", textContent: "⚠ Trag unter Einstellungen bei „Urlaub“ ein, wie viele Urlaubstage du im Jahr hast. Dann siehst du hier, was noch übrig ist." }),
        ...p.weitere.map((w) => el("p", { className: "info", textContent: `${this._firma(w.stelle)}: ${w.eingestellt ? `noch ${zahl(w.uebrig)} von ${tage(w.anspruch + w.rest, "Urlaubstag")}${w.anteilig ? " (anteilig)" : ""}` : "Urlaubstage noch nicht eingestellt"}.` })),
        p.heilig ? el("div", { className: "stapel" }, el("h3", { textContent: `Heiligabend und Silvester ${p.jahr}` }), this._wahl("Heiligabend und Silvester", [["", p.heilig.prozent === 50 ? "Beide halb" : `Beide ${p.heilig.prozent} %`], ["24", "Heiligabend arbeiten"], ["31", "Silvester arbeiten"]], p.heilig.wahl, (wahl) => this._tun({ aktion: "heilig", wahl }, "Gespeichert")),
          el("small", { textContent: p.heilig.wahl ? `${p.heilig.wahl === "24" ? "Heiligabend" : "Silvester"} ist ein ganzer Arbeitstag, ${p.heilig.wahl === "24" ? "Silvester" : "Heiligabend"} hast du frei.` : "Arbeitest du einen der beiden Tage ganz, hast du den anderen frei." })) : null,
        k ? el("p", { textContent: `Überstunden: ${mitZeichen(k.stand) || "0:00"} Std.${k.fest || k.offen ? `, davon verplant ${dauer(k.fest + k.offen)}. Bleiben ${mitZeichen(k.frei) || "0:00"}.` : "."}` }) : null,
        el("div", { className: "reihe" }, this._knopf("+ Urlaub planen", () => this._antrag({ art: "urlaub" }), "haupt"), this._knopf("+ Überstunden abbauen", () => this._antrag({ art: "ausgleich" }))));
    }
    _antraege(p, heute) {
      const zeigen = (a) => {
        const an = this._bei(a.von).arbeitgeber.email, setzen = (status, text) => this._tun({ aktion: "antrag_status", id: a.id, status }, text), fehlt = a.art === "ausgleich" && p.konto && a.status !== "abgelehnt" && a.bis >= heute ? -p.konto.frei : 0;
        return el("div", { className: "antrag " + a.status }, el("div", { className: "kopf" }, el("b", { textContent: TITEL[a.art] }), el("span", { className: "marke", textContent: STATUS.find(([s]) => s === a.status)[1] })),
          el("div", {}, el("b", { textContent: zeitraum(a.von, a.bis) }), el("small", { textContent: [a.status === "abgelehnt" ? "" : tage(a.n, "Arbeitstag") + (a.art === "ausgleich" ? `, ${dauer(a.zeit)} Überstunden` : ""), `${STATUS.find(([s]) => s === a.status)[1]} am ${datum(a.am)}`, a.termin ? "steht im Kalender" : "", a.notiz].filter(Boolean).join(" · ") })),
          fehlt >= 60 ? el("small", { className: "minus", textContent: `⚠ Für alles Geplante fehlen dir noch ${auf(fehlt)} Überstunden.` }) : null,
          a.stufe && a.art === "urlaub" ? el("small", { className: "minus", textContent: "⚠ Liegt in der Wiedereingliederung. Da geht in der Regel kein Urlaub, frag bitte nach." }) : null,
          a.status === "geplant" && a.von <= plus(heute, this._d.einst.urlaub.vorlauf) && a.bis >= heute ? el("small", { className: "minus", textContent: "⚠ Noch nicht eingereicht." }) : null,
          el("div", { className: "reihe" }, a.status === "geplant" ? [this._knopf("Ist eingereicht", () => setzen("eingereicht", "Als eingereicht gespeichert"), "haupt"), an ? this._knopf("Per E-Mail", () => this._einreichen(a, an)) : null] : a.status === "eingereicht" ? [this._knopf("Ist genehmigt", () => setzen("genehmigt", "Genehmigt und eingetragen"), "haupt"), this._knopf("Abgelehnt", () => setzen("abgelehnt", "Als abgelehnt gespeichert"))] : null, this._knopf("Ändern", () => this._antrag(a))));
      };
      const neu = p.antraege.filter((a) => a.bis >= heute), alt = p.antraege.filter((a) => a.bis < heute);
      return el("section", { className: "karte" }, el("h2", { textContent: "Anträge" }), neu.length ? neu.map(zeigen) : el("p", { textContent: "Nichts geplant. Such dir einen Vorschlag aus oder plane selbst." }),
        alt.length ? el("details", {}, el("summary", { textContent: `Vergangene (${alt.length})` }), el("div", { className: "stapel" }, ...alt.reverse().map(zeigen))) : null,
        neu.length ? el("small", { textContent: "Erst wenn du „Ist genehmigt“ tippst, stehen die Tage als frei in deinen Zeiten" + (this._d.kalender.ziel ? " und im Kalender." : ". In den Einstellungen kannst du einen Kalender wählen, in den sie dann auch kommen.") }) : null);
    }
    _einreichen(a, an) {
      const { person, arbeitgeber } = this._bei(a.von), was = a.art === "urlaub" ? "Urlaub" : "Überstundenabbau", wann = a.von === a.bis ? `am ${datum(a.von)}` : `vom ${datum(a.von)} bis ${datum(a.bis)}`;
      const text = `Guten Tag${arbeitgeber.ansprechpartner ? " " + arbeitgeber.ansprechpartner : ""},\n\nhiermit beantrage ich ${was} ${wann} (${tage(a.n, "Arbeitstag")}).\n\nBitte bestätigen Sie mir den Antrag kurz.\n\nViele Grüße${person.name ? "\n" + person.name : ""}`;
      location.href = `mailto:${encodeURIComponent(an).replace("%40", "@")}?subject=${encodeURIComponent(`Antrag auf ${was} ${wann}`)}&body=${encodeURIComponent(text)}`;
      this._sagen("Schick die E-Mail ab und tippe dann auf „Ist eingereicht“.");
    }
    _firma(ab) {
      const s = this._d.stellen.find((x) => x.ab === ab);
      return s.arbeitgeber.firma || (s.ab ? `Arbeitgeber ab ${datum(s.ab)}` : "Erster Arbeitgeber");
    }
    _vorschlaege(p) {
      const gruppen = [["1–2 Tage", 1, 2], ["3–5 Tage", 3, 5], ["6–10 Tage", 6, 10], ["11–15 Tage", 11, 15]].map(([t, a, b]) => [t, p.vorschlaege.filter((v) => a - 1 < v.n && v.n <= b)]).filter(([, v]) => v.length), feld = el("div", { className: "stapel" });
      if (!gruppen.length) return el("section", { className: "karte" }, el("h2", { textContent: "Lange frei mit wenig Urlaub" }), el("p", { textContent: p.bilanz.eingestellt && p.bilanz.uebrig <= 0 ? "Für dieses Jahr ist dein Urlaub schon verplant." : "In diesem Jahr gibt es keine Vorschläge mehr. Blättere oben ins nächste Jahr." }));
      const zeigen = (liste) => feld.replaceChildren(...liste.map((v) => el("div", { className: "antrag" }, el("div", {}, el("b", { textContent: `${v.lang} Tage frei mit ${v.n === 1 ? "1 Urlaubstag" : v.n < 1 ? `${zahl(v.n)} Urlaubstag` : zahl(v.n) + " Urlaubstagen"}` }), el("small", { textContent: `${zeitraum(v.von, v.bis)}, mit ${[...new Set(v.namen)].join(", ")}` }), el("small", { textContent: `Dafür nehmen: ${zeitraum(v.ab, v.ende)}` })),
        el("div", { className: "reihe" }, this._knopf("Urlaub planen", () => this._antrag({ art: "urlaub", von: v.ab, bis: v.ende })), p.konto && p.konto.frei >= v.zeit ? this._knopf("Mit Überstunden", () => this._antrag({ art: "ausgleich", von: v.ab, bis: v.ende })) : null))));
      const da = gruppen.some(([t]) => t === this._gruppe) ? this._gruppe : gruppen[0][0], tipp = p.konto && p.vorschlaege.filter((v) => v.zeit <= p.konto.frei).sort((a, b) => b.lang / b.n - a.lang / a.n || b.lang - a.lang)[0];
      zeigen(gruppen.find(([t]) => t === da)[1]);
      return el("section", { className: "karte" }, el("h2", { textContent: "Lange frei mit wenig Urlaub" }),
        tipp ? el("p", { className: "info", textContent: `Tipp: Deine Überstunden reichen für ${zeitraum(tipp.ab, tipp.ende)}. Damit hast du ${tipp.lang} Tage frei, ohne Urlaub zu nehmen.` }) : null,
        el("small", { textContent: "So viel Urlaub möchtest du nehmen" }), this._wahl("Urlaubstage", gruppen.map(([t]) => [t, t]), da, (x) => { this._gruppe = x; zeigen(gruppen.find(([t]) => t === x)[1]); }), feld);
    }
    _jahr(p, heute) {
      const NAMEN = { h: "zählt anteilig", f: "Feiertag", u: "Urlaub", a: "Überstunden frei", k: "Krank", e: "eingereicht", p: "geplant", g: "Feiertag, kein freier Tag" };
      let i = 0;
      const monate = Array.from({ length: 12 }, (_, m) => {
        const n = new Date(p.jahr, m + 1, 0).getDate(), felder = [], text = [];
        for (let t = 1; t <= n; t++, i++) {
          const z = p.tage[i], tag = `${p.jahr}-${String(m + 1).padStart(2, "0")}-${String(t).padStart(2, "0")}`;
          felder.push(el("i", { className: (z === "." ? "" : z) + (tag === heute ? " da" : ""), textContent: t }));
          if (NAMEN[z]) text.push(`${t}. ${NAMEN[z]}`);
        }
        felder[0].style.gridColumnStart = (new Date(p.jahr, m, 1).getDay() + 6) % 7 + 1;
        const name = new Date(p.jahr, m, 1).toLocaleDateString("de-DE", { month: "long" });
        return el("div", {}, el("h3", { textContent: name }), el("div", { className: "mini", role: "img", "aria-label": `${name}: ${text.join(", ") || "nichts eingetragen"}` }, ...felder));
      });
      return el("section", { className: "karte" }, el("h2", { textContent: `Jahreskalender ${p.jahr}` }), el("ul", { className: "legende" }, ...[["u", "Urlaub"], ["a", "Überstunden frei"], ["e", "Eingereicht"], ["p", "Geplant"], ["f", "Feiertag"], ["g", "Feiertag, kein freier Tag"], ["h", "Zählt anteilig"]].filter(([z]) => !"gh".includes(z) || p.tage.includes(z)).map(([z, t]) => el("li", {}, el("i", { className: z }), t))), el("div", { className: "jahr" }, ...monate));
    }
    /** Ein Antrag zum Anlegen oder, wenn er schon eine Kennung hat, zum Ändern. */
    _antrag(a) {
      let { art, status = "geplant" } = a;
      const von = el("input", { type: "date", value: a.von || "" }), bis = el("input", { type: "date", value: a.bis || "" }), notiz = el("input", { value: a.notiz || "", maxLength: 200, placeholder: "zum Beispiel Vertretung geklärt" }), info = el("p");
      const rechnen = () => {
        const { jahr, tage: z } = this._d.planer, nr = (t) => Math.round((mittag(t) - mittag(`${jahr}-01-01`)) / 86400000);
        const ok = von.value && bis.value && von.value <= bis.value && von.value.startsWith(jahr) && bis.value.startsWith(jahr);
        info.hidden = !ok || !!a.id;
        if (ok) info.textContent = `Das sind ${tage([...z.slice(nr(von.value), nr(bis.value) + 1)].reduce((n, x) => n + (x === "." || x === "g" ? 1 : x === "h" ? this._bei(von.value).urlaub.heilig / 100 : 0), 0), "Arbeitstag")}.`.replace("sind 1 ", "ist 1 ");
      };
      von.onchange = () => { if (!bis.value || bis.value < von.value) bis.value = von.value; rechnen(); };
      bis.onchange = rechnen;
      rechnen();
      this._fenster(a.id ? "Antrag ändern" : TITEL[art] + (art === "urlaub" ? " planen" : ""), [this._wahl("Art", [["urlaub", "Urlaub"], ["ausgleich", "Überstunden"]], art, (x) => { art = x; }), el("div", { className: "paar" }, el("label", {}, "Von", von), el("label", {}, "Bis", bis)), info,
        el("small", { textContent: "Wie weit ist der Antrag?" }), this._wahl("Stand", STATUS, status, (x) => { status = x; }), el("label", {}, "Notiz, nur für dich", notiz)],
      () => !von.value || !bis.value ? "Bitte Anfang und Ende wählen." : [{ aktion: "antrag", ...(a.id ? { id: a.id } : {}), antrag: { von: von.value, bis: bis.value, art, status, notiz: notiz.value } }, "Gespeichert"],
      a.id ? (f) => this._sicher("Löschen", "Wirklich löschen?", () => f.tun({ aktion: "antrag_weg", id: a.id }, "Antrag gelöscht"), "links") : null);
    }

    // ----- Einstellungen
    _stellen(d, da) {
      const name = (s) => s.arbeitgeber.firma || (s.ab ? "Neuer Arbeitgeber" : d.stellen.length > 1 ? "Erster Arbeitgeber" : "Mein Arbeitgeber");
      const wann = (s) => [s.ab && `ab ${datum(s.ab)}`, s.bis && `bis ${datum(s.bis)}`].filter(Boolean).join(" ") || "ohne Anfang und Ende";
      const wahl = el("select", { onchange: (e) => {
        for (const n of ["urlaubsregeln", "modell", "grenzen", "angaben", "rechnen"]) this._teile[n].offen = false;
        this._stelle = e.target.value;
        this._setzen(this._d);
      } }, ...d.stellen.map((s) => el("option", { value: s.ab, textContent: `${name(s)}, ${wann(s)}`, selected: s === da })));
      return el("section", { className: "karte" }, el("h2", { textContent: "Arbeitgeber" }),
        d.stellen.length > 1 ? [el("label", {}, "Einstellungen anzeigen für", wahl), da.ab !== d.stelle ? el("p", { className: "hinweis", textContent: `⚠ Du änderst gerade die Einstellungen für ${name(da)}, ${wann(da)}. Das gilt nicht für heute.` }) : null]
          : el("p", { textContent: `${name(da)}, ${wann(da)}. Alle Einstellungen hier gelten für diesen Arbeitgeber.` }),
        el("small", { textContent: "Nach einem Wechsel bleiben deine alten Zeiten, Stunden und Regeln, wie sie waren. Urlaub und Überstunden beginnen neu." }),
        el("div", { className: "reihe" }, this._knopf("Arbeitgeber wechseln", () => this._wechseln(d.stellen.at(-1))), this._knopf(da.ab ? "Anfang und Ende ändern" : "Letzter Arbeitstag", () => this._stellenDaten(da))));
    }
    _wechseln(alt) {
      const ab = el("input", { type: "date" }), ende = el("input", { type: "date", value: alt.ende }), firma = el("input", { maxLength: 120, autocomplete: "organization" });
      this._fenster("Arbeitgeber wechseln", [el("label", {}, "Neuer Arbeitgeber", firma), el("label", {}, "Erster Tag beim neuen", ab), el("label", {}, "Letzter Tag beim bisherigen, nur wenn dazwischen eine Lücke ist", ende),
        el("small", { textContent: "Arbeitszeit, Pausen, Feiertage und Kernzeit werden erst einmal übernommen. Danach stellst du alles für den neuen ein. Urlaubstage trägst du neu ein." })],
      () => { if (!ab.value) return "Bitte den ersten Tag beim neuen Arbeitgeber wählen."; this._stelle = ab.value; return [{ aktion: "stelle_neu", ab: ab.value, ende: ende.value, firma: firma.value.trim() }, "Angelegt. Bitte jetzt die Einstellungen prüfen."]; });
    }
    _stellenDaten(s) {
      const ab = el("input", { type: "date", value: s.ab }), ende = el("input", { type: "date", value: s.ende });
      this._fenster(s.ab ? "Anfang und Ende" : "Letzter Arbeitstag", [s.ab ? el("label", {}, "Erster Tag", ab) : null, el("label", {}, "Letzter Tag, leer lassen ohne Ende", ende), el("small", { textContent: "Nach dem letzten Tag hast du kein Soll mehr, bis ein neuer Arbeitgeber beginnt." })],
        () => { if (s.ab && !ab.value) return "Bitte den ersten Tag wählen."; if (s.ab) this._stelle = ab.value; return [{ aktion: "stelle_daten", stelle: s.ab, ab: ab.value, ende: ende.value }, "Gespeichert"]; },
        s.ab ? (f) => this._sicher("Löschen", "Mit allen Einstellungen löschen?", () => f.tun({ aktion: "stelle_weg", stelle: s.ab }, "Arbeitgeber gelöscht"), "links") : null);
    }
    _urlaubsregeln(s) {
      // Der eingetragene Resturlaub bleibt bei seinem Jahr, bis jemand ihn neu einträgt
      const u = s.urlaub, da = s.jahr, b = s.bilanz;
      let { heilig, tausch } = u;
      const prozent = el("input", { value: String(heilig), autocomplete: "off", inputMode: "numeric", oninput: () => { heilig = Number(prozent.value.trim() || NaN); zeigen(); } }), feldProzent = el("label", { hidden: [100, 50, 0].includes(heilig) }, "So viel Prozent zählt jeder der beiden Tage", prozent);
      const schalter = this._schalter("Einen ganz arbeiten, den anderen frei", tausch, (x) => { tausch = x; this._offen("urlaubsregeln"); zeigen(); }), info = el("small");
      const zeigen = () => {
        schalter.hidden = !(heilig > 0 && heilig < 100);
        info.textContent = schalter.hidden ? "" : tausch ? "Im Reiter „Urlaub“ wählst du jedes Jahr, welchen der beiden Tage du ganz arbeitest. Ohne Wahl zählen beide anteilig." : "Soll und Urlaub zählen an diesen Tagen nur anteilig.";
        info.hidden = !info.textContent;
      };
      zeigen();
      const text = (w, mehr = {}) => el("input", { value: w, autocomplete: "off", inputMode: "decimal", ...mehr }), lesen = (e) => e.value.trim() ? Number(e.value.trim().replace(",", ".")) : null, gut = (n) => n >= 0 && n <= 366 && n * 2 % 1 === 0;
      const im = text(u.tage ? zahl(u.tage) : "", { placeholder: "zum Beispiel 30" }), jahre = [da, da + 1].map((j) => [j, text(u.jahre[j] != null ? zahl(u.jahre[j]) : "", { placeholder: j === da && b.anteilig && u.tage ? `Anteilig ${zahl(b.anspruch)}` : "Wie immer" })]);
      const altRest = u.ab === da ? u.rest : u.tage ? b.rest : 0, rest = text(altRest ? zahl(altRest) : "", { placeholder: "0" }), vorlauf = text(String(u.vorlauf), { inputMode: "numeric" });
      const verfall = el("select", {}, ...[["03-31", "31. März"], ["06-30", "30. Juni"], ["09-30", "30. September"], ["12-31", "31. Dezember"], ["", "Verfällt nicht"]].map(([k, t]) => el("option", { value: k, textContent: t, selected: k === u.verfall })));
      return this._formular("urlaubsregeln", "Urlaub", [
        el("label", {}, "Urlaubstage im Jahr", im), el("div", { className: "paar" }, ...jahre.map(([j, e]) => el("label", {}, `Nur ${j} anders`, e))),
        el("div", { className: "paar" }, el("label", {}, s.ab.startsWith(da) ? "Resturlaub zu Beginn" : `Resturlaub aus ${da - 1}`, rest), el("label", {}, "Resturlaub verfällt nach dem", verfall)), el("small", { textContent: "In den nächsten Jahren rechnet KiraPortal den Resturlaub selbst aus." }),
        b.anteilig ? el("small", { textContent: `${da} bist du nicht das ganze Jahr dort. Für jeden vollen Monat zählt ein Zwölftel. Steht es im Vertrag anders, trag es bei „Nur ${da} anders“ ein.` }) : null,
        el("h3", { textContent: "Heiligabend und Silvester" }), this._wahl("Heiligabend und Silvester", [["100", "Normal"], ["50", "Je halb"], ["0", "Frei"], ["", "Andere"]], [100, 50, 0].includes(heilig) ? String(heilig) : "", (x) => {
          feldProzent.hidden = !!x;
          if (x) { heilig = +x; prozent.value = x; }
          this._offen("urlaubsregeln"); zeigen();
        }), feldProzent, schalter, info, el("small", { textContent: "Andere freie Tage deiner Firma trägst du unter „Zeiten“ als Feiertag ein. Dann zählen sie bei den Vorschlägen mit." }),
        el("label", {}, "Urlaub so viele Tage vorher einreichen", vorlauf), el("small", { textContent: "Vorschläge beginnen erst danach, und du siehst einen Hinweis, wenn etwas noch nicht eingereicht ist." }),
      ], () => {
        const n = lesen(im) ?? 0, r = lesen(rest) ?? 0, v = lesen(vorlauf) ?? 0, j = { ...u.jahre };
        if (![n, r].every(gut)) return "Bitte die Urlaubstage in ganzen oder halben Tagen eintragen, zum Beispiel 30 oder 27,5.";
        for (const [jahr, e] of jahre) {
          const x = lesen(e);
          if (x == null) delete j[jahr]; else if (gut(x)) j[jahr] = x; else return `Bitte die Urlaubstage für ${jahr} in ganzen oder halben Tagen eintragen oder leer lassen.`;
        }
        if (!(Number.isInteger(v) && v >= 0 && v <= 365)) return "Bitte eintragen, wie viele Tage vorher du einreichst, zum Beispiel 14.";
        if (!(Number.isInteger(heilig) && heilig >= 0 && heilig <= 100)) return "Bitte für Heiligabend und Silvester eine Zahl von 0 bis 100 eintragen.";
        return { aktion: "urlaub", stelle: s.ab, urlaub: { tage: n, jahre: j, ab: u.ab !== da && u.tage && r === altRest ? u.ab : da, rest: u.ab !== da && u.tage && r === altRest ? u.rest : r, verfall: verfall.value, vorlauf: v, heilig, tausch: tausch && heilig > 0 && heilig < 100 } };
      });
    }
    _kalenderwahl(k) {
      if (!k.liste.length) return el("section", { className: "karte" }, el("h2", { textContent: "Kalender" }), el("p", { textContent: "Hier kannst du Urlaub in einen Kalender eintragen lassen und „Krank“ daraus übernehmen. Dafür ist noch kein Kalender für dich freigegeben." }));
      const lesen = new Set(k.lesen), ziele = k.liste.filter((x) => x.schreiben);
      const ziel = el("select", {}, el("option", { value: "", textContent: "Nicht eintragen" }), ...ziele.map((x) => el("option", { value: x.id, textContent: x.name, selected: x.id === k.ziel })));
      const worte = [["krank", "Krank"], ["urlaub", "Urlaub"], ["ausgleich", "Überstunden frei"], ["feiertag", "Bezahlt frei, ohne Urlaub zu verbrauchen"]].map(([id, t]) => [id, t, el("textarea", { rows: 3, value: k.worte[id].join(", "), autocomplete: "off" })]);
      return this._formular("kalender", "Kalender", [
        k.fehler ? el("p", { className: "minus", textContent: "⚠ " + k.fehler }) : k.zuletzt ? el("p", { textContent: `Zuletzt abgeglichen um ${uhr(k.zuletzt)} Uhr.` }) : null,
        ziele.length ? [el("label", {}, "Genehmigten Urlaub eintragen in", ziel), el("small", { textContent: "Auch genehmigter Überstundenabbau kommt dorthin. Änderst oder löschst du den Antrag, ändert sich der Termin mit." })] : null,
        el("h3", { textContent: "Krank, Urlaub und Ähnliches übernehmen aus" }),
        ...k.liste.map((x) => this._schalter(x.name, lesen.has(x.id), (an) => { an ? lesen.add(x.id) : lesen.delete(x.id); this._offen("kalender"); })),
        el("small", { textContent: "Es zählen ganztägige Termine, die mit einem der Wörter unten beginnen, zum Beispiel „Krank“. Was du an einem Tag selbst einträgst, geht vor. Nur wenn du im Urlaub krank wirst, bekommst du den Urlaubstag zurück." }),
        el("details", {}, el("summary", { textContent: "Wörter im Kalender" }), el("div", { className: "stapel" }, ...worte.map(([, t, e]) => el("label", {}, t, e)), el("small", { textContent: "Mit Komma trennen. Groß und klein ist egal." }))),
      ].flat(), () => {
        const w = Object.fromEntries(worte.map(([id, , e]) => [id, e.value.split(/[,\n]/).map((x) => x.trim()).filter(Boolean)]));
        if (Object.values(w).flat().some((x) => x.length < 2 || x.length > 40)) return "Jedes Wort braucht 2 bis 40 Zeichen.";
        if (Object.values(w).some((x) => x.length > 40)) return "Bitte höchstens 40 Wörter je Feld.";
        return { aktion: "kalender", kalender: { ziel: ziel.value, lesen: [...lesen], worte: w } };
      });
    }
    /** Karte mit Formular. speichern() gibt einen Fehlertext zurück oder den Befehl. */
    _formular(name, titel, inhalt, speichern) {
      const fehler = el("p", { className: "fehltext", role: "alert", hidden: true });
      const offen = () => this._offen(name);
      return el("form", { className: "karte", noValidate: true, oninput: offen, onsubmit: (ev) => {
        ev.preventDefault();
        const x = speichern();
        fehler.hidden = typeof x !== "string";
        if (typeof x === "string") { fehler.textContent = x; return; }
        this._tun(x, "Gespeichert", name);
      } }, el("h2", { textContent: titel }), ...inhalt, fehler, el("div", { className: "reihe" }, el("button", { className: "knopf haupt", textContent: "Speichern" })));
    }
    _modell(alle, heute, s) {
      const jetzt = s.ab === this._d.stelle, zuletzt = s.bis || "9", modelle = alle.filter((m) => m.ab >= s.ab && m.ab <= zuletzt);
      const da = modelle.filter((m) => m.ab <= (jetzt ? heute : s.ab > heute ? s.ab : zuletzt)).at(-1), m = structuredClone(da), offen = () => this._offen("modell");
      let gilt = jetzt && this._d.konto.ab ? "heute" : "immer";
      const woche = el("input", { value: hm(m.woche), autocomplete: "off", oninput: () => rechnen() }), info = el("p");
      const felder = m.je_tag.map((x) => el("input", { value: hm(x), autocomplete: "off", oninput: () => rechnen() }));
      const ab = el("input", { type: "date", value: jetzt ? heute : s.ab || heute }), abFeld = el("label", { hidden: true }, "Gilt ab", ab);
      const proWoche = el("div", { className: "stapel" }, el("label", {}, "Stunden in der Woche", woche), el("div", { className: "stapel" }, el("small", { textContent: "An diesen Tagen" }), this._wochentage(m.tage, (t) => { m.tage = t; offen(); rechnen(); })));
      const proTag = el("div", { className: "jetag" }, ...felder.map((e, i) => el("label", {}, TAGE[i], e)));
      const rechnen = () => {
        proWoche.hidden = m.modus !== "woche";
        proTag.hidden = m.modus !== "tag";
        const summe = m.modus === "woche" ? minuten(woche.value) : felder.reduce((s, e) => s + minuten(e.value), 0);
        info.textContent = Number.isNaN(summe) ? "Stunden zum Beispiel als 7:42 oder 7,7 eintragen." : m.modus === "tag" ? `Zusammen ${hm(summe)} Std. in der Woche` : m.tage.length ? `Das sind ${hm(Math.round(summe / m.tage.length))} Std. an ${m.tage.length === 1 ? "einem Tag" : m.tage.length + " Tagen"}` : "Bitte mindestens einen Tag wählen.";
      };
      rechnen();
      const text = (x) => x.modus === "tag" ? `${hm(x.je_tag.reduce((a, b) => a + b, 0))} Std. in der Woche, je Tag eingestellt` : `${hm(x.woche)} Std. in der Woche, ${x.tage.map((i) => WOCHE[i]).join(", ")}`;
      return this._formular("modell", "Arbeitszeit", [
        this._wahl("Art der Arbeitszeit", [["woche", "Pro Woche"], ["tag", "Pro Tag"]], m.modus, (x) => { m.modus = x; offen(); rechnen(); }), proWoche, proTag, info,
        el("small", { textContent: "Ab wann gilt das?" }), this._wahl("Ab wann", [...(jetzt ? [["heute", "Ab heute"]] : []), ["datum", "Ab Datum"], ["immer", this._d.stellen.length > 1 ? "Ganze Zeit dort" : "Für alles"]], gilt, (x) => { gilt = x; abFeld.hidden = x !== "datum"; offen(); }), abFeld,
        modelle.length > 1 ? el("div", {}, ...modelle.map((x) => el("div", { className: "eintrag" }, el("div", {}, el("b", { textContent: (x.ab ? `Ab ${datum(x.ab)}` : "Am Anfang") + (x === da && jetzt ? " (gilt jetzt)" : "") }), el("small", { textContent: text(x) })),
          x.ab !== s.ab ? this._sicher("✕", "Löschen?", () => this._tun({ aktion: "modell_weg", ab: x.ab }, "Gelöscht", "modell")) : null))) : null,
      ], () => {
        m.woche = minuten(woche.value);
        m.je_tag = felder.map((e) => minuten(e.value));
        if (m.modus === "woche") { m.je_tag = da.je_tag; if (!(m.woche >= 0 && m.woche <= 10080)) return "Bitte die Stunden in der Woche eintragen, zum Beispiel 38,5."; if (!m.tage.length) return "Bitte mindestens einen Tag wählen."; }
        else { m.woche = da.woche; if (!m.tage.length) m.tage = da.tage; if (m.je_tag.some((x) => !(x >= 0 && x <= 1440))) return "Bitte für jeden Tag Stunden eintragen, zum Beispiel 7:42. An freien Tagen 0."; }
        if (gilt === "datum" && !ab.value) return "Bitte ein Datum wählen.";
        return { aktion: "modell", stelle: s.ab, modell: { ...m, ab: gilt === "immer" ? "" : gilt === "heute" ? heute : ab.value } };
      });
    }
    _stufen(s, heute) {
      const liste = structuredClone(s.liste), feld = el("div", { className: "stapel" }), offen = () => this._offen("stufen");
      let an = s.an;
      const malen = () => feld.replaceChildren(...liste.map((x, i) => {
        const eingabe = (k, w) => el("input", { ...w, oninput: (e) => { x[k] = e.target.value; } });
        return el("div", { className: "stufe" + (an && x.von <= heute && heute <= x.bis ? " jetzt" : "") }, el("div", { className: "kopf" }, el("h3", { textContent: `Stufe ${i + 1}${an && x.von <= heute && heute <= x.bis ? " (läuft)" : ""}` }), this._knopf("✕", () => { liste.splice(i, 1); offen(); malen(); }, "", { "aria-label": `Stufe ${i + 1} entfernen` })),
          el("div", { className: "paar" }, el("label", {}, "Von", eingabe("von", { type: "date", value: x.von })), el("label", {}, "Bis", eingabe("bis", { type: "date", value: x.bis }))),
          el("div", { className: "paar" }, el("label", {}, "Stunden am Tag", eingabe("text", { value: x.text ??= hm(x.min), autocomplete: "off" })),
            el("label", {}, "Höchstens je Woche", eingabe("wtext", { value: x.wtext ??= x.woche ? hm(x.woche) : "", placeholder: "Keine Grenze", autocomplete: "off" }))), this._wochentage(x.tage, (t) => { x.tage = t; offen(); }));
      }), liste.length ? "" : el("p", { textContent: "Noch keine Stufe. Trag sie so ein, wie sie im Plan von deinem Arzt stehen." }));
      const dazu = () => {
        const v = liste.at(-1), von = v?.bis ? plus(v.bis, 1) : heute, vorher = v ? minuten(v.text) || 0 : 0;
        liste.push({ von, bis: plus(von, 13), woche: 0, text: hm(Math.min(vorher + 120, 1440)), tage: v ? [...v.tage] : [0, 1, 2, 3, 4] });
        offen();
        malen();
      };
      malen();
      return this._formular("stufen", "Stufenweise Wiedereingliederung", [
        el("p", { textContent: "Solange eine Stufe läuft, gelten ihre Stunden statt deiner normalen Arbeitszeit. Danach gilt wieder die normale." }),
        this._schalter("Wiedereingliederung", an, (x) => { an = x; offen(); if (an && !liste.length) dazu(); else malen(); }), feld, el("div", { className: "reihe" }, this._knopf("+ Stufe", dazu)),
      ], () => {
        for (const [i, x] of liste.entries()) {
          x.min = minuten(x.text);
          if (!x.von || !x.bis) return `Stufe ${i + 1}: Bitte Anfang und Ende wählen.`;
          if (!(x.min >= 0 && x.min <= 1440)) return `Stufe ${i + 1}: Bitte die Stunden eintragen, zum Beispiel 4 oder 4:30.`;
          x.woche = minuten(x.wtext.trim() || "0");
          if (!(x.woche >= 0 && x.woche <= 10080)) return `Stufe ${i + 1}: Bitte die Höchststunden in der Woche eintragen, zum Beispiel 10, oder leer lassen.`;
          if (!x.tage.length) return `Stufe ${i + 1}: Bitte mindestens einen Tag wählen.`;
        }
        return { aktion: "stufen", stufen: { an, liste: liste.map(({ von, bis, min, woche, tage }) => ({ von, bis, min, woche, tage })) } };
      });
    }
    _grenzen(g) {
      const k = structuredClone(g.kern), r = structuredClone(g.rahmen), offen = () => this._offen("grenzen");
      const zeit = (x, n, name) => el("label", {}, name, el("input", { type: "time", value: x[n], oninput: (e) => { x[n] = e.target.value; } }));
      const kern = el("div", { className: "stapel", hidden: !k.an }, el("div", { className: "paar" }, zeit(k, "von", "Von"), zeit(k, "bis", "Bis")), this._wochentage(k.tage, (t) => { k.tage = t; offen(); }),
        el("small", { textContent: "In dieser Zeit musst du arbeiten, Pausen sind erlaubt. An freien Tagen und in der Wiedereingliederung gilt sie nicht." }));
      const rahmen = el("div", { className: "stapel", hidden: !r.an }, el("div", { className: "paar" }, zeit(r, "von", "Frühestens"), zeit(r, "bis", "Spätestens")),
        this._schalter("Zeit davor und danach nicht mitzählen", r.kappen, (x) => { r.kappen = x; offen(); }), el("small", { textContent: "Gilt auch für Tage, die schon eingetragen sind." }));
      const hoechst = el("input", { value: g.hoechst ? hm(g.hoechst) : "", placeholder: "Keine Grenze", autocomplete: "off" });
      return this._formular("grenzen", "Kernzeit und erlaubte Zeit", [
        this._schalter("Kernarbeitszeit", k.an, (x) => { k.an = x; kern.hidden = !x; offen(); }), kern,
        this._schalter("Erlaubte Arbeitszeit", r.an, (x) => { r.an = x; rahmen.hidden = !x; offen(); }), rahmen,
        el("label", {}, "Höchstens am Tag (Stunden)", hoechst), el("small", { textContent: "Das Arbeitszeitgesetz erlaubt in der Regel höchstens 10 Stunden. Darüber kommt ein Hinweis." }),
      ], () => {
        const m = minuten(hoechst.value || "0");
        if (!(m >= 0 && m <= 1440)) return "Bitte die Stunden am Tag eintragen, zum Beispiel 10.";
        if (!k.von || !k.bis || !r.von || !r.bis) return "Bitte Anfang und Ende eintragen.";
        if (!k.tage.length) return "Bitte mindestens einen Tag für die Kernarbeitszeit wählen.";
        return { aktion: "grenzen", stelle: this._offeneStelle(), grenzen: { kern: k, rahmen: r, hoechst: m } };
      });
    }
    _angaben({ person, arbeitgeber }) {
      const feld = (w, name, mehr = {}) => [el("input", { value: w, maxLength: 120, ...mehr }), name];
      const p = { name: feld(person.name, "Dein Name", { autocomplete: "name", maxLength: 80 }), nummer: feld(person.nummer, "Personalnummer", { maxLength: 40, autocomplete: "off" }) };
      const a = { firma: feld(arbeitgeber.firma, "Firma", { autocomplete: "organization" }), abteilung: feld(arbeitgeber.abteilung, "Abteilung"), strasse: feld(arbeitgeber.strasse, "Straße und Hausnummer", { autocomplete: "off" }), ort: feld(arbeitgeber.ort, "PLZ und Ort", { autocomplete: "off" }),
        ansprechpartner: feld(arbeitgeber.ansprechpartner, "Ansprechpartner", { autocomplete: "off" }), email: feld(arbeitgeber.email, "E-Mail für den Stundenzettel", { type: "email", autocomplete: "off" }), telefon: feld(arbeitgeber.telefon, "Telefon", { type: "tel", autocomplete: "off" }) };
      const zeigen = (x) => el("div", { className: "drei" }, ...Object.values(x).map(([e, t]) => el("label", {}, t, e))), lesen = (x) => Object.fromEntries(Object.entries(x).map(([k, [e]]) => [k, e.value.trim()]));
      return this._formular("angaben", "Angaben für den Stundenzettel", [el("p", { textContent: "Steht oben auf dem Stundenzettel. Alles ist freiwillig." }), zeigen(p), el("h3", { textContent: "Arbeitgeber" }), zeigen(a)],
        () => a.email[0].value.trim() && !a.email[0].checkValidity() ? "Die E-Mail-Adresse stimmt so nicht." : { aktion: "angaben", stelle: this._offeneStelle(), angaben: { person: lesen(p), arbeitgeber: lesen(a) } });
    }
    _rechnen(r) {
      let pflicht = r.pflichtpause;
      const land = el("select", {}, ...Object.entries(LAENDER).map(([k, t]) => el("option", { value: k, textContent: t, selected: k === r.land })));
      const land2 = el("select", {}, ...Object.entries(LAENDER).filter(([k]) => k !== "keine").map(([k, t]) => el("option", { value: k, textContent: k ? t : "Keins", selected: k === (r.land2 || "") })));
      const ab = el("input", { type: "date", value: r.konto_ab }), start = el("input", { value: (r.konto_start < 0 ? "-" : "") + hm(Math.abs(r.konto_start)), autocomplete: "off" });
      return this._formular("rechnen", "Pausen, Feiertage, Überstunden", [
        this._schalter("Pflichtpause abziehen", pflicht, (x) => { pflicht = x; this._offen("rechnen"); }),
        el("small", { textContent: "Fehlt Pause, werden über 6 Stunden 30 Minuten und über 9 Stunden 45 Minuten abgezogen." }),
        el("h3", { textContent: "Feiertage" }), el("div", { className: "drei" }, el("label", {}, "Bundesland der Arbeit", land), el("label", {}, "Zweites Bundesland, zum Beispiel Wohnort", land2)),
        el("small", { textContent: "Arbeitsfrei sind die Feiertage im Bundesland der Arbeit. Die aus dem zweiten werden angezeigt, an ihnen musst du trotzdem arbeiten." }),
        el("h3", { textContent: "Überstunden" }), el("div", { className: "drei" }, el("label", {}, "Überstunden zählen ab", ab), el("label", {}, "Überstunden an diesem Tag", start)),
        el("small", { textContent: "Ohne Datum wird ab deinem ersten Stempel gezählt. Minusstunden mit einem Minus davor, zum Beispiel -3:30." }),
      ], () => {
        const m = minuten(start.value || "0");
        return Number.isNaN(m) ? "Bitte die Überstunden zum Beispiel als 12:30 oder -3 eintragen." : { aktion: "rechnen", stelle: this._offeneStelle(), rechnen: { pflichtpause: pflicht, land: land.value, land2: land2.value, konto_ab: ab.value, konto_start: m } };
      });
    }
  }
  customElements.define("kira-arbeitszeit", Arbeitszeit);

  // Karte für das Dashboard in Home Assistant
  class Karte extends HTMLElement {
    setConfig() {}
    connectedCallback() {
      this._uhr = setInterval(() => this._laden(), 60000);
      this._sicht = () => this._laden();
      document.addEventListener("visibilitychange", this._sicht);
      this._laden();
    }
    disconnectedCallback() { clearInterval(this._uhr); document.removeEventListener("visibilitychange", this._sicht); }
    set hass(h) {
      const erst = !this._hass;
      this._hass = h;
      if (erst) this._laden();
    }
    async _ruf(anfrage) {
      try { return await this._hass.callWS({ type: "kiraportal/arbeitszeit", anfrage }); }
      catch (e) { throw e?.message ? e : new TypeError("Keine Verbindung"); } // ist die Leitung weg, kommt nur eine Nummer
    }
    async _laden() {
      if (!this._hass || !this.isConnected || document.hidden || !window.kiraAnordnung) return void (this._hass && !window.kiraAnordnung && setTimeout(() => this._laden(), 300));
      try {
        const d = await this._ruf({ aktion: "lesen" });
        if (!this._d) {
          this._d = el("kira-arbeitszeit");
          this._d.api = (b) => this._ruf(b);
          this._d.adresse = async (u) => (await this._hass.callWS({ type: "auth/sign_path", path: u.replace("/api/", "/api/kiraportal/"), expires: 86400 })).path;
        }
        this._d.daten = d;
        if (!this._d.isConnected) this.replaceChildren(this._d);
      } catch (e) {
        if (!this._d?.isConnected) this.replaceChildren(el("p", { style: "margin:0;padding:24px 16px;text-align:center", textContent: e instanceof TypeError ? "Die Arbeitszeit ist gerade nicht erreichbar." : e.message }));
      }
    }
    getCardSize() { return 14; }
    getGridOptions() { return { columns: "full" }; }
  }
  customElements.define("kiraportal-arbeitszeit", Karte);
  (window.customCards = window.customCards || []).push({ type: "kiraportal-arbeitszeit", name: "KiraPortal Arbeitszeit", description: "Stempeln, Zeiten und Stundenzettel" });
})();
