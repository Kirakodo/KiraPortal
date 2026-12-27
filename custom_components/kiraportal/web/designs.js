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
  // Die Originaltitel sind meist englisch, gesucht wird deutsch
  const WOERTER = `weihnachten: christmas xmas noel navidad santa|weihnachtsmann: santa claus|nikolaus: santa|schneemann: snowman frosty|schnee: snow|schneeflocke: snowflake|eis: ice|winter: winter snow|rentier: reindeer rudolph|elch: reindeer moose|geschenk: gift present|tannenbaum: christmas tree|weihnachtsbaum: christmas tree|baum: tree|glocke: bell|engel: angel|stern: star|kerze: candle|lebkuchen: gingerbread|zuckerstange: candy cane|suessigkeiten: candy|nussknacker: nutcracker|elf: elf elves|krippe: nativity
halloween: halloween spooky haunted|kuerbis: pumpkin|geist: ghost boo|gespenst: ghost boo|hexe: witch|fledermaus: bat|spinne: spider web|skelett: skeleton|totenkopf: skull|vampir: vampire dracula|zombie: zombie|monster: monster|friedhof: graveyard cemetery|spukhaus: haunted house|gruselig: spooky scary creepy horror|grusel: spooky scary creepy horror
silvester: new year fireworks countdown|neujahr: new year|feuerwerk: firework|sekt: champagne|jahr: year|ostern: easter|osterhase: easter bunny|hase: bunny rabbit|ei: egg|valentinstag: valentine love|liebe: love heart valentine|herz: heart|geburtstag: birthday|torte: cake|kuchen: cake|ballon: balloon|party: party disco
katze: cat kitten kitty|hund: dog puppy|vogel: bird|adler: eagle|eule: owl|fisch: fish|hai: shark|wal: whale|delfin: dolphin|schmetterling: butterfly|biene: bee|baer: bear|pferd: horse|einhorn: unicorn|drache: dragon|dino: dinosaur dino|affe: monkey|loewe: lion|tiger: tiger|elefant: elephant|frosch: frog|ente: duck|pinguin: penguin|schildkroete: turtle|truthahn: turkey|tiere: animal|wolf: wolf|fuchs: fox|kuh: cow|schwein: pig
sonne: sun|mond: moon|himmel: sky|wolke: cloud|regen: rain|regenbogen: rainbow|blitz: lightning thunder|gewitter: thunder storm lightning|feuer: fire flame|kamin: fireplace|wasser: water|wasserfall: waterfall|meer: ocean sea|strand: beach|welle: wave|berg: mountain|wald: forest|blume: flower|rose: rose|blatt: leaf leaves|herbst: fall autumn|fruehling: spring|sommer: summer|palme: palm|nordlicht: aurora northern|polarlicht: aurora northern|weltraum: space galaxy|planet: planet earth|rakete: rocket
flagge: flag|fahne: flag|fussball: soccer football|football: football|basketball: basketball|spiel: game|auto: car|zug: train|flugzeug: plane airplane|schiff: ship boat|haus: house|uhr: clock|musik: music|gesicht: face|auge: eye|laecheln: smile smiley|lachen: smile laugh|bunt: rainbow colorful|farbverlauf: gradient|streifen: stripe|punkte: dot|kreis: circle|spirale: spiral|schach: checker chess|pilz: mushroom|bier: beer|kaffee: coffee|pizza: pizza|danke: thank|willkommen: welcome|hallo: hello|frohe: happy merry|oma: grandma|krieger: warrior|superheld: hero`
    .split(/[|\n]/).map((z) => { const [d, e] = z.split(": "); return [d, e.split(" ")]; });
  const glatt = (t) => t.toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, " ").trim();
  /** Jedes Wort der Eingabe muss vorkommen, auch in Teilen oder in seiner englischen Fassung. */
  function sucher(eingabe) {
    const je = glatt(eingabe).split(" ").filter(Boolean).map((w) => {
      const en = w.length < 3 ? [] : WOERTER.filter(([d]) => d.startsWith(w) || (d.length > 2 && w.startsWith(d) && w.length - d.length < 3)).flatMap(([, e]) => e);
      return [w, en.length ? new RegExp(`(^| )(${en.join("|")})(s|es)?( |$)`) : null];
    });
    const trifft = (text, [w, en]) => (w.length < 3 ? ` ${text}`.includes(" " + w) : text.includes(w)) || en?.test(text);
    const genau = (text) => je.every((x) => trifft(text, x));
    genau.fast = (text) => { const worte = text.split(" "); return je.every((x) => trifft(text, x) || (x[0].length > 4 && worte.some((t) => einsDaneben(x[0], t)))); };
    return genau;
  }
  /** Ein Buchstabe falsch, zu viel, zu wenig oder mit dem Nachbarn vertauscht. */
  function einsDaneben(a, b) {
    if (Math.abs(a.length - b.length) > 1) return false;
    let i = 0;
    while (i < a.length && a[i] === b[i]) i++;
    return a.slice(i + 1) === b.slice(i + 1) || a.slice(i + 1) === b.slice(i) || a.slice(i) === b.slice(i + 1) || (a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2));
  }
  /** Sucht in mehreren Listen aus { name, such }. Treffer im Namen zuerst. Nur wenn nirgends etwas passt, zählen auch Wörter mit einem Tippfehler. */
  function finden(eingabe, ...listen) {
    const passt = sucher(eingabe), vorn = (l) => { const n = new Map(l.map((x) => [x, passt(glatt(x.name))])); return l.sort((a, b) => n.get(b) - n.get(a)); };
    const treffer = listen.map((l) => vorn(l.filter((x) => passt(x.such))));
    return treffer.some((l) => l.length) ? { treffer, fast: false } : { treffer: listen.map((l) => l.filter((x) => passt.fast(x.such))), fast: true };
  }
  // Was gerade zur Jahreszeit passt: von, bis (Monat * 100 + Tag), Gruppe, Titel. Wie auf der Startseite in Home Assistant
  const ANLASS = [[1201, 1226, "weihnachten", "Weihnachten"], [1227, 1231, "silvester", "Silvester"], [101, 106, "silvester", "Neujahr"], [207, 214, "valentin", "Valentinstag"],
    [107, 228, "winter", "Winter"], [315, 425, "ostern", "Ostern"], [1001, 1031, "halloween", "Halloween"]];
  const STIL = `
:host { display: block; color: #e6edf6; font: 16px/1.45 Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; --blau: #3b82f6; --tuerkis: #2dd4bf; --leise: #a9b6c6; --rand: #2b3646; --panel: #131a24; --tief: #0a0d12; }
* { box-sizing: border-box; } [hidden], .gruppe:empty, .feld:empty { display: none !important; } button, input { font: inherit; color: inherit; } button { cursor: pointer; }
:focus-visible { outline: 2px solid var(--tuerkis); outline-offset: 2px; }
.alles { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); }
input { width: 100%; min-height: 48px; padding: 0 14px; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; }
.arten { display: flex; gap: 8px; overflow-x: auto; padding: 2px 2px 6px; scrollbar-width: thin; }
.arten button { flex: none; min-height: 42px; padding: 0 14px; white-space: nowrap; color: var(--leise); background: var(--panel); border: 1px solid var(--rand); border-radius: 999px; }
.arten button[aria-pressed=true] { color: #0e1116; background: var(--tuerkis); border-color: var(--tuerkis); font-weight: 600; }
.feld { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; }
.feld > div { position: relative; min-width: 0; }
.start { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; align-content: start; width: 100%; height: 100%; padding: 8px 8px 12px; text-align: left; background: var(--panel); border: 1px solid var(--rand); border-radius: 13px; }
.start:hover { border-color: var(--blau); } .start:disabled { cursor: default; } .start.an { border-color: var(--tuerkis); box-shadow: inset 0 0 0 1px var(--tuerkis); } .start.laeuft { opacity: .6; }
.bild { display: block; width: 100%; aspect-ratio: 40 / 26; object-fit: contain; image-rendering: pixelated; background: #07090d; border-radius: 8px; }
.start b { padding-right: 34px; font-weight: 600; font-size: .93rem; line-height: 1.25; hyphens: auto; overflow-wrap: anywhere; } .start small { color: var(--leise); }
h3 { margin: 6px 0 -4px; font-size: 1rem; } h3 small { color: var(--leise); font-weight: 400; } .gruppe { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); }
.symbol { display: grid; place-items: center; font-size: .85rem; color: var(--leise); }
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
      this._knapp = this.hasAttribute("nur-suche"); // erst nach einer Eingabe etwas zeigen, mit „vorschlaege“ vorher Lieblinge und Passendes zur Jahreszeit
      this._da = true;
      this._alle = [];
      this._bilder = {};
      this._eigen = {};
      this._szenen = [];
      this._entwuerfe = [];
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
      const arten = Object.fromEntries(d.arten.map((a) => [a.id, a.titel]));
      this._alle = d.designs.map((x) => ({ ...x, such: glatt(`${x.name} ${x.titel} ${arten[x.art] || ""} ${x.suchworte || ""}`) }));
      this._szenen = (d.szenen || []).map((x) => ({ ...x, such: glatt(`${x.name} ${x.id}`) }));
      this._entwuerfe = (d.entwuerfe || []).map((x) => ({ ...x, such: glatt(x.name) }));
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
    async _zeigen() {
      const f = this._f, wort = glatt(f.suche.value), g = wort ? finden(wort, this._alle, this._entwuerfe, this._szenen) : null, leer = !wort && this._knapp;
      const alle = leer ? [] : g ? g.treffer[0] : this._alle.filter((x) => !this._art || (this._art === "herz" ? x.herz : x.art === this._art));
      const sicht = alle.slice(0, this._zahl), eigene = g ? g.treffer[1].slice(0, SEITE) : [], szenen = g ? g.treffer[2] : [];
      const zahl = alle.length + eigene.length + szenen.length;
      f.arten.hidden = Boolean(wort) || this._knapp;
      f.nichts.hidden = zahl > 0 || leer;
      f.nichts.textContent = wort ? "Nichts gefunden." : !this._alle.length ? "Es sind noch keine Designs eingelesen." : "Noch keine Lieblinge. Tippe bei einem Design auf das Herz.";
      f.hinweis.hidden = this._senden || !alle.length;
      f.mehr.hidden = alle.length <= this._zahl;
      f.titel.hidden = !wort || !alle.length;
      f.titel.replaceChildren(g?.fast ? "Ähnliche Designs " : "Designs ", el("small", { textContent: alle.length }));
      const gruppe = (titel, liste, was, bild) => liste.length ? el("div", { className: "gruppe" }, el("h3", {}, titel + " ", el("small", { textContent: liste.length })), el("div", { className: "feld" }, ...liste.map((x) => {
        const id = was + ":" + x.id, start = el("button", { type: "button", className: "start" + (id === this._laeuft ? " an" : ""), onclick: () => this._starten(x, start, { [was]: x.id }, id) }, bild(x), el("b", { textContent: x.name }));
        return el("div", {}, start);
      }))) : null;
      f.andere.replaceChildren(...[
        gruppe("Eigene Bilder", eigene, "entwurf", (x) => el("canvas", { className: "bild", width: 40, height: 26, "data-id": x.id })),
      ].filter(Boolean));
      f.szenen.replaceChildren(...[gruppe("Szenen ohne Vorschau", szenen, "szene", () => el("span", { className: "bild symbol", textContent: "Keine Vorschau" }))].filter(Boolean));
      const kachel = (x) => {
        const start = el("button", { type: "button", className: "start" + (x.nr === this._laeuft ? " an" : ""), disabled: !this._senden, title: x.titel, onclick: () => this._starten(x, start, { nr: x.nr }, x.nr) },
          el("img", { className: "bild", alt: "", "data-nr": x.nr }), el("b", { textContent: x.name }), el("small", { textContent: x.anzahl > 1 ? "Animation" : "Bild" }));
        const h = el("button", { type: "button", className: "herz", "aria-pressed": String(x.herz), "aria-label": `${x.name} als Liebling`, onclick: async () => {
          const an = !x.herz;
          if (!await this._befehl({ aktion: "herz", nr: x.nr, an })) return;
          x.herz = an;
          h.setAttribute("aria-pressed", String(an));
          this._reiter();
          if (this._knapp && !this._f.suche.value) this._zeigen();
        } }, herz());
        return el("div", {}, start, h);
      };
      f.feld.replaceChildren(...sicht.map(kachel));
      const tag = new Date().getMonth() * 100 + 100 + new Date().getDate(), vor = leer && this.hasAttribute("vorschlaege"), a = vor && ANLASS.find(([von, bis, art]) => tag >= von && tag <= bis && this._alle.some((x) => x.art === art));
      const lieb = vor ? this._alle.filter((x) => x.herz).slice(0, 12) : [], passend = a ? this._alle.filter((x) => x.art === a[2] && !x.herz).slice(0, 8) : [];
      f.vorschlag.replaceChildren(...[["Lieblinge", lieb], [`Passend zu ${a?.[3]}`, passend]].filter(([, l]) => l.length).map(([t, l]) => el("div", { className: "gruppe" }, el("h3", { textContent: t }), el("div", { className: "feld" }, ...l.map(kachel)))));
      const fehlt = [...sicht, ...lieb, ...passend].filter((x) => !(x.nr in this._bilder)).map((x) => x.nr);
      this._einsetzen();
      const auch = eigene.filter((x) => !(x.id in this._eigen)).map((x) => x.id);
      for (let i = 0; i < fehlt.length || (!i && auch.length); i += SEITE) {
        const d = await this._befehl({ aktion: "bilder", nrn: fehlt.slice(i, i + SEITE), entwuerfe: i ? [] : auch });
        if (!d) return;
        Object.assign(this._eigen, d.entwuerfe || {});
        Object.assign(this._bilder, d.bilder);
        this._einsetzen();
      }
    }
    _einsetzen() {
      for (const b of this.shadowRoot.querySelectorAll("img:not([src])")) if (this._bilder[b.dataset.nr]) b.src = "data:image/png;base64," + this._bilder[b.dataset.nr];
      for (const c of this._f.andere.querySelectorAll("canvas")) {
        if (!this._eigen[c.dataset.id]) continue;
        const roh = atob(this._eigen[c.dataset.id]), stift = c.getContext("2d"), px = stift.createImageData(40, 26);
        for (let i = 0; i < 1040; i++) px.data.set([roh.charCodeAt(3 * i), roh.charCodeAt(3 * i + 1), roh.charCodeAt(3 * i + 2), 255], 4 * i);
        stift.putImageData(px, 0, 0);
      }
    }
    async _starten(x, knopf, was, id) {
      if (this._arbeit) return;
      this._arbeit = true;
      knopf.classList.add("laeuft");
      this._sagen(`„${x.name}“ wird an den Vorhang geschickt, das dauert ein paar Sekunden …`, false, true);
      const r = await this._befehl({ aktion: "starten", ...was });
      this._arbeit = false;
      knopf.classList.remove("laeuft");
      if (!r) return;
      this._laeuft = id;
      for (const b of this.shadowRoot.querySelectorAll(".start")) b.classList.toggle("an", b === knopf);
      this._sagen(`„${x.name}“ ist unterwegs zum Vorhang.`);
    }
    _bauen() {
      const f = this._f = {};
      f.meldung = el("div", { className: "meldung", role: "status", hidden: true });
      f.suche = el("input", { type: "search", placeholder: "Designs, Szenen und eigene Bilder suchen", "aria-label": "Designs, Szenen und eigene Bilder suchen", oninput: () => { this._zahl = SEITE; clearTimeout(this._tippt); this._tippt = setTimeout(() => this._zeigen(), 200); } });
      f.arten = el("div", { className: "arten" });
      f.feld = el("div", { className: "feld" });
      f.titel = el("h3", { hidden: true });
      f.andere = el("div", { className: "gruppe" });
      f.szenen = el("div", { className: "gruppe" });
      f.vorschlag = el("div", { className: "gruppe" });
      f.nichts = el("p", { hidden: true });
      f.hinweis = el("p", { hidden: true, textContent: "Das Senden an den Vorhang ist noch nicht eingerichtet. Ansehen und merken geht schon." });
      f.mehr = el("button", { type: "button", className: "mehr", textContent: "Mehr zeigen", hidden: true, onclick: () => { this._zahl += SEITE; this._zeigen(); } });
      this.attachShadow({ mode: "open" }).append(el("style", { textContent: STIL }), el("div", { className: "alles" }, f.meldung, f.suche, f.arten, f.hinweis, f.nichts, f.andere, f.titel, f.feld, f.mehr, f.szenen, f.vorschlag));
    }
  }
  Object.assign(Designs, { finden, glatt }); // dieselbe Suche für Events und Abläufe
  customElements.define("kira-designs", Designs);

  // Karte für das Dashboard in Home Assistant
  class Karte extends HTMLElement {
    setConfig(c) {
      this._nurSuche = Boolean(c.nur_suche);
      if (c.rand) this.style.cssText = "display:block;box-sizing:border-box;width:100%;max-width:1100px;margin:0 auto;padding:20px 16px"; // für Ansichten mit nur dieser Karte
    }
    set hass(h) {
      this._hass = h;
      if (this._d) return;
      this._d = el("kira-designs");
      if (this._nurSuche) this._d.setAttribute("nur-suche", "");
      this._d.api = (d) => this._hass.callWS({ type: "kiraportal/designs", anfrage: d });
      this.append(this._d);
    }
    getCardSize() { return this._nurSuche ? 1 : 14; }
    getGridOptions() { return { columns: "full" }; }
  }
  customElements.define("kiraportal-designs", Karte);
  (window.customCards = window.customCards || []).push({ type: "kiraportal-designs", name: "KiraPortal Fan-Designs", description: "Fan-Designs für den Lichtvorhang mit Vorschau" });
})();
