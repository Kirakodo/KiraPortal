// Startseite für den Lichtvorhang: beide Vorhänge als ein Bildschirm.
// Große Szenen kommen aus der Ansicht „events“ dieses Dashboards, Fan-Designs aus KiraPortal.
(() => {
  const FAV = 'input_text.lichtvorhang_lieblinge', ZULETZT = 'input_text.lichtvorhang_grosse_szene', BRETT = 'licht-vorhang';
  const BILD = ['gross', 'design', 'entwurf'], ANDERE = ['farbe', 'szene', 'paar'], MEHR = 8;
  const FARBEN = [['Warmweiß', [255, 180, 100]], ['Rot', [255, 0, 0]], ['Orange', [255, 90, 0]], ['Gelb', [255, 200, 0]], ['Grün', [0, 255, 0]],
    ['Türkis', [0, 220, 200]], ['Blau', [0, 60, 255]], ['Lila', [160, 0, 255]], ['Pink', [255, 0, 140]]];
  const WEGE = [['fan-designs', 'mdi:star-shooting', 'Designs', (k) => k._designs.length], ['events', 'mdi:image-off-outline', 'Szenen ohne Vorschau', (k) => k._szenen.length],
    ['designer', 'mdi:draw', 'Designer', () => 'selbst malen'], ['event-planer', 'mdi:calendar-star', 'Events', () => 'Festtage automatisch'], ['ablaeufe', 'mdi:playlist-play', 'Abläufe', () => 'mehrere Bilder'], ['farben', 'mdi:palette', 'Farben & Muster', () => 'Verläufe']];
  // Was gerade zur Jahreszeit passt: von, bis (Monat * 100 + Tag), Gruppe, Titel
  const ANLASS = [[1201, 1226, 'weihnachten', 'Weihnachten'], [1227, 1231, 'silvester', 'Silvester'], [101, 106, 'silvester', 'Neujahr'], [207, 214, 'valentin', 'Valentinstag'],
    [107, 228, 'winter', 'Winter'], [315, 425, 'ostern', 'Ostern'], [1001, 1031, 'halloween', 'Halloween']];
  const PLAN = 'schedule.govee_vorhang_zeitplan', AUTO = 'automation.goovee_lichtvorhang';
  const TAGE = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'], KURZ = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];
  /** Wochenplan -> je Tag [an, aus] oder null. „aus“ nach Mitternacht steht in Home Assistant als eigener Block am nächsten Tag. */
  function abende(p) {
    const je = TAGE.map((t) => (p[t] || []).map((b) => [b.from.slice(0, 5), b.to.slice(0, 5)])), rest = je.map((b) => [...b]);
    const out = je.map((b, i) => {
      const ende = b.find((x) => x[1] === '24:00' && x[0] !== '00:00'), n = rest[(i + 1) % 7];
      if (!ende) return null;
      const morgen = n.findIndex((x) => x[0] === '00:00' && x[1] !== '24:00');
      rest[i] = rest[i].filter((x) => x[1] !== '24:00');
      return [ende[0], morgen < 0 ? '00:00' : n.splice(morgen, 1)[0][1]];
    });
    // Mehr als eine Leuchtzeit am Tag kann diese Ansicht nicht ändern
    for (let i = 0; i < 7; i++) for (const b of rest[i]) { if (out[i]) return null; out[i] = b; }
    return out.some((x) => x && x[1] === '24:00') ? null : out;
  }
  function bloecke(a) {
    const p = Object.fromEntries(TAGE.map((t) => [t, []]));
    a.forEach((x, i) => {
      if (!x) return;
      const [an, aus] = x, z = (t) => t + ':00';
      if (aus > an) p[TAGE[i]].push({ from: z(an), to: z(aus) });
      else {
        p[TAGE[i]].push({ from: z(an), to: '24:00:00' });
        if (aus !== '00:00') p[TAGE[(i + 1) % 7]].push({ from: '00:00:00', to: z(aus) });
      }
    });
    for (const t of TAGE) {
      p[t].sort((x, y) => x.from.localeCompare(y.from));
      for (let i = 1; i < p[t].length; i++) if (p[t][i].from < p[t][i - 1].to) throw new Error('Die Zeiten von zwei Tagen überschneiden sich.');
    }
    return p;
  }
  const HERZ = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20.5 4.2 12.8a5 5 0 0 1 7.1-7.1l.7.7.7-.7a5 5 0 0 1 7.1 7.1z"/></svg>';
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith('on') ? e.addEventListener(n.slice(2), v) : n in e ? (e[n] = v) : e.setAttribute(n, v);
    e.append(...k.filter((x) => x != null));
    return e;
  };
  const icon = (i) => el('ha-icon', { icon: i });
  const glatt = (t) => t.toLowerCase().replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ');
  const CSS = `
:host{display:block;color:var(--primary-text-color);--flaeche:var(--ha-card-background,var(--card-background-color,#111827));--rand:var(--divider-color,#334);--leise:var(--secondary-text-color,#9aa8c7);--akzent:var(--primary-color,#3b82f6)}
*{box-sizing:border-box}[hidden]{display:none!important}button,input{font:inherit;color:inherit}button{cursor:pointer}
:focus-visible{outline:2px solid var(--akzent);outline-offset:2px}
.alles{display:grid;gap:26px;grid-template-columns:minmax(0,1fr)}
.oben{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:24px;padding:18px;background:var(--flaeche);border:1px solid var(--rand);border-radius:18px}
.buehne{position:relative;aspect-ratio:40/26;overflow:hidden;background:#05070c;border-radius:12px;transition:opacity .4s,filter .4s}
.buehne.aus{opacity:.45;filter:grayscale(1)}
.buehne>*{position:absolute;inset:0;width:100%;height:100%}
.buehne img{object-fit:contain;image-rendering:pixelated}
.buehne .sym{display:grid;place-items:center;font-size:1.2rem;color:#9fb0d8;line-height:1}
.buehne::after{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(rgba(5,7,12,.55) 1px,transparent 1px) 0 0/100% calc(100%/26),linear-gradient(90deg,rgba(5,7,12,.55) 1px,transparent 1px) 0 0/calc(100%/40) 100%}
.steuer{display:flex;flex-direction:column;gap:18px;justify-content:center;min-width:0}
.steuer h2{margin:0;font-size:1.65rem;line-height:1.2;font-weight:600;overflow-wrap:anywhere}.steuer p{margin:0 0 4px;color:var(--leise);font-size:.93rem}
.strom{display:flex;align-items:center;justify-content:center;gap:10px;min-height:56px;padding:0 20px;font-size:1.05rem;font-weight:600;white-space:nowrap;background:transparent;border:1px solid var(--rand);border-radius:14px}
.strom[aria-pressed=true]{color:#fff;background:var(--akzent);border-color:var(--akzent)}
label.hell{display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:12px}
input[type=range]{width:100%;height:44px;margin:0;accent-color:var(--akzent);cursor:pointer}.hell b{min-width:3.4em;text-align:right;font-variant-numeric:tabular-nums}
.lage{display:flex;flex-wrap:wrap;gap:6px 16px;color:var(--leise);font-size:.9rem}.lage span{display:inline-flex;align-items:center;gap:7px;white-space:nowrap}
.punkt{width:9px;height:9px;border-radius:50%;background:#22c55e}.punkt.weg{background:#ef4444}
.wege{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px}
.wege button{display:grid;grid-template-columns:auto minmax(0,1fr);align-items:center;gap:0 12px;min-height:66px;padding:10px 14px;text-align:left;background:var(--flaeche);border:1px solid var(--rand);border-radius:14px}
.wege ha-icon{grid-row:1/3;color:var(--akzent);--mdc-icon-size:26px}.wege b{align-self:end;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.wege small{align-self:start;color:var(--leise);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.suche{width:100%;height:50px;padding:0 16px;font-size:16px;background:var(--flaeche);border:1px solid var(--rand);border-radius:14px}
h3{display:flex;align-items:baseline;gap:10px;margin:0 0 10px;font-size:1.1rem;font-weight:600}h3 button{margin-left:auto;padding:8px 0 8px 12px;color:var(--akzent);font-size:.92rem;font-weight:500;white-space:nowrap;background:none;border:0}
.feld{display:grid;grid-template-columns:repeat(auto-fill,minmax(138px,1fr));gap:12px}
.k{position:relative;min-width:0}.k>.b{display:block;width:100%;padding:0;overflow:hidden;text-align:left;background:var(--flaeche);border:1px solid var(--rand);border-radius:13px;transition:transform .12s,border-color .2s}
.k>.b:hover{border-color:var(--akzent)}.k>.b:active{transform:scale(.97)}.k>.b.an{border-color:var(--akzent);box-shadow:0 0 0 1px var(--akzent)}.k>.b:disabled{opacity:.6;cursor:progress}
.v{display:grid;place-items:center;width:100%;aspect-ratio:40/26;font-size:44px;line-height:1;object-fit:contain;image-rendering:pixelated;background:#05070c}
.n{display:block;margin:7px 10px;padding:0;font-size:.88rem;line-height:1.25;height:2.5em;overflow:hidden;overflow-wrap:anywhere;hyphens:auto}
.h{position:absolute;top:0;right:0;width:44px;height:44px;padding:10px;background:none;border:0}.h svg{display:block;width:24px;height:24px;fill:rgba(0,0,0,.45);stroke:#fff;stroke-width:2}.h[aria-pressed=true] svg{fill:#ff3355}
.farben{display:flex;flex-wrap:wrap;gap:14px 10px}.farben button{display:grid;justify-items:center;gap:6px;width:72px;padding:0;color:var(--leise);font-size:.82rem;background:none;border:0;border-radius:10px}
.farben i{display:grid;place-items:center;width:48px;height:48px;border:2px solid rgba(255,255,255,.18);border-radius:50%}
.v.ohne{display:grid;place-items:center;padding:0 6px;box-sizing:border-box;text-align:center;font-size:.8rem!important;color:#9fb0d8;background:#0b1020}
.nochmal:not([hidden]){display:grid;gap:8px;margin-top:8px;font-size:.85rem;color:var(--secondary-text-color)}
.nochmal button{justify-self:start;min-height:40px;padding:0 14px;border:1px solid var(--divider-color,#333);border-radius:10px;background:none;color:inherit;font:inherit;white-space:nowrap;cursor:pointer}
.kurz{display:flex;align-items:center;gap:10px;min-height:44px;padding:0 14px;text-align:left;font-size:.93rem;background:none;border:1px solid var(--rand);border-radius:12px}.kurz ha-icon{color:var(--akzent)}
.plan{padding:16px 18px;background:var(--flaeche);border:1px solid var(--rand);border-radius:18px}.plan h3{align-items:center;margin-bottom:4px}.plan p{margin:0 0 14px;color:var(--leise);font-size:.93rem}
.plan h3 .an-aus{position:relative;width:54px;height:44px;padding:0}.an-aus::before{content:"";position:absolute;inset:8px 0;border-radius:14px;background:#475569;transition:background .2s}.an-aus::after{content:"";position:absolute;top:11px;left:3px;width:22px;height:22px;border-radius:50%;background:#fff;transition:transform .2s}.an-aus[aria-checked=true]::before{background:var(--akzent)}.an-aus[aria-checked=true]::after{transform:translateX(26px)}
.woche{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px}.woche>div{display:grid;gap:4px;justify-items:center;padding:10px 4px;border:1px solid var(--rand);border-radius:12px;font-variant-numeric:tabular-nums}.woche>.heute{border-color:var(--akzent);box-shadow:0 0 0 1px var(--akzent)}.woche b{font-weight:600}.woche span{color:var(--leise);font-size:.88rem;white-space:nowrap}
.woche input[type=time]{width:100%;max-width:112px;height:40px;padding:0 4px;text-align:center;background:transparent;border:1px solid var(--rand);border-radius:8px;color-scheme:dark}.woche label{display:flex;align-items:center;gap:6px;min-height:36px}.woche input[type=checkbox]{width:20px;height:20px;accent-color:var(--akzent)}
.knoepfe{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px}.knoepfe button{min-height:44px;padding:0 18px;white-space:nowrap;background:none;border:1px solid var(--rand);border-radius:12px}.knoepfe .haupt{color:#fff;background:var(--akzent);border-color:var(--akzent)}
@media(max-width:760px){.woche{grid-template-columns:minmax(0,1fr)}.woche>div{grid-template-columns:3.6em 1fr 1fr;align-items:center;justify-items:start;padding:8px 12px}}
.leer{margin:0;color:var(--leise)}
.meldung{position:fixed;z-index:9;left:16px;right:16px;bottom:calc(24px + env(safe-area-inset-bottom));max-width:460px;margin:0 auto;padding:12px 16px;color:#fff;text-align:center;background:#1e3a8a;border-radius:12px;pointer-events:none}.meldung.schlecht{background:#991b1b}
@media(max-width:1100px){.wege{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}}
@media(max-width:760px){.oben{grid-template-columns:minmax(0,1fr);gap:16px;padding:12px}.wege{grid-template-columns:1fr 1fr}.feld{grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:9px}.v{font-size:36px}.steuer h2{font-size:1.4rem}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}`;

  class Karte extends HTMLElement {
    constructor() {
      super();
      this._szenen = []; this._designs = []; this._bilder = {};
      this.attachShadow({ mode: 'open' });
    }
    setConfig(c) { this._c = c; }
    getCardSize() { return 12; }
    getGridOptions() { return { columns: 'full', rows: 'auto' }; }
    set hass(h) {
      const erst = !this._hass;
      this._hass = h;
      if (erst) { this._bauen(); this._holen(); }
      this._stand();
      const f = this._zustand(FAV);
      const p = this._zustand(PLAN) + this._zustand(AUTO) + this._hass.states[PLAN]?.attributes.next_event;
      if (p !== this._planAlt) { this._planAlt = p; if (!erst && !this._aendern) this._planZeigen(); }
      if (f !== this._favAlt) { this._favAlt = f; if (!erst) this._listen(); }
    }
    _zustand(id) { const s = this._hass.states[id]; return s && !['unknown', 'unavailable'].includes(s.state) ? s.state : ''; }
    _fav() { return this._zustand(FAV).match(/../g) || []; }
    _ws(anfrage) { return this._hass.callWS({ type: 'kiraportal/designs', anfrage }); }
    _geh(pfad) { history.pushState(null, '', `/${BRETT}/${pfad}`); window.dispatchEvent(new CustomEvent('location-changed', { detail: { replace: false } })); }

    async _holen() {
      const [brett, d] = await Promise.allSettled([this._hass.callWS({ type: 'lovelace/config', url_path: BRETT }), this._ws({ aktion: 'liste' })]);
      if (brett.status === 'fulfilled') {
        const da = new Map();
        for (const s of brett.value.views.find((v) => v.path === 'events')?.sections || []) {
          const g = s.cards?.find((k) => k.heading)?.heading || '';
          for (const z of (s.cards || []).flatMap((k) => (k.nur_lieblinge ? [] : k.szenen || []))) da.set(z.id, { ...z, such: glatt(`${z.name} ${z.id} ${g}`) });
        }
        this._szenen = [...da.values()];
      }
      if (d.status === 'fulfilled') {
        const arten = Object.fromEntries(d.value.arten.map((a) => [a.id, a.titel]));
        this._designs = d.value.designs.map((x) => ({ ...x, such: glatt(`${x.name} ${x.titel} ${arten[x.art] || ''} ${x.suchworte || ''}`) }));
      }
      this._echt = await fetch('/local/lichtvorhang-szenen/namen.json').then((a) => (a.ok ? a.json() : {})).catch(() => ({}));
      await this._planHolen();
      this._wege(); this._alt = ''; this._stand(); this._listen();
      // Kurz nach einem Neustart fehlt noch etwas: von selbst nachladen
      if ((d.status !== 'fulfilled' || brett.status !== 'fulfilled') && (this._mal = (this._mal || 0) + 1) < 20) setTimeout(() => this.isConnected && this._holen(), 6000);
    }

    _bauen() {
      const f = this._f = {};
      f.buehne = el('div', { className: 'buehne', role: 'img' });
      f.name = el('h2'); f.art = el('p');
      f.nochmal = el('div', { className: 'nochmal', hidden: true }, el('span', { textContent: 'Bilder aus der Govee-App sind hier nicht zu sehen.' }), el('button', { type: 'button', textContent: 'Dieses Bild erneut senden', onclick: (e) => { const b = this._laeuft(); if (b) this._starten(b.nr ? { nr: b.nr, name: b.name } : b.entwurf ? { entwurf: b.entwurf, name: b.name } : { id: b.id, name: b.name }, e.currentTarget); } }));
      f.strom = el('button', { className: 'strom', type: 'button', onclick: () => this._dienst('light', this._an ? 'turn_off' : 'turn_on', { entity_id: 'light.lichtvorhang' }) });
      f.regler = el('input', { type: 'range', min: 1, max: 100, 'aria-label': 'Helligkeit', oninput: () => { f.zahl.textContent = f.regler.value + ' %'; this._zieht = true; },
        onchange: () => { this._zieht = false; this._dienst('light', 'turn_on', { entity_id: 'light.lichtvorhang', brightness_pct: Number(f.regler.value) }); } });
      f.zahl = el('b'); f.lage = el('div', { className: 'lage' });
      f.kurz = el('button', { className: 'kurz', type: 'button', hidden: true, onclick: () => f.plan.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth', block: 'center' }) });
      f.wege = el('nav', { className: 'wege', 'aria-label': 'Bereiche' });
      f.suche = el('input', { className: 'suche', type: 'search', placeholder: 'Alle Bilder durchsuchen, zum Beispiel Schneemann', 'aria-label': 'Alle Bilder durchsuchen', oninput: () => this._listen() });
      f.treffer = el('section', { hidden: true }); f.lieb = el('section'); f.plan = el('section', { className: 'plan', hidden: true }); f.anlass = el('section');
      const farben = el('section', {}, el('h3', { textContent: 'Farben' }), el('div', { className: 'farben' },
        ...FARBEN.map(([n, c]) => { const i = el('i'); i.style.background = `rgb(${c})`; return el('button', { type: 'button', onclick: () => this._dienst('script', 'lichtvorhang_farbe', { rgb_color: c }) }, i, n); }),
        el('button', { type: 'button', onclick: () => this.dispatchEvent(new CustomEvent('hass-more-info', { bubbles: true, composed: true, detail: { entityId: 'light.lichtvorhang' } })) }, el('i', {}, icon('mdi:palette')), 'Mehr')));
      f.meldung = el('div', { className: 'meldung', hidden: true, role: 'status' });
      this.shadowRoot.append(el('style', { textContent: CSS }), el('div', { className: 'alles' },
        el('div', { className: 'oben' }, f.buehne, el('div', { className: 'steuer' }, el('div', {}, f.art, f.name, f.nochmal), f.strom, el('label', { className: 'hell' }, icon('mdi:brightness-6'), f.regler, f.zahl), f.lage, f.kurz)),
        f.wege, el('div', {}, f.suche), f.treffer, f.lieb, f.anlass, farben, f.plan), f.meldung);
      this._wege();
    }
    _wege() {
      this._f.wege.replaceChildren(...WEGE.map(([p, i, t, z]) => { const n = z(this); return el('button', { type: 'button', onclick: () => this._geh(p) }, icon(i), el('b', { textContent: t }), el('small', { textContent: typeof n === 'number' ? (n ? n + ' Bilder' : 'ansehen') : n })); }));
    }

    async _planHolen() {
      try { this._plan = (await this._hass.callWS({ type: 'schedule/list' })).find((x) => 'schedule.' + x.id === PLAN); } catch { this._plan = null; }
      this._planZeigen();
    }
    _planZeigen() {
      const f = this._f.plan, s = this._hass.states[PLAN], auto = this._hass.states[AUTO], aktiv = auto?.state === 'on';
      f.hidden = !s;
      if (!s) return;
      const naechst = new Date(s.attributes.next_event), a = this._plan && abende(this._plan), heute = (new Date().getDay() + 6) % 7;
      // Um Mitternacht wechselt nur der Block, das Licht bleibt an
      let wann = naechst;
      if (a && s.state === 'on' && naechst.getHours() + naechst.getMinutes() === 0) {
        const ab = a[(naechst.getDay() + 5) % 7];
        if (ab && ab[1] !== '00:00') { wann = new Date(naechst); wann.setHours(...ab[1].split(':').map(Number)); }
      }
      const zeit = isNaN(wann) ? '' : `am ${wann.toLocaleDateString('de-DE', { weekday: 'long' })} um ${wann.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })} Uhr`;
      const schalter = auto ? el('button', { className: 'an-aus', type: 'button', role: 'switch', 'aria-checked': String(aktiv), 'aria-label': 'Zeitplan', onclick: () => this._dienst('automation', aktiv ? 'turn_off' : 'turn_on', { entity_id: AUTO }) }) : null;
      const text = !aktiv ? 'Der Zeitplan ist ausgeschaltet.' : zeit ? `Geht ${zeit} ${s.state === 'on' ? 'aus' : 'an'}.` : 'Keine Zeiten eingetragen.';
      this._f.kurz.hidden = false;
      this._f.kurz.replaceChildren(icon('mdi:clock-outline'), el('span', { textContent: aktiv ? 'Zeitplan: ' + text.toLowerCase().replace(/ am (.)/, (_, b) => ' am ' + b.toUpperCase()).replace('uhr', 'Uhr') : text }));
      const kopf = [el('h3', {}, 'Zeitplan', schalter), el('p', { textContent: text })];
      if (!a) {
        f.replaceChildren(...kopf, el('div', { className: 'knoepfe' }, el('button', { type: 'button', textContent: 'Zeitplan öffnen', onclick: () => this.dispatchEvent(new CustomEvent('hass-more-info', { bubbles: true, composed: true, detail: { entityId: PLAN } })) })));
        return;
      }
      if (!this._aendern) {
        f.replaceChildren(...kopf, el('div', { className: 'woche' }, ...a.map((x, i) => el('div', { className: i === heute ? 'heute' : '' }, el('b', { textContent: KURZ[i] }), el('span', { textContent: x ? 'an ' + x[0] : 'aus' }), el('span', { textContent: x ? 'aus ' + x[1] : '' })))),
          this._hass.user?.is_admin ? el('div', { className: 'knoepfe' }, el('button', { type: 'button', textContent: 'Zeiten ändern', onclick: () => { this._aendern = true; this._planZeigen(); } })) : null);
        return;
      }
      const felder = a.map((x, i) => {
        const da = el('input', { type: 'checkbox', checked: Boolean(x) }), an = el('input', { type: 'time', value: x?.[0] || '15:30', 'aria-label': KURZ[i] + ' an' }), aus = el('input', { type: 'time', value: x?.[1] || '23:00', 'aria-label': KURZ[i] + ' aus' });
        const sperren = () => { an.disabled = aus.disabled = !da.checked; };
        da.addEventListener('change', sperren); sperren();
        return { da, an, aus, zelle: el('div', {}, el('label', {}, da, el('b', { textContent: KURZ[i] })), an, aus) };
      });
      const fertig = () => { this._aendern = false; this._planZeigen(); };
      f.replaceChildren(kopf[0], el('p', { textContent: 'Erst an, dann aus. Eine Zeit nach Mitternacht gilt für die Nacht danach.' }), el('div', { className: 'woche' }, ...felder.map((x) => x.zelle)),
        el('div', { className: 'knoepfe' }, el('button', { className: 'haupt', type: 'button', textContent: 'Speichern', onclick: async () => {
          try {
            const neu = felder.map((x) => { if (!x.da.checked) return null; if (!x.an.value || !x.aus.value || x.an.value === x.aus.value) throw new Error('Bitte bei jedem Tag zwei verschiedene Zeiten eintragen.'); return [x.an.value, x.aus.value]; });
            const { id, name, icon: bild } = this._plan;
            await this._hass.callWS({ type: 'schedule/update', schedule_id: id, name, ...(bild ? { icon: bild } : {}), ...bloecke(neu) });
            this._aendern = false; await this._planHolen(); this._sagen('Der Zeitplan ist gespeichert.');
          } catch (e) { this._sagen(e?.message || 'Der Zeitplan wurde nicht gespeichert.', true); }
        } }), el('button', { type: 'button', textContent: 'Abbrechen', onclick: fertig })));
    }

    /** Was zuletzt von hier gestartet wurde. Der Vorhang selbst meldet sein Bild nicht. */
    _laeuft() {
      const wann = (l) => Math.max(...l.map((s) => Date.parse(this._hass.states['script.lichtvorhang_' + s]?.attributes.last_triggered) || 0));
      const w = this._zustand(ZULETZT), [art, nr] = w.split(':');
      if (!w || wann(ANDERE) > wann(BILD)) return null;
      if (art === 'design' && nr) return { id: w, zeit: wann(BILD), nr, name: this._designs.find((d) => d.nr === nr)?.name || 'Design' };
      if (art === 'entwurf' && nr) return { id: w, zeit: wann(BILD), entwurf: nr, name: 'Eigenes Bild' };
      const s = this._szenen.find((x) => x.id === w);
      return { id: w, zeit: wann(BILD), name: s?.name || w, szene: s };
    }
    _stand() {
      const h = this._hass, f = this._f, l = h.states['light.lichtvorhang'], a = l?.attributes || {}, an = l?.state === 'on', da = l && l.state !== 'unavailable';
      const b = this._laeuft(), rgb = a.rgb_color || [255, 180, 100], hell = a.brightness ? Math.max(1, Math.round(a.brightness / 2.55)) : 0;
      const on = (x) => h.states[`binary_sensor.lichtvorhang_${x}_online`]?.state;
      const neu = JSON.stringify([an, da, b?.id, b?.name, b?.zeit, b ? 0 : rgb, hell, on('links'), on('rechts'), h.states['schedule.govee_vorhang_zeitplan']?.state]);
      if (neu === this._alt) return;
      this._alt = neu; this._an = an;
      f.art.textContent = !da ? 'Nicht erreichbar' : !an ? 'Beide Vorhänge sind aus' : b ? `Zuletzt von hier gesendet${b.zeit > 0 ? ', ' + new Date(b.zeit).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }) + ' Uhr' : ''}` : 'Beide Vorhänge';
      f.name.textContent = b ? b.name : 'Einfarbig';
      f.nochmal.hidden = !(an && b);
      f.strom.setAttribute('aria-pressed', String(an));
      f.strom.disabled = !da;
      f.strom.replaceChildren(icon('mdi:power'), an ? 'Ausschalten' : 'Einschalten');
      if (!this._zieht) { f.regler.value = hell || 1; f.zahl.textContent = an ? hell + ' %' : 'aus'; }
      f.regler.disabled = !an;
      f.lage.replaceChildren(...['links', 'rechts'].map((x) => el('span', {}, el('i', { className: 'punkt' + (on(x) === 'on' ? '' : ' weg') }), `${x === 'links' ? 'Links' : 'Rechts'} ${on(x) === 'on' ? 'verbunden' : 'nicht verbunden'}`)));
      f.buehne.classList.toggle('aus', !an);
      f.buehne.setAttribute('aria-label', 'Vorschau: ' + f.name.textContent);
      const zeig = el('div', { className: 'sym', textContent: b && !b.nr ? 'Keine Vorschau' : '' });
      zeig.style.background = b ? '#0b1020' : `rgb(${rgb})`;
      const echt = b?.szene && this._echt?.[b.szene.id];
      f.buehne.replaceChildren(...(echt ? [el('img', { alt: '', src: '/local/lichtvorhang-szenen/' + echt })] : [zeig]));
      if (b?.nr) this._laden([b.nr]).then(() => { if (this._laeuft()?.nr === b.nr && this._bilder[b.nr]) f.buehne.replaceChildren(el('img', { alt: '', src: this._bilder[b.nr] })); });
      this._markieren();
    }
    async _laden(nrn) {
      const fehlt = nrn.filter((n) => !(n in this._bilder));
      for (let i = 0; i < fehlt.length; i += 40) {
        try { for (const [n, b] of Object.entries((await this._ws({ aktion: 'bilder', nrn: fehlt.slice(i, i + 40) })).bilder)) this._bilder[n] = 'data:image/png;base64,' + b; } catch { /* ohne Vorschau weiter */ }
      }
    }
    _markieren() {
      const id = this._laeuft()?.id;
      for (const b of this.shadowRoot.querySelectorAll('.k>.b')) b.classList.toggle('an', b.dataset.id === id);
    }

    _kachel(x) {
      const design = 'nr' in x, herz = design ? x.herz : this._fav().includes(x.k);
      const echt = !design && this._echt?.[x.id];
      const bild = echt ? el('img', { className: 'v', alt: '', src: '/local/lichtvorhang-szenen/' + echt }) : design ? el('img', { className: 'v', alt: '' }) : el('span', { className: 'v ohne', textContent: 'Ohne Vorschau' });
      if (design) bild.dataset.nr = x.nr;
      const b = el('button', { className: 'b', type: 'button', title: x.name, onclick: () => this._starten(x, b) }, bild, el('span', { className: 'n', textContent: x.name }));
      b.dataset.id = design ? 'design:' + x.nr : x.id;
      const h = el('button', { className: 'h', type: 'button', 'aria-pressed': String(herz), 'aria-label': `${x.name}: ${herz ? 'Herz entfernen' : 'Herz geben'}`, innerHTML: HERZ, onclick: () => this._herz(x, !herz) });
      return el('div', { className: 'k' }, b, h);
    }
    _reihe(ziel, titel, liste, leer, mehr) {
      ziel.hidden = !liste.length && !leer;
      ziel.replaceChildren(el('h3', {}, titel, mehr ? el('button', { type: 'button', textContent: 'Alle ansehen', onclick: () => this._geh(mehr) }) : null),
        liste.length ? el('div', { className: 'feld' }, ...liste.map((x) => this._kachel(x))) : el('p', { className: 'leer', textContent: leer }));
    }
    async _listen() {
      const f = this._f, w = glatt(f.suche.value).trim().split(' ').filter(Boolean), fav = this._fav(), t = new Date(), tag = (t.getMonth() + 1) * 100 + t.getDate();
      const alle = [...this._designs, ...this._szenen];
      f.lieb.hidden = f.anlass.hidden = f.treffer.hidden = true;
      if (w.length) {
        const g = alle.filter((x) => w.every((y) => x.such.includes(y)));
        this._reihe(f.treffer, g.length === 1 ? '1 Treffer' : `${g.length > 60 ? 'Die ersten 60 von ' : ''}${g.length} Treffer`, g.slice(0, 60), 'Nichts gefunden. Versuche ein kürzeres Wort.');
      } else {
        const lieb = [...this._designs.filter((x) => x.herz), ...fav.map((k) => this._szenen.find((s) => s.k === k)).filter(Boolean)];
        this._reihe(f.lieb, 'Lieblinge', lieb, alle.length ? 'Noch keine Lieblinge. Gib einem Bild ein Herz, dann steht es hier.' : 'Bilder werden geladen …');
        const a = ANLASS.find(([von, bis, art]) => tag >= von && tag <= bis && this._designs.some((d) => d.art === art));
        if (a) this._reihe(f.anlass, 'Passend zu ' + a[3], this._designs.filter((d) => d.art === a[2] && !d.herz).slice(0, MEHR), '', 'fan-designs');
      }
      this._markieren();
      const bilder = [...this.shadowRoot.querySelectorAll('img[data-nr]')];
      await this._laden(bilder.map((b) => b.dataset.nr));
      for (const b of bilder) if (this._bilder[b.dataset.nr]) b.src = this._bilder[b.dataset.nr];
    }

    async _starten(x, b) {
      if (this._sendet) return this._sagen('Es wird noch ein Bild gesendet, einen Moment bitte.');
      this._sendet = b.disabled = true;
      this._sagen(`„${x.name}“ wird gesendet …`, false, true);
      try {
        await ('nr' in x ? this._ws({ aktion: 'starten', nr: x.nr }) : 'entwurf' in x ? this._ws({ aktion: 'starten', entwurf: x.entwurf }) : this._hass.callService('script', 'lichtvorhang_gross', { szene: x.id }));
        this._sagen(`„${x.name}“ ist gesendet.`);
      } catch (e) { this._sagen(e?.message || 'Der Lichtvorhang hat nicht reagiert.', true); }
      this._sendet = b.disabled = false;
    }
    async _herz(x, an) {
      try {
        if ('nr' in x) { await this._ws({ aktion: 'herz', nr: x.nr, an }); x.herz = an; this._listen(); } else {
          const f = this._fav().filter((k) => k !== x.k);
          await this._hass.callService('input_text', 'set_value', { entity_id: FAV, value: (an ? [...f, x.k] : f).join('') });
        }
      } catch (e) { this._sagen(e?.message || 'Das Herz wurde nicht gespeichert.', true); }
    }
    async _dienst(d, s, daten) { try { await this._hass.callService(d, s, daten); } catch (e) { this._sagen(e?.message || 'Der Lichtvorhang hat nicht reagiert.', true); } }
    _sagen(text, schlecht = false, bleibt = false) {
      const m = this._f.meldung;
      m.textContent = text; m.hidden = false; m.classList.toggle('schlecht', schlecht);
      clearTimeout(this._uhr);
      if (!bleibt) this._uhr = setTimeout(() => { m.hidden = true; }, 5000);
    }
  }
  Karte.pruefen = { abende, bloecke };
  customElements.get('lichtvorhang-start-card') || customElements.define('lichtvorhang-start-card', Karte);
})();
