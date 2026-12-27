// Designer für den Lichtvorhang: malen und animieren auf 40 x 26 Punkten.
// Läuft im Portal und als Karte „custom:kiraportal-designer“ im Dashboard. Beide geben nur an, wohin die Befehle gehen (api).
(() => {
  if (customElements.get("kira-designer")) return;
  const B = 40, H = 26, P = 14, N = B * H * 3, MERK = "kira-designer";
  const FARBEN = ["#ffffff", "#ffb464", "#ff0000", "#ff5a00", "#ffc800", "#00ff00", "#00a040", "#00dcc8", "#00a0ff", "#003cff", "#a000ff", "#ff008c", "#8b4513", "#777777", "#000000"];
  const ZEICHEN = "❤️ ⭐ 🎄 🎅 ⛄ 🎁 ❄️ 🔥 🌈 ☀️ 🌙 ☁️ 🌸 🌻 🌲 🎃 👻 💀 🐱 🐶 🦊 🐰 🦋 🐠 🚀 🚗 ⚽ 🎂 🎈 🎉 😀 😎 😍 👍 ☕ 🏠 ⚡ 🎵 👑 💎".split(" ");
  const BILD = {
    stift: "M4 20l1-4L16 5l3 3L8 19ZM14 7l3 3", radierer: "M8 19l-4-4 9-9 6 6-7 7ZM8 19h12M9 10l6 6", eimer: "M5 12l7-7 7 7-7 7ZM5 12h14M20 16v3M10 3l3 3",
    linie: "M5 19L19 5", rechteck: "M4 6h16v12H4Z", kreis: "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16Z", pipette: "M4 20l1-4 8-8 3 3-8 8ZM12 7l5 5M15 9l4-4",
    schieben: "M12 3v18M3 12h18M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3", text: "M5 6V4h14v2M12 4v16M9 20h6", zeichen: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM8.500 10v.01M15.500 10v.01M8 14.500c2 3 6 3 8 0",
    foto: "M4 5h16v14H4ZM4 16l5-5 4 4 3-3 4 4M15.500 9v.01", effekt: "M12 3v5M12 16v5M3 12h5M16 12h5M6 6l3 3M15 15l3 3M18 6l-3 3M9 15l-3 3", zurueck: "M9 6L4 11l5 5M4 11h10a5 5 0 0 1 0 10h-3", vor: "M15 6l5 5-5 5M20 11H10a5 5 0 0 0 0 10h3",
    spiegel: "M12 3v18M9 7L3 17h6ZM15 7l6 10h-6Z", leeren: "M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13", spielen: "M7 4l13 8-13 8Z", halt: "M7 5v14M17 5v14", neu: "M12 5v14M5 12h14", kopie: "M8 8h12v12H8ZM16 8V4H4v12h4", links: "M15 5l-7 7 7 7", rechts: "M9 5l7 7-7 7",
  };
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith("on") ? e.addEventListener(n.slice(2), v) : n in e ? e[n] = v : e.setAttribute(n, v);
    e.append(...k.filter((x) => x != null));
    return e;
  };
  const symbol = (n) => {
    const ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg"), p = document.createElementNS(ns, "path");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("aria-hidden", "true");
    p.setAttribute("d", BILD[n]);
    s.append(p);
    return s;
  };
  const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  const hex = (f) => "#" + [...f].map((x) => x.toString(16).padStart(2, "0")).join("");
  const leer = () => new Uint8ClampedArray(N);
  const klemmen = (x, a, b) => Math.max(a, Math.min(b, x));
  const kodieren = (px) => btoa(String.fromCharCode(...px));
  const lesen = (s) => Uint8ClampedArray.from(atob(s), (c) => c.charCodeAt(0));
  const zufall = (n) => { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); };
  // Schrift, Zeichen und Fotos: normal zeichnen lassen und daraus die Punkte nehmen. a ist die Deckkraft
  const flaeche = (b, h) => { const c = el("canvas", { width: b, height: h }); return [c, c.getContext("2d", { willReadFrequently: true })]; };
  function schrift(text, gross, farbe) {
    const [, m] = flaeche(1, 1), art = `bold ${gross}px "Arial", "Roboto", sans-serif`;
    m.font = art;
    const b = Math.max(1, Math.ceil(m.measureText(text).width) + 2), h = Math.ceil(gross * 1.25), [, c] = flaeche(b, h);
    c.font = art;
    c.textBaseline = "middle";
    c.fillStyle = "#fff";
    c.fillText(text, 1, h / 2);
    const d = c.getImageData(0, 0, b, h).data, px = new Uint8ClampedArray(b * h * 4);
    for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 115) px.set([...farbe, 255], i);
    return { b, h, px };
  }
  function zeichenbild(z, gross) {
    const [g, c] = flaeche(gross * 6, gross * 6), [, k] = flaeche(gross, gross);
    c.font = `${gross * 4.900}px sans-serif`;
    c.textAlign = "center";
    c.textBaseline = "middle";
    c.fillStyle = "#fff";
    c.fillText(z, g.width / 2, g.height / 2 + gross * 0.3, g.width);
    k.imageSmoothingQuality = "high";
    k.drawImage(g, 0, 0, gross, gross);
    const px = k.getImageData(0, 0, gross, gross).data;
    for (let i = 3; i < px.length; i += 4) px[i] = px[i] > 90 ? 255 : 0;
    return { b: gross, h: gross, px };
  }

  const STIL = `
:host { display: block; color: #e6edf6; font: 16px/1.45 Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; --blau: #3b82f6; --tuerkis: #2dd4bf; --leise: #a9b6c6; --rand: #2b3646; --panel: #131a24; --tief: #0a0d12; }
* { box-sizing: border-box; } [hidden] { display: none !important; }
button, input { font: inherit; color: inherit; } button { cursor: pointer; white-space: nowrap; }
:focus-visible { outline: 2px solid var(--tuerkis); outline-offset: 2px; }
svg { width: 22px; height: 22px; flex: none; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
.haupt > div { display: contents; } .k1 { order: 1; } .k2 { order: 2; } .k3 { order: 3; } .k4 { order: 4; } .k5 { order: 5; }
.alles { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); }
.kasten { padding: 14px; background: var(--panel); border: 1px solid var(--rand); border-radius: 14px; }
.haupt { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); }
.feld { display: block; width: 100%; touch-action: none; cursor: crosshair; background: #07090d; border: 1px solid #1e3a5f; border-radius: 10px; }
.reihe { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.reihe > input[type=text] { flex: 1 1 150px; min-width: 0; }
.werkzeuge { display: grid; grid-template-columns: repeat(auto-fill, minmax(66px, 1fr)); gap: 6px; }
.werkzeuge button { display: grid; justify-items: center; gap: 2px; min-height: 54px; padding: 6px 2px; font-size: .74rem; color: var(--leise); background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; }
.werkzeuge button[aria-pressed=true] { color: #0e1116; background: var(--tuerkis); border-color: var(--tuerkis); font-weight: 600; }
.knopf { display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 44px; padding: 0 14px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; }
.knopf:hover { border-color: var(--blau); } .knopf:disabled { opacity: .45; cursor: default; }
.knopf[aria-pressed=true] { border-color: var(--tuerkis); color: var(--tuerkis); }
.knopf.stark { background: #2563eb; border-color: #2563eb; color: #fff; font-weight: 600; } .knopf.weg { border-color: #f87171; color: #fca5a5; }
.farben { display: grid; grid-template-columns: repeat(auto-fill, minmax(34px, 1fr)); gap: 6px; }
.farben button { aspect-ratio: 1; min-height: 34px; padding: 0; border: 2px solid rgba(255,255,255,.18); border-radius: 9px; }
.farben button[aria-pressed=true] { border-color: #fff; box-shadow: 0 0 0 2px var(--tuerkis); }
input[type=text] { min-height: 44px; padding: 0 12px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; }
input[type=color] { width: 52px; height: 44px; padding: 3px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; cursor: pointer; }
input[type=range] { flex: 1 1 140px; min-width: 0; min-height: 36px; accent-color: var(--tuerkis); }
label { display: inline-flex; align-items: center; gap: 8px; color: var(--leise); font-size: .9rem; } label.breit { flex: 1 1 220px; }
h3 { margin: 0; font-size: 1rem; } p { margin: 0; color: var(--leise); font-size: .9rem; }
.auswahl { display: grid; grid-template-columns: repeat(auto-fill, minmax(44px, 1fr)); gap: 6px; }
.auswahl button { min-height: 44px; padding: 0; font-size: 1.4rem; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; }
.auswahl button[aria-pressed=true] { border-color: var(--tuerkis); }
.film { display: flex; gap: 8px; overflow-x: auto; padding: 4px 2px 8px; }
.film button { position: relative; flex: 0 0 92px; padding: 3px; background: var(--tief); border: 2px solid var(--rand); border-radius: 9px; }
.film button[aria-pressed=true] { border-color: var(--tuerkis); } .film canvas { display: block; width: 100%; border-radius: 5px; } .film span { font-size: .75rem; color: var(--leise); }
.sammlung { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; }
.sammlung > div { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; padding: 8px; background: var(--tief); border: 1px solid var(--rand); border-radius: 12px; min-width: 0; }
.sammlung canvas { display: block; width: 100%; border-radius: 7px; } .sammlung b { display: block; font-weight: 600; overflow-wrap: anywhere; } .sammlung small { color: var(--leise); }
.sammlung .oeffnen { display: grid; grid-template-columns: minmax(0, 1fr); gap: 6px; padding: 0; text-align: left; white-space: normal; background: none; border: 0; }
.sammlung .knopf { flex: 1; min-height: 40px; padding: 0 8px; font-size: .85rem; }
.meldung { position: fixed; pointer-events: none; z-index: 9; left: 16px; right: 16px; bottom: calc(92px + env(safe-area-inset-bottom)); max-width: 480px; margin: 0 auto; padding: 10px 14px; color: #ccfbf1; background: #0f2f2c; border: 1px solid var(--tuerkis); border-radius: 10px; } .meldung.schlecht { color: #fecaca; background: #3b1d1d; border-color: #f87171; }
@media (min-width: 900px) { .haupt { grid-template-columns: minmax(0, 1fr) 340px; align-items: start; } .haupt > div { display: grid; } }
`;

  class Designer extends HTMLElement {
    connectedCallback() {
      if (this._da) return this._neuZeichnen();
      this._da = true;
      this._grenzen = { bilder: 5, kurz: 100, lang: 5000 };
      this._bilder = [{ ms: 250, px: leer() }];
      this._nr = 0;
      this._id = "";
      this._name = "";
      this._farbe = "#ff0000";
      this._werkzeug = "stift";
      this._dicke = 1;
      this._weg = [];
      this._hin = [];
      this._liste = [];
      this._senden = false;
      try {
        const m = JSON.parse(localStorage.getItem(MERK));
        if (m?.bilder?.length) this._setzen({ id: m.id || "", name: m.name || "", bilder: m.bilder });
      } catch { /* nichts gemerkt */ }
      this._bauen();
      this._neuZeichnen();
      if (this._api) this._holen();
    }

    disconnectedCallback() { this._halt(); }

    set api(f) {
      const erst = !this._api;
      this._api = f;
      if (erst && this._da) this._holen();
    }

    // ----- Verbindung
    async _befehl(d) {
      try {
        const r = await this._api(d);
        if (r.entwuerfe) {
          this._liste = r.entwuerfe;
          this._senden = r.senden;
          this._grenzen = r.grenzen;
          this._sammeln();
        }
        return r;
      } catch (e) {
        this._sagen(e?.message || "Keine Verbindung. Dein Bild ist auf diesem Gerät gemerkt.", true);
        return null;
      }
    }
    _holen() { return this._befehl({ aktion: "liste" }); }
    async _speichern() {
      const name = this._f.name.value.trim();
      if (!name) {
        this._f.name.focus();
        this._sagen("Gib deinem Bild erst einen Namen.", true);
        return false;
      }
      this._name = name;
      this._f.speichern.disabled = true;
      const r = await this._befehl({ aktion: "speichern", entwurf: { id: this._id, name, bilder: this._bilder.map((b) => ({ ms: b.ms, rgb: kodieren(b.px) })) } });
      this._f.speichern.disabled = false;
      if (!r) return false;
      // Auch nach „Zurück“ bleibt es derselbe Entwurf
      const alt = this._id;
      for (let i = this._weg.length - 1; i >= 0 && this._weg[i].id === alt; i--) this._weg[i].id = r.id;
      this._id = r.id;
      this._merken();
      this._sagen(`„${name}“ ist gespeichert.`);
      return true;
    }
    async _zeigen(id) {
      if (this._schickt) return;
      this._schickt = true;
      this._sagen("Wird an den Vorhang geschickt, das dauert ein paar Sekunden …", false, true);
      if (await this._befehl({ aktion: "zeigen", id })) this._sagen("Das Bild ist unterwegs zum Vorhang.");
      this._schickt = false;
    }
    _sagen(text, schlecht = false, bleibt = false) {
      const m = this._f.meldung;
      m.textContent = text;
      m.hidden = !text;
      m.classList.toggle("schlecht", schlecht);
      clearTimeout(this._uhr);
      if (text && !bleibt) this._uhr = setTimeout(() => { m.hidden = true; }, 6000);
    }

    // ----- Stand, Rückgängig
    _stand() { return { id: this._id, name: this._name, nr: this._nr, bilder: this._bilder.map((b) => ({ ms: b.ms, px: b.px.slice() })) }; }
    _halten() {
      this._weg.push(this._stand());
      if (this._weg.length > 60) this._weg.shift();
      this._hin = [];
    }
    _setzen(s) {
      this._id = s.id;
      this._name = s.name;
      this._bilder = s.bilder.map((b) => ({ ms: b.ms, px: b.px ? b.px.slice() : lesen(b.rgb) })).filter((b) => b.px.length === N);
      if (!this._bilder.length) this._bilder = [{ ms: 250, px: leer() }];
      const alt = this._bilder, n = this._grenzen.bilder;
      if (alt.length > n) { // von früher: gleichmäßig kürzen, mehr spielt der Vorhang nicht ab
        this._bilder = Array.from({ length: n }, (_, i) => alt[Math.floor(i * alt.length / n)]);
        if (this._f) this._sagen(`Auf ${n} Bilder gekürzt, mehr spielt der Vorhang nicht ab.`);
      }
      this._nr = klemmen(s.nr ?? 0, 0, this._bilder.length - 1);
      if (this._f) this._f.name.value = this._name;
    }
    _schritt(von, nach) {
      if (!von.length) return;
      this._halt();
      nach.push(this._stand());
      this._setzen(von.pop());
      this._neuZeichnen();
    }
    _merken() {
      try {
        localStorage.setItem(MERK, JSON.stringify({ id: this._id, name: this._name, bilder: this._bilder.map((b) => ({ ms: b.ms, rgb: kodieren(b.px) })) }));
      } catch { /* voll oder gesperrt */ }
    }
    get _px() { return this._bilder[this._nr].px; }

    // ----- Zeichnen
    _punkt(px, x, y, f) {
      if (x < 0 || y < 0 || x >= B || y >= H) return;
      px.set(f, (y * B + x) * 3);
      if (this._spiegeln) px.set(f, (y * B + B - 1 - x) * 3);
    }
    _tupfer(px, x, y, f) {
      const d = this._dicke, o = Math.floor((d - 1) / 2);
      for (let i = 0; i < d; i++) for (let j = 0; j < d; j++) this._punkt(px, x - o + i, y - o + j, f);
    }
    _strich(px, a, b, f) {
      const n = Math.max(Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]), 1);
      for (let i = 0; i <= n; i++) this._tupfer(px, Math.round(a[0] + (b[0] - a[0]) * i / n), Math.round(a[1] + (b[1] - a[1]) * i / n), f);
    }
    _form(px, a, b, f) {
      const [x1, x2] = [a[0], b[0]].sort((p, q) => p - q), [y1, y2] = [a[1], b[1]].sort((p, q) => p - q);
      if (this._werkzeug === "linie") return this._strich(px, a, b, f);
      const mx = (x1 + x2) / 2, my = (y1 + y2) / 2, rx = (x2 - x1) / 2 + 0.5, ry = (y2 - y1) / 2 + 0.5, d = this._dicke;
      const drin = (x, y, w) => this._werkzeug === "rechteck" ? x >= x1 + w && x <= x2 - w && y >= y1 + w && y <= y2 - w
        : rx - w > 0 && ry - w > 0 && ((x - mx) / (rx - w)) ** 2 + ((y - my) / (ry - w)) ** 2 <= 1;
      for (let x = Math.max(0, x1); x <= Math.min(B - 1, x2); x++) for (let y = Math.max(0, y1); y <= Math.min(H - 1, y2); y++) if (drin(x, y, 0) && (this._voll || !drin(x, y, d))) this._punkt(px, x, y, f);
    }
    _fuellen(px, x, y, f) {
      const alt = px.slice((y * B + x) * 3, (y * B + x) * 3 + 3).join();
      if (alt === f.join()) return;
      const offen = [[x, y]];
      while (offen.length) {
        const [a, b] = offen.pop(), i = (b * B + a) * 3;
        if (a < 0 || b < 0 || a >= B || b >= H || px.slice(i, i + 3).join() !== alt) continue;
        px.set(f, i);
        offen.push([a + 1, b], [a - 1, b], [a, b + 1], [a, b - 1]);
      }
    }
    _stempeln(px, s, x0, y0) {
      for (let y = 0; y < s.h; y++) for (let x = 0; x < s.b; x++) {
        const i = (y * s.b + x) * 4, a = x0 + x, b = y0 + y;
        if (s.px[i + 3] && a >= 0 && b >= 0 && a < B && b < H) px.set(s.px.slice(i, i + 3), (b * B + a) * 3);
      }
    }
    _stempel() {
      if (this._werkzeug === "text") return schrift(this._f.text.value || "Text", Number(this._f.gross.value), rgb(this._farbe));
      return zeichenbild(this._zeichen || "❤️", Number(this._f.zgross.value));
    }
    _verschoben(px, dx, dy) {
      const neu = leer();
      for (let y = 0; y < H; y++) for (let x = 0; x < B; x++) neu.set(px.slice((y * B + x) * 3, (y * B + x) * 3 + 3), ((((y + dy) % H + H) % H) * B + ((x + dx) % B + B) % B) * 3);
      return neu;
    }

    _wo(e) {
      const r = this._f.feld.getBoundingClientRect();
      return [Math.floor((e.clientX - r.left - 1) / (r.width - 2) * B), Math.floor((e.clientY - r.top - 1) / (r.height - 2) * H)];
    }
    _runter(e) {
      if (e.button || this._zug) return;
      e.preventDefault();
      this._halt();
      const p = this._wo(e).map((v, i) => klemmen(v, 0, (i ? H : B) - 1));
      if (this._werkzeug === "pipette") {
        this._farbwahl(hex(this._px.slice((p[1] * B + p[0]) * 3, (p[1] * B + p[0]) * 3 + 3)));
        return this._waehlen("stift");
      }
      this._f.feld.setPointerCapture(e.pointerId);
      this._halten();
      this._zug = { start: p, letzter: p, grund: this._px.slice(), finger: e.pointerId, stempel: ["text", "zeichen"].includes(this._werkzeug) ? this._stempel() : null };
      if (this._werkzeug === "eimer") this._fuellen(this._px, ...p, rgb(this._farbe));
      this._ziehen(p);
    }
    _ziehen(p) {
      const z = this._zug, f = this._werkzeug === "radierer" ? [0, 0, 0] : rgb(this._farbe);
      if (["stift", "radierer"].includes(this._werkzeug)) this._strich(this._px, z.letzter, p, f);
      else if (this._werkzeug !== "eimer") {
        this._bilder[this._nr].px = this._werkzeug === "schieben" ? this._verschoben(z.grund, p[0] - z.start[0], p[1] - z.start[1]) : z.grund.slice();
        if (z.stempel) this._stempeln(this._px, z.stempel, p[0] - Math.floor(z.stempel.b / 2), p[1] - Math.floor(z.stempel.h / 2));
        else if (this._werkzeug !== "schieben") this._form(this._px, z.start, p, f);
      }
      z.letzter = p;
      this._malen();
    }
    _hoch(e, abbruch = false) {
      if (!this._zug || e.pointerId !== this._zug.finger) return;
      if (abbruch) {
        this._bilder[this._nr].px = this._zug.grund;
        this._weg.pop();
      }
      this._zug = null;
      this._neuZeichnen();
    }

    _punkte(c, px, p, davor) {
      const k = c.getContext("2d");
      if (c.width !== B * p) { c.width = B * p; c.height = H * p; }
      k.fillStyle = "#07090d";
      k.fillRect(0, 0, c.width, c.height);
      for (let i = 0; i < B * H; i++) {
        const f = px.subarray(i * 3, i * 3 + 3), an = f[0] + f[1] + f[2] > 0, x = i % B, y = Math.floor(i / B);
        const v = !an && davor ? davor.subarray(i * 3, i * 3 + 3) : null;
        k.fillStyle = an ? `rgb(${f.join()})` : v && v[0] + v[1] + v[2] > 0 ? `rgba(${v.join()},.28)` : "#171e29";
        if (p < 6) k.fillRect(x * p, y * p, p - (p > 3 ? 1 : 0), p - (p > 3 ? 1 : 0));
        else {
          k.beginPath();
          k.arc((x + 0.5) * p, (y + 0.5) * p, p * 0.4, 0, 7);
          k.fill();
        }
      }
    }
    _malen() { this._punkte(this._f.feld, this._px, P, this._haut && !this._spielt && this._nr ? this._bilder[this._nr - 1].px : null); }
    _neuZeichnen() {
      if (!this._f) return;
      const f = this._f, n = this._bilder.length;
      this._malen();
      f.film.replaceChildren(...this._bilder.map((b, i) => {
        const c = el("canvas");
        this._punkte(c, b.px, 3);
        return el("button", { type: "button", "aria-pressed": String(i === this._nr), "aria-label": `Bild ${i + 1}`, onclick: () => { this._halt(); this._nr = i; this._neuZeichnen(); } }, c, el("span", { textContent: i + 1 }));
      }));
      const da = f.film.children[this._nr];
      if (da) f.film.scrollLeft = da.offsetLeft - f.film.offsetLeft - f.film.clientWidth / 2 + 46;
      f.zahl.textContent = n === 1 ? "Ein Bild" : `${n} Bilder`;
      f.weg.disabled = !this._weg.length;
      f.hin.disabled = !this._hin.length;
      f.neu.disabled = f.kopie.disabled = n >= this._grenzen.bilder;
      f.raus.disabled = f.spielen.disabled = n < 2;
      f.links.disabled = !this._nr;
      f.rechts.disabled = this._nr >= n - 1;
      f.tempo.value = this._bilder[this._nr].ms;
      f.ms.textContent = `${(this._bilder[this._nr].ms / 1000).toLocaleString("de-DE")} s`;
      this._merken();
    }

    // ----- Animation
    _halt() {
      if (!this._spielt) return;
      clearTimeout(this._spielt);
      this._spielt = 0;
      this._knopfbild();
    }
    _knopfbild() {
      this._f.spielen.setAttribute("aria-label", this._spielt ? "Anhalten" : "Abspielen");
      this._f.spielen.replaceChildren(symbol(this._spielt ? "halt" : "spielen"), this._spielt ? "Anhalten" : "Abspielen");
    }
    _spielen() {
      if (this._spielt) { this._halt(); return this._neuZeichnen(); }
      const weiter = () => {
        this._nr = (this._nr + 1) % this._bilder.length;
        this._malen();
        [...this._f.film.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === this._nr)));
        this._spielt = setTimeout(weiter, this._bilder[this._nr].ms);
      };
      this._spielt = setTimeout(weiter, this._bilder[this._nr].ms);
      this._knopfbild();
    }
    _bildrein(px) {
      this._halt();
      this._halten();
      this._bilder.splice(this._nr + 1, 0, { ms: this._bilder[this._nr].ms, px });
      this._nr++;
      this._neuZeichnen();
    }
    _tauschen(d) {
      this._halt();
      this._halten();
      const [b] = this._bilder.splice(this._nr, 1);
      this._nr += d;
      this._bilder.splice(this._nr, 0, b);
      this._neuZeichnen();
    }
    _film(bilder, ms) {
      this._halt();
      this._halten();
      this._bilder = bilder.map((px) => ({ ms: klemmen(Math.round(ms), this._grenzen.kurz, this._grenzen.lang), px }));
      this._nr = 0;
      this._neuZeichnen();
      if (this._bilder.length > 1) this._spielen();
    }
    // Für eine Laufschrift hat der Vorhang zu wenige Bilder. Jedes Bild zeigt so viele Wörter, wie nebeneinander passen
    _woerter() {
      const grund = this._px.slice(), malen = (t) => schrift(t, Number(this._f.gross.value), rgb(this._farbe)), teile = [];
      for (const w of (this._f.text.value.trim() || "Text").split(/\s+/)) {
        const mit = teile.length ? `${teile.at(-1)} ${w}` : w;
        if (teile.length && malen(mit).b <= B) teile[teile.length - 1] = mit; else teile.push(w);
      }
      if (teile.length > this._grenzen.bilder) return this._sagen(`Der Text braucht ${teile.length} Bilder, der Vorhang kann ${this._grenzen.bilder}. Nimm eine kleinere Schrift oder weniger Wörter.`, true);
      this._film(teile.map((t) => {
        const px = grund.slice(), s = malen(t);
        this._stempeln(px, s, Math.floor((B - s.b) / 2), Math.floor((H - s.h) / 2));
        return px;
      }), 3000);
    }
    _effekt(art) {
      const g = this._px.slice(), n = Math.min(this._grenzen.bilder, art === "blinken" ? 2 : 12);
      const alle = (f) => Array.from({ length: n }, (_, i) => { const px = g.slice(); f(px, i); return px; });
      const mal = (px, k) => { for (let j = 0; j < N; j++) px[j] *= k; };
      const frei = (px, j) => px[j] + px[j + 1] + px[j + 2] === 0;
      if (art === "blinken") return this._film([g, leer()], 500);
      if (art === "pulsieren") return this._film(alle((px, i) => mal(px, 0.62 + 0.38 * Math.cos(i / n * 2 * Math.PI))), 300);
      if (art === "schieben") return this._film(Array.from({ length: n }, (_, i) => this._verschoben(g, -Math.round(B * i / n), 0)), 300);
      if (art === "schnee") return this._film(alle((px, i) => {
        for (let k = 0; k < 34; k++) {
          const x = Math.floor(zufall(k) * B), y = (Math.floor(zufall(k + 99) * H) + Math.round(i * H / n) * (k % 2 + 1)) % H, j = (y * B + x) * 3;
          if (frei(px, j)) px.set(k % 2 ? [255, 255, 255] : [150, 185, 230], j);
        }
      }), 300);
      if (art === "funkeln") return this._film(alle((px, i) => {
        for (let k = 0; k < 70; k++) {
          const j = Math.floor(zufall(k * 3 + 1) * B * H) * 3, h = Math.max(0, Math.sin((i / n + zufall(k)) * 2 * Math.PI));
          if (frei(g, j)) px.set([255 * h, 240 * h, 190 * h], j);
        }
      }), 300);
      // Regenbogen: alles, was leuchtet, wechselt durch die Farben
      this._film(alle((px, i) => {
        for (let j = 0; j < N; j += 3) {
          const h = Math.max(px[j], px[j + 1], px[j + 2]), w = ((j / 3 % B) / B + i / n) * 2 * Math.PI;
          if (h) px.set([0, 2, 4].map((o) => h * (0.5 + 0.5 * Math.cos(w - o * Math.PI / 3))), j);
        }
      }), 300);
    }
    async _foto(datei) {
      if (!datei) return;
      try {
        const bild = await createImageBitmap(datei);
        const [, c] = flaeche(B, H), k = Math.max(B / bild.width, H / bild.height), b = bild.width * k, h = bild.height * k;
        // In Schritten verkleinern, sonst bleibt von einem großen Foto nur Rauschen
        let q = bild, w = bild.width, v = bild.height;
        while (w > b * 2 && v > h * 2) {
          w = Math.ceil(w / 2);
          v = Math.ceil(v / 2);
          const [n, x] = flaeche(w, v);
          x.drawImage(q, 0, 0, w, v);
          q = n;
        }
        c.imageSmoothingQuality = "high";
        c.drawImage(q, (B - b) / 2, (H - h) / 2, b, h);
        const d = c.getImageData(0, 0, B, H).data;
        this._halt();
        this._halten();
        for (let i = 0; i < B * H; i++) {
          // Mehr Farbe: auf Leuchtpunkten wirken Fotos sonst blass
          const f = [d[i * 4], d[i * 4 + 1], d[i * 4 + 2]], m = (f[0] + f[1] + f[2]) / 3;
          this._px.set(f.map((x) => m * 0.9 + (x - m) * 1.45), i * 3);
        }
        this._neuZeichnen();
      } catch {
        this._sagen("Dieses Bild kann ich nicht öffnen.", true);
      }
    }
    _verlauf() {
      this._halt();
      this._halten();
      const a = rgb(this._farbe), b = rgb(this._f.zweite.value);
      for (let y = 0; y < H; y++) for (let x = 0; x < B; x++) this._px.set(a.map((v, i) => v + (b[i] - v) * y / (H - 1)), (y * B + x) * 3);
      this._neuZeichnen();
    }

    // ----- Oberfläche
    _farbwahl(f) {
      this._farbe = f;
      this._f.farbe.value = f;
      for (const b of this._f.farben.children) b.setAttribute("aria-pressed", String(b.title === f));
    }
    _waehlen(w) {
      this._werkzeug = w;
      for (const b of this._f.werkzeuge.children) if (b.dataset.werkzeug) b.setAttribute("aria-pressed", String(b.dataset.werkzeug === w));
      for (const [n, k] of Object.entries(this._f.kaesten)) k.hidden = n !== w;
      this._f.strich.hidden = !["stift", "radierer", "linie", "rechteck", "kreis"].includes(w);
      this._f.voll.hidden = !["rechteck", "kreis"].includes(w);
    }
    _sammeln() {
      const f = this._f;
      f.zeigen.disabled = !this._senden;
      f.hinweis.hidden = this._senden;
      f.sammlung.replaceChildren(...this._liste.map((e) => {
        const c = el("canvas");
        this._punkte(c, lesen(e.vorschau), 4);
        const weg = el("button", { type: "button", className: "knopf", textContent: "Löschen", hidden: !e.mein, onclick: async () => {
          if (weg.dataset.sicher) return this._befehl({ aktion: "loeschen", id: e.id }).then((r) => { if (r && e.id === this._id) this._id = ""; });
          weg.dataset.sicher = "1";
          weg.textContent = "Wirklich?";
          weg.classList.add("weg");
          setTimeout(() => { delete weg.dataset.sicher; weg.textContent = "Löschen"; weg.classList.remove("weg"); }, 4000);
        } });
        return el("div", {},
          el("button", { type: "button", className: "oeffnen", "aria-label": `${e.name} öffnen`, onclick: async () => {
            const r = await this._befehl({ aktion: "lesen", id: e.id });
            if (!r) return;
            this._halt();
            this._halten();
            this._setzen(r.entwurf);
            this._neuZeichnen();
            f.feld.scrollIntoView({ block: "center", behavior: "smooth" });
          } }, c, el("span", {}, el("b", { textContent: e.name }), el("small", { textContent: `${e.anzahl === 1 ? "Bild" : `${e.anzahl} Bilder`} von ${e.von}` }))),
          el("div", { className: "reihe" }, el("button", { type: "button", className: "knopf", textContent: "Zeigen", disabled: !this._senden, onclick: () => this._zeigen(e.id) }), weg));
      }));
      f.nichts.hidden = this._liste.length > 0;
    }
    _bauen() {
      const f = this._f = { kaesten: {} };
      const knopf = (n, bild, text, tun, titel) => f[n] = el("button", { type: "button", className: "knopf", onclick: tun, "aria-label": titel || text }, symbol(bild), text || null);
      const werkzeug = (n, text) => el("button", { type: "button", "data-werkzeug": n, onclick: () => this._waehlen(n) }, symbol(n), text);
      const schalter = (n, bild, text, feld, danach) => f[n] = el("button", { type: "button", className: "knopf", "aria-pressed": "false", onclick: () => { this[feld] = !this[feld]; f[n].setAttribute("aria-pressed", String(this[feld])); danach?.(); } }, bild ? symbol(bild) : null, text);
      const regler = (n, min, max, wert, titel, step = 1) => f[n] = el("input", { type: "range", min, max, step, value: wert, "aria-label": titel });
      f.meldung = el("div", { className: "meldung", role: "status", hidden: true });
      f.feld = el("canvas", { className: "feld", role: "img", "aria-label": "Zeichenfläche mit 40 mal 26 Punkten", onpointerdown: (e) => this._runter(e),
        onpointermove: (e) => { if (this._zug?.finger === e.pointerId) for (const x of e.getCoalescedEvents?.().length ? e.getCoalescedEvents() : [e]) this._ziehen(this._wo(x)); },
        onpointerup: (e) => this._hoch(e), onpointercancel: (e) => this._hoch(e, true) });
      f.werkzeuge = el("div", { className: "werkzeuge" }, werkzeug("stift", "Stift"), werkzeug("radierer", "Radierer"), werkzeug("eimer", "Füllen"), werkzeug("linie", "Linie"), werkzeug("rechteck", "Rechteck"), werkzeug("kreis", "Kreis"),
        werkzeug("text", "Text"), werkzeug("zeichen", "Zeichen"), werkzeug("schieben", "Schieben"), werkzeug("pipette", "Pipette"), werkzeug("foto", "Foto"), werkzeug("effekt", "Effekte"));
      f.farben = el("div", { className: "farben" }, ...FARBEN.map((x) => el("button", { type: "button", title: x, "aria-label": `Farbe ${x}`, style: `background:${x}`, onclick: () => this._farbwahl(x) })));
      f.farbe = el("input", { type: "color", "aria-label": "Eigene Farbe", oninput: () => this._farbwahl(f.farbe.value) });
      f.zweite = el("input", { type: "color", value: "#003cff", "aria-label": "Zweite Farbe für den Verlauf" });
      f.strich = el("label", {}, "Dicke", regler("dicke", 1, 5, 1, "Dicke"));
      f.dicke.oninput = () => { this._dicke = Number(f.dicke.value); };
      f.text = el("input", { type: "text", maxLength: 40, placeholder: "Dein Text", "aria-label": "Text" });
      const zeichen = el("div", { className: "auswahl" }, ...ZEICHEN.map((z) => el("button", { type: "button", textContent: z, onclick: (e) => {
        this._zeichen = z;
        for (const b of zeichen.children) b.setAttribute("aria-pressed", String(b === e.target));
      } })));
      const eigenes = el("input", { type: "text", maxLength: 8, placeholder: "Anderes Emoji", "aria-label": "Anderes Emoji", oninput: () => { if (eigenes.value.trim()) this._zeichen = eigenes.value.trim(); } });
      const datei = el("input", { type: "file", accept: "image/*", hidden: true, onchange: () => { this._foto(datei.files[0]); datei.value = ""; } });
      const kasten = (n, ...k) => f.kaesten[n] = el("div", { className: "alles", hidden: true }, ...k);
      kasten("text", el("div", { className: "reihe" }, f.text, el("label", { className: "breit" }, "Größe", regler("gross", 8, 24, 12, "Schriftgröße"))), el("p", { textContent: "Tippe auf die Fläche, wo der Text stehen soll. Oder lass ihn durchlaufen:" }),
        el("div", { className: "reihe" }, el("button", { type: "button", className: "knopf", textContent: "Wort für Wort zeigen", onclick: () => this._woerter() })));
      kasten("zeichen", zeichen, el("div", { className: "reihe" }, eigenes, el("label", { className: "breit" }, "Größe", regler("zgross", 8, 26, 18, "Größe des Zeichens"))), el("p", { textContent: "Wähle ein Zeichen und tippe auf die Fläche." }));
      kasten("foto", el("p", { textContent: "Am besten klappt ein einfaches Motiv mit kräftigen Farben. Das Foto bleibt auf deinem Gerät, gespeichert werden nur die Punkte." }), el("div", { className: "reihe" }, el("button", { type: "button", className: "knopf", textContent: "Foto auswählen", onclick: () => datei.click() }), datei));
      kasten("effekt", el("p", { textContent: "Macht aus dem aktuellen Bild eine Animation. „Zurück“ holt dein Bild wieder." }), el("div", { className: "reihe" },
        ...[["schnee", "Schnee"], ["funkeln", "Funkeln"], ["regenbogen", "Regenbogen"], ["pulsieren", "Pulsieren"], ["schieben", "Durchlaufen"], ["blinken", "Blinken"]].map(([n, t]) => el("button", { type: "button", className: "knopf", textContent: t, onclick: () => this._effekt(n) }))));
      f.film = el("div", { className: "film" });
      f.zahl = el("h3");
      f.ms = el("b");
      regler("tempo", 100, 2000, 250, "Dauer je Bild", 50);
      f.tempo.oninput = () => { f.ms.textContent = `${(f.tempo.value / 1000).toLocaleString("de-DE")} s`; };
      f.tempo.onchange = () => {
        const ms = Number(f.tempo.value);
        this._halten();
        for (const b of this._bilder) b.ms = ms;
        this._merken();
        f.weg.disabled = false;
      };
      f.name = el("input", { type: "text", maxLength: 40, placeholder: "Name, zum Beispiel Schneemann", "aria-label": "Name des Bildes", value: this._name, oninput: () => { this._name = f.name.value; this._merken(); } });
      f.speichern = el("button", { type: "button", className: "knopf stark", textContent: "Speichern", onclick: () => this._speichern() });
      f.zeigen = el("button", { type: "button", className: "knopf", textContent: "Auf dem Vorhang zeigen", disabled: true, onclick: async () => { if (await this._speichern()) this._zeigen(this._id); } });
      f.hinweis = el("p", { hidden: true, textContent: "Das Senden an den Vorhang ist noch nicht eingerichtet. Malen und speichern geht schon." });
      f.sammlung = el("div", { className: "sammlung" });
      f.nichts = el("p", { textContent: "Noch keine. Dein erstes Bild erscheint hier, sobald du es speicherst." });
      const reihe = (...k) => el("div", { className: "reihe" }, ...k);
      this.attachShadow({ mode: "open" }).append(el("style", { textContent: STIL }), el("div", { className: "alles" }, f.meldung,
        el("div", { className: "haupt" },
          el("div", { className: "alles" }, el("div", { className: "kasten alles k1" }, f.feld,
            reihe(knopf("weg", "zurueck", "Zurück", () => this._schritt(this._weg, this._hin)), knopf("hin", "vor", "Vor", () => this._schritt(this._hin, this._weg)), schalter("spiegel", "spiegel", "Spiegeln", "_spiegeln"),
              knopf("leeren", "leeren", "Leeren", () => { this._halt(); this._halten(); this._px.fill(0); this._neuZeichnen(); }))),
          el("div", { className: "kasten alles k4" }, reihe(f.zahl, knopf("spielen", "spielen", "Abspielen", () => this._spielen()), schalter("haut", null, "Voriges Bild durchscheinen", "_haut", () => this._malen())), f.film,
            reihe(knopf("neu", "neu", "Leeres Bild", () => this._bildrein(leer())), knopf("kopie", "kopie", "Kopieren", () => this._bildrein(this._px.slice())), knopf("links", "links", "", () => this._tauschen(-1), "Bild nach vorn"), knopf("rechts", "rechts", "", () => this._tauschen(1), "Bild nach hinten"),
              knopf("raus", "leeren", "Entfernen", () => { this._halt(); this._halten(); this._bilder.splice(this._nr, 1); this._nr = Math.max(0, this._nr - 1); this._neuZeichnen(); })),
            el("label", {}, "Dauer je Bild", f.tempo, f.ms))),
          el("div", { className: "alles" }, el("div", { className: "kasten alles k2" }, f.werkzeuge, reihe(f.strich, schalter("voll", null, "Ausgefüllt", "_voll")), ...Object.values(f.kaesten)),
            el("div", { className: "kasten alles k3" }, f.farben, reihe(el("label", {}, f.farbe, "Eigene Farbe")), reihe(el("label", {}, f.zweite, "Zweite Farbe"), el("button", { type: "button", className: "knopf", textContent: "Verlauf füllen", onclick: () => this._verlauf() }))),
            el("div", { className: "kasten alles k5" }, reihe(f.name), reihe(f.speichern, f.zeigen, el("button", { type: "button", className: "knopf", textContent: "Neu beginnen", onclick: () => { this._halt(); this._halten(); this._setzen({ id: "", name: "", bilder: [{ ms: 250, px: leer() }] }); this._neuZeichnen(); } })), f.hinweis))),
        el("div", { className: "kasten alles" }, el("h3", { textContent: "Gespeicherte Bilder" }), f.nichts, f.sammlung)));
      this._farbwahl(this._farbe);
      this._waehlen("stift");
    }
  }
  customElements.define("kira-designer", Designer);

  // Karte für das Dashboard in Home Assistant
  class Karte extends HTMLElement {
    setConfig(c) {
      if (c.rand) this.style.cssText = "display:block;box-sizing:border-box;width:100%;max-width:1300px;margin:0 auto;padding:20px 16px"; // für Ansichten mit nur dieser Karte
    }
    set hass(h) {
      this._hass = h;
      if (this._d) return;
      this._d = el("kira-designer");
      this._d.api = async (d) => {
        const r = await this._hass.callWS({ type: "kiraportal/designer", anfrage: d });
        return r;
      };
      this.append(this._d);
    }
    getCardSize() { return 14; }
    getGridOptions() { return { columns: "full" }; }
  }
  customElements.define("kiraportal-designer", Karte);
  (window.customCards = window.customCards || []).push({ type: "kiraportal-designer", name: "KiraPortal Designer", description: "Eigene Bilder und Animationen für den Lichtvorhang" });
})();
