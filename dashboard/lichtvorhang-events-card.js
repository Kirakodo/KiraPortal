// Unterseite „Events“: Festtage am Lichtvorhang ein- und ausschalten und einstellen.
// Quelle ist sensor.lichtvorhang_events, gespeichert wird in input_boolean/input_text.lichtvorhang_ev_<id>.
(() => {
  const SENSOR = 'sensor.lichtvorhang_events', MAX = 100;
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith('on') ? e.addEventListener(n.slice(2), v) : n in e ? (e[n] = v) : e.setAttribute(n, v);
    e.append(...k.filter((x) => x != null));
    return e;
  };
  const icon = (i) => el('ha-icon', { icon: i });
  const glatt = (t) => t.toLowerCase().replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss');
  const datum = (d, o = { day: 'numeric', month: 'long' }) => new Date(d + 'T12:00').toLocaleDateString('de-DE', o);
  const zeitraum = (e) => (!e.beginn ? 'Noch kein Datum' : e.beginn === e.ende ? datum(e.beginn, { weekday: 'long', day: 'numeric', month: 'long' }) : `${datum(e.beginn)} bis ${datum(e.ende)}`);
  /** Einstellungen als ein Text: ignorieren|von|bis|Wechsel|Inhalte|Gruß|MM-TT MM-TT|Name (höchstens 255 Zeichen).
   *  Inhalte: 0270 = Design, e<id> = eigenes Bild, a<id> = Ablauf, s<Name> = große Szene, f<rrggbb> = Farbe */
  const packen = (e, tage) => [e.immer ? 1 : 0, e.von, e.bis, e.wechsel, e.bilder.join(','), e.gruss, tage, e.eigen ? e.name.replace(/\|/g, ' ').trim().slice(0, 30) : ''].join('|');
  /** Passt nicht alles ins Hauptfeld, geht es in den Feldern _2 bis _4 weiter. Jedes fasst 255 Zeichen */
  const aufteilen = (e, tage, mehr) => {
    const teile = [[]], platz = 255 - packen({ ...e, bilder: [] }, tage).length;
    for (const i of e.bilder) {
      const t = teile[teile.length - 1];
      if ([...t, i].join(',').length <= (teile.length === 1 ? platz : 255)) t.push(i); else teile.push([i]);
    }
    if (teile.length > 1 + mehr) throw new Error('Das ist zu viel auf einmal. Bitte ein paar Inhalte herausnehmen.');
    return [packen({ ...e, bilder: teile[0] }, tage), ...Array.from({ length: mehr }, (_, n) => (teile[n + 1] || []).join(','))];
  };
  /** Höchstens ein falsches Zeichen: vertauscht, fehlend, zu viel oder anders */
  const fast = (a, b) => {
    if (Math.abs(a.length - b.length) > 1) return false;
    let i = 0; while (i < a.length && a[i] === b[i]) i++;
    let j = 0; while (j < Math.min(a.length, b.length) - i && a[a.length - 1 - j] === b[b.length - 1 - j]) j++;
    const x = a.slice(i, a.length - j), y = b.slice(i, b.length - j);
    return (x.length <= 1 && y.length <= 1) || (x.length === 2 && y.length === 2 && x[0] === y[1] && x[1] === y[0]);
  };
  const suchen = (alle, frage) => {
    const w = glatt(frage).split(/\s+/).filter(Boolean), g = alle.filter((x) => w.every((t) => x.such.includes(t)));
    if (g.length || !w.some((t) => t.length >= 5)) return g;
    return alle.filter((x) => { const worte = x.such.split(/[^a-z0-9]+/); return w.every((t) => x.such.includes(t) || (t.length >= 5 && worte.some((y) => fast(t, y)))); });
  };
  const gruss = (t) => glatt(t).toUpperCase().replace(/[^A-Z0-9 ]/g, '').split(/\s+/).filter(Boolean);
  const ARTEN = [['d', 'Designs'], ['e', 'Eigene Bilder'], ['s', 'Szenen'], ['f', 'Farben'], ['a', 'Abläufe']];
  const FARBEN = [['ffffff', 'Weiß'], ['ffb46b', 'Warmweiß'], ['ff0000', 'Rot'], ['ff7a00', 'Orange'], ['ffd000', 'Gelb'], ['00c030', 'Grün'], ['00c8c8', 'Türkis'], ['0050ff', 'Blau'], ['8000ff', 'Lila'], ['ff2090', 'Pink']];
  const CSS = `
:host{display:block;color:var(--primary-text-color);--flaeche:var(--ha-card-background,var(--card-background-color,#111827));--rand:var(--divider-color,#334);--leise:var(--secondary-text-color,#9aa8c7);--akzent:var(--primary-color,#3b82f6)}
*{box-sizing:border-box}[hidden]{display:none!important}button,input,select{font:inherit;color:inherit}button{cursor:pointer}:focus-visible{outline:2px solid var(--akzent);outline-offset:2px}
.alles{display:grid;gap:18px;max-width:1300px;margin:0 auto;padding:16px}
.kopf h2{margin:0 0 4px;font-size:1.5rem;font-weight:600}.kopf p{margin:0;color:var(--leise)}
.liste{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,390px),1fr));gap:14px;align-items:start}
.ev{padding:14px 16px;background:var(--flaeche);border:1px solid var(--rand);border-radius:16px}.ev.jetzt{border-color:var(--akzent);box-shadow:0 0 0 1px var(--akzent)}.ev.weit{grid-column:1/-1}
.zeile{display:flex;align-items:center;gap:12px}.zeile>div{flex:1;min-width:0}.zeile ha-icon{color:var(--akzent);--mdc-icon-size:28px}.zeile b{display:block;font-size:1.08rem;font-weight:600;overflow-wrap:anywhere}.zeile small{color:var(--leise);font-size:.88rem}
.aus .zeile ha-icon,.aus .bilder{opacity:.45}
.an-aus{position:relative;flex:none;width:54px;height:44px;padding:0;background:none;border:0}.an-aus::before{content:"";position:absolute;inset:8px 0;border-radius:14px;background:#475569;transition:background .2s}.an-aus::after{content:"";position:absolute;top:11px;left:3px;width:22px;height:22px;border-radius:50%;background:#fff;transition:transform .2s}.an-aus[aria-checked=true]::before{background:var(--akzent)}.an-aus[aria-checked=true]::after{transform:translateX(26px)}
.bilder{display:grid;grid-template-columns:repeat(5,1fr);gap:6px;margin-top:12px}.kachel{display:grid;place-items:center;overflow:hidden;color:#fff;font-size:1.5rem;--mdc-icon-size:30px}.bilder img,.wahl img{display:block}.bilder img,.wahl img,.kachel{width:100%;aspect-ratio:40/26;object-fit:contain;image-rendering:pixelated;background:#05070c;border-radius:6px}
.fuss{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin-top:12px;color:var(--leise);font-size:.88rem}.fuss span{flex:1;min-width:150px}
.kn{min-height:44px;padding:0 16px;white-space:nowrap;background:none;border:1px solid var(--rand);border-radius:12px}.kn.haupt{color:#fff;background:var(--akzent);border-color:var(--akzent)}
.form{display:grid;gap:16px;margin-top:16px;padding-top:16px;border-top:1px solid var(--rand)}.form p{margin:2px 0 0;color:var(--leise);font-size:.88rem}
.felder{display:flex;flex-wrap:wrap;gap:12px}.felder label{display:grid;gap:4px;font-size:.88rem;color:var(--leise)}.felder input,.felder select,.suche{min-height:44px;padding:0 12px;font-size:16px;color:var(--primary-text-color);background:var(--flaeche);border:1px solid var(--rand);border-radius:10px;color-scheme:dark}.suche{width:100%}
.wahl{display:grid;grid-template-columns:repeat(auto-fill,minmax(96px,1fr));gap:8px;max-height:380px;overflow:auto;margin-top:10px}.wahl button{position:relative;padding:3px;background:none;border:2px solid transparent;border-radius:9px;font-size:.76rem;text-align:left}.wahl button[aria-pressed=true]{border-color:var(--akzent)}.wahl span{display:block;height:2.4em;margin-top:3px;overflow:hidden;line-height:1.2}
.gewaehlt{max-height:640px;overflow:auto;display:grid;grid-template-columns:repeat(auto-fill,minmax(132px,1fr));gap:10px;margin:10px 0 16px}.gewaehlt>div{padding:6px;border:1px solid var(--rand);border-radius:12px;font-size:.78rem}.gewaehlt .kachel{pointer-events:none}.gewaehlt img{display:block;width:100%;aspect-ratio:40/26;object-fit:contain;image-rendering:pixelated;background:#05070c;border-radius:6px}.gewaehlt span{display:block;height:2.4em;margin:4px 0;overflow:hidden;line-height:1.2}.gewaehlt nav{display:grid;grid-template-columns:repeat(3,1fr);gap:4px}.gewaehlt nav button{min-height:44px;padding:0;background:none;border:1px solid var(--rand);border-radius:8px}.gewaehlt nav button:disabled{opacity:.3}
.reiter{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}.reiter .kn[aria-pressed=true]{color:#fff;background:var(--akzent);border-color:var(--akzent)}.eigene{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:10px}.eigene input{width:64px;height:44px;padding:2px;background:none;border:1px solid var(--rand);border-radius:10px}
.knoepfe{display:flex;flex-wrap:wrap;gap:10px}
.meldung{position:fixed;z-index:9;left:16px;right:16px;bottom:calc(24px + env(safe-area-inset-bottom));max-width:460px;margin:0 auto;padding:12px 16px;color:#fff;text-align:center;background:#1e3a8a;border-radius:12px;pointer-events:none}.meldung.schlecht{background:#991b1b}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}`;

  class Karte extends HTMLElement {
    constructor() { super(); this._bild = {}; this._designs = []; this._inhalt = new Map(); this.attachShadow({ mode: 'open' }); }
    setConfig(c) { this._c = c; }
    getCardSize() { return 12; }
    getGridOptions() { return { columns: 'full', rows: 'auto' }; }
    set hass(h) {
      const erst = !this._hass; this._hass = h;
      if (erst) { this._bauen(); this._holen(); }
      const l = h.states[SENSOR]?.attributes.liste;
      if (l !== this._alt) { this._alt = l; if (!this._offen) this._zeigen(); }
    }
    _ws(anfrage) { return this._hass.callWS({ type: 'kiraportal/designs', anfrage }); }
    async _holen() {
      let d;
      try { d = await this._ws({ aktion: 'liste' }); } catch { setTimeout(() => this.isConnected && this._holen(), 6000); return; }
      this._designs = d.designs;
      const alle = [...d.designs.map((x) => ({ i: x.nr, name: x.name, suche: `${x.titel} ${x.suchworte || ''}` })), ...(d.entwuerfe || []).map((x) => ({ i: 'e' + x.id, name: x.name })), ...(d.szenen || []).map((x) => ({ i: 's' + x.id, name: x.name, suche: x.id, e: x.e, a: x.a, b: x.b })), ...FARBEN.map(([w, name]) => ({ i: 'f' + w, name }))];
      // Abläufe kann ein Event erst starten, wenn KiraPortal den Dienst dafür hat
      if (this._hass.services.kiraportal?.ablauf_starten) {
        try { alle.push(...(await this._hass.callWS({ type: 'kiraportal/ablaeufe', anfrage: { aktion: 'liste' } })).ablaeufe.map((x) => ({ i: 'a' + x.id, name: x.name }))); } catch { /* dann ohne Abläufe */ }
      }
      this._inhalt = new Map(alle.map((x) => [x.i, { ...x, such: glatt(`${x.name} ${x.suche || ''}`) }]));
      if (!this._offen) this._zeigen();
    }
    _bauen() {
      this._kopf = el('div', { className: 'kopf' }); this._liste = el('div', { className: 'liste' });
      this._meld = el('div', { className: 'meldung', hidden: true, role: 'status' });
      this.shadowRoot.append(el('style', { textContent: CSS }), el('div', { className: 'alles' }, this._kopf, this._liste), this._meld);
      this._zeigen();
    }
    _zeigen() {
      const alle = this._alt || [];
      const jetzt = alle.find((e) => e.jetzt), kommt = alle.filter((e) => e.an && e.beginn && e.beginn > e.tag).sort((a, b) => a.beginn.localeCompare(b.beginn))[0];
      this._kopf.replaceChildren(el('h2', { textContent: 'Events' }), el('p', { textContent: !alle.length ? 'Die Events werden geladen …' : (jetzt ? `Gerade läuft: ${jetzt.name}. ` : '') + (kommt ? `Als Nächstes: ${kommt.name}, ${zeitraum(kommt)}.` : '') }));
      // Was läuft oder bald kommt, steht oben, ohne Datum unten
      this._liste.replaceChildren(...[...alle].sort((a, b) => (a.beginn || '9').localeCompare(b.beginn || '9')).map((e) => this._karte(e)));
      this._bilderLaden(this._liste);
    }
    _art(i) { return /^\d/.test(i) ? 'd' : i[0]; }
    _info(i) { return this._inhalt.get(i) || { i, name: { d: 'Nr. ' + i, e: 'Eigenes Bild', s: i.slice(1), f: 'Farbe #' + i.slice(1), a: 'Ablauf' }[this._art(i)] }; }
    /** Vorschau zu jeder Art von Inhalt */
    _kachel(i) {
      const art = this._art(i), x = this._info(i);
      if (art === 'd' || art === 'e') return el('img', { alt: '', 'data-nr': i });
      const k = el('div', { className: 'kachel' });
      if (art === 'f') k.style.background = '#' + i.slice(1);
      else if (art === 's') { k.style.background = x.a ? `linear-gradient(135deg,${x.a},${x.b})` : '#1e293b'; k.textContent = x.e || '✨'; }
      else { k.style.background = '#1e293b'; k.append(icon('mdi:playlist-play')); }
      return k;
    }
    _schalter(an, name, wenn) { return el('button', { className: 'an-aus', type: 'button', role: 'switch', 'aria-checked': String(an), 'aria-label': name, onclick: wenn }); }
    _kurz(e) {
      if (e.art === 'ablauf') return e.immer ? '23:00 bis 01:30 Uhr, egal was der Zeitplan sagt' : 'Nur, wenn der Zeitplan um diese Zeit an ist';
      return e.immer ? `${e.von} bis ${e.bis} Uhr, egal was der Zeitplan sagt` : 'Solange der Zeitplan an ist';
    }
    _karte(e) {
      const k = el('section', { className: `ev${e.an ? '' : ' aus'}${e.jetzt ? ' jetzt' : ''}` });
      k.append(el('div', { className: 'zeile' }, icon(e.icon), el('div', {}, el('b', { textContent: e.name }), el('small', { textContent: zeitraum(e) + (e.jetzt ? ', läuft gerade' : '') })),
        this._schalter(e.an, `${e.name} an oder aus`, () => this._dienst('input_boolean', e.an ? 'turn_off' : 'turn_on', { entity_id: 'input_boolean.lichtvorhang_ev_' + e.id }))),
      el('div', { className: 'bilder' }, ...e.bilder.slice(0, 5).map((n) => this._kachel(n))),
      el('div', { className: 'fuss' }, el('span', { textContent: this._kurz(e) }), el('button', { className: 'kn', type: 'button', textContent: 'Einstellen', onclick: () => this._einstellen(e, k) })));
      return k;
    }
    _einstellen(e0, k) {
      if (this._offen) { this._offen = null; this._zeigen(); k = null; }
      const e = { ...e0, bilder: [...e0.bilder] }, ablauf = e.art === 'ablauf';
      this._offen = e.id;
      const neu = this._karte(e0); neu.classList.add('weit');
      neu.querySelector('.fuss').remove(); neu.querySelector('.bilder').remove();
      const zeit = (n, t) => el('label', {}, t, el('input', { type: 'time', value: e[n], onchange: (x) => { e[n] = x.target.value; } }));
      const zeiten = el('div', {}, el('div', { className: 'felder' }, zeit('von', 'Von'), zeit('bis', 'Bis')), el('p', { textContent: 'Geht „Bis“ über Mitternacht, gilt es für die Nacht danach (höchstens 05:00 Uhr).' }));
      const satz = el('p');
      const stand = () => {
        zeiten.hidden = ablauf || !e.immer;
        satz.textContent = e.immer ? (ablauf ? 'Ja: Silvester läuft von 23:00 bis 01:30 Uhr, auch wenn der Zeitplan ausschalten will.' : 'Ja: Das Event läuft zu den Zeiten unten, auch wenn der Zeitplan früher aus oder später an geht.')
          : (ablauf ? 'Nein: Ist der Zeitplan um 23:00 Uhr aus, gibt es keinen Countdown.' : 'Nein: Das Event läuft nur, solange der Zeitplan den Vorhang anhat.');
      };
      const ign = this._schalter(e.immer, 'Zeitplan ignorieren', () => { e.immer = !e.immer; ign.setAttribute('aria-checked', String(e.immer)); stand(); });
      stand();
      const form = el('div', { className: 'form' }, el('div', {}, el('div', { className: 'zeile' }, el('div', {}, el('b', { textContent: 'Zeitplan ignorieren' })), ign), satz), zeiten);
      let von = e.beginn, bis = e.ende;
      if (e.eigen) {
        const tag = (t, w, s) => el('label', {}, t, el('input', { type: 'date', value: w, onchange: (x) => s(x.target.value) }));
        form.append(el('div', {}, el('div', { className: 'felder' }, el('label', {}, 'Name', el('input', { type: 'text', value: e.name, maxLength: 30, onchange: (x) => { e.name = x.target.value; } })), tag('Erster Tag', von, (w) => { von = w; }), tag('Letzter Tag', bis, (w) => { bis = w; })), el('p', { textContent: 'Wiederholt sich jedes Jahr. Für einen einzigen Tag reicht „Erster Tag“.' })));
      }
      const wechsel = el('select', { onchange: (x) => { e.wechsel = Number(x.target.value); } }, ...[[0, 'nie'], [5, 'alle 5 Minuten'], [10, 'alle 10 Minuten'], [15, 'alle 15 Minuten'], [30, 'alle 30 Minuten'], [60, 'jede Stunde']].filter(([w]) => !ablauf || w < 60).map(([w, t]) => el('option', { value: w, textContent: t, selected: w === e.wechsel })));
      form.append(el('div', {}, el('div', { className: 'felder' }, el('label', {}, 'Inhalt wechseln', wechsel), ablauf ? null : el('label', {}, 'Gruß zum Start', el('input', { type: 'text', value: e.gruss, onchange: (x) => { e.gruss = x.target.value; } }))),
        el('p', { textContent: ablauf ? 'Deine Inhalte laufen von 23:00 bis 23:45 Uhr. Danach kommen immer Countdown und Neujahrsgruß.' : 'Der Gruß erscheint Wort für Wort: höchstens 4 Wörter mit je 6 Buchstaben. Leer heißt kein Gruß.' })));
      form.append(this._auswahl(e, ablauf));
      const zu = () => { this._offen = null; this._zeigen(); };
      form.append(el('div', { className: 'knoepfe' }, el('button', { className: 'kn haupt', type: 'button', textContent: 'Speichern', onclick: async () => {
        try {
          if (!e.bilder.length) throw new Error('Bitte mindestens einen Inhalt auswählen.');
          if (!ablauf) {
            const min = (t) => { const [h, m] = t.split(':').map(Number); return (h * 60 + m + 1140) % 1440; };
            if (e.immer && (!e.von || !e.bis || min(e.bis) <= min(e.von))) throw new Error('„Bis“ muss nach „Von“ liegen und spätestens 04:59 Uhr sein.');
            const g = gruss(e.gruss);
            if (g.length > 4 || g.some((w) => w.length > 6)) throw new Error('Der Gruß darf höchstens 4 Wörter mit je 6 Buchstaben haben.');
            e.gruss = g.join(' ');
          }
          const tage = e.eigen && von ? `${von.slice(5)} ${(bis && bis >= von ? bis : von).slice(5)}` : '';
          const feld = 'input_text.lichtvorhang_ev_' + e.id, mehr = [2, 3, 4].filter((n) => this._hass.states[`${feld}_${n}`]).length;
          const [text, ...rest] = aufteilen(e, tage, mehr);
          const setzen = (entity_id, value) => this._hass.callService('input_text', 'set_value', { entity_id, value });
          for (const [n, t] of rest.entries()) if ((this._hass.states[`${feld}_${n + 2}`].state || '').replace(/^unknown$/, '') !== t) await setzen(`${feld}_${n + 2}`, t);
          await setzen(feld, text);
          this._sagen(`${e.name} ist gespeichert.`); zu();
        } catch (f) { this._sagen(f?.message || 'Das Event wurde nicht gespeichert.', true); }
      } }), el('button', { className: 'kn', type: 'button', textContent: 'Abbrechen', onclick: zu })));
      neu.append(form);
      const alt = k || [...this._liste.children].find((x) => x.querySelector('b')?.textContent === e0.name);
      alt.replaceWith(neu); this._bilderLaden(neu);
      neu.scrollIntoView({ block: 'nearest' });
    }
    /** Was das Event zeigt: oben die gewählten Inhalte in ihrer Reihenfolge, darunter die Auswahl nach Art */
    _auswahl(e, ablauf) {
      const zahl = el('b'), gewaehlt = el('div', { className: 'gewaehlt' }), wahl = el('div', { className: 'wahl' }), reiter = el('div', { className: 'reiter' }), eigene = el('div', { className: 'eigene' });
      const suche = el('input', { className: 'suche', type: 'search', oninput: () => fuellen() });
      const arten = ARTEN.filter(([a]) => a !== 'a' || (!ablauf && this._hass.services.kiraportal?.ablauf_starten));
      let art = 'd';
      const oben = () => {
        zahl.textContent = `Inhalte (${e.bilder.length})`;
        gewaehlt.replaceChildren(...e.bilder.map((i, n) => {
          const name = this._info(i).name;
          const tausch = (um) => { const b = [...e.bilder]; [b[n], b[n + um]] = [b[n + um], b[n]]; e.bilder = b; oben(); };
          const kn = (z, was, aus, wenn) => el('button', { type: 'button', 'aria-label': `${name} ${was}`, title: was, disabled: aus, onclick: wenn }, icon(z));
          return el('div', {}, this._kachel(i), el('span', { textContent: name, title: name }), el('nav', {}, kn('mdi:chevron-left', 'weiter nach vorn', !n, () => tausch(-1)), kn('mdi:close', 'entfernen', false, () => um(i)), kn('mdi:chevron-right', 'weiter nach hinten', n === e.bilder.length - 1, () => tausch(1))));
        }));
        this._bilderLaden(gewaehlt);
      };
      const um = (i) => {
        const da = e.bilder.includes(i);
        if (!da && e.bilder.length >= MAX) return this._sagen(`Höchstens ${MAX} Inhalte je Event.`, true);
        e.bilder = da ? e.bilder.filter((n) => n !== i) : [...e.bilder, i];
        oben();
        for (const b of wahl.children) if (b.dataset.i) b.setAttribute('aria-pressed', String(e.bilder.includes(b.dataset.i)));
      };
      const fuellen = () => {
        const alle = [...this._inhalt.values()].filter((x) => this._art(x.i) === art), g = suchen(alle, suche.value);
        wahl.replaceChildren(...g.slice(0, 120).map((x) => el('button', { type: 'button', title: x.name, 'data-i': x.i, 'aria-pressed': String(e.bilder.includes(x.i)), onclick: () => um(x.i) }, this._kachel(x.i), el('span', { textContent: x.name }))));
        if (!g.length) wahl.append(el('p', { textContent: alle.length ? 'Nichts gefunden.' : art === 'e' ? 'Noch keine eigenen Bilder. Du machst sie im Designer.' : art === 'a' ? 'Noch keine Abläufe angelegt.' : 'Die Liste lädt noch.' }));
        else if (g.length > 120) wahl.append(el('p', { textContent: `Noch ${g.length - 120} weitere. Bitte suchen.` }));
        this._bilderLaden(wahl);
      };
      const zeigen = (a) => {
        art = a; suche.value = ''; suche.hidden = art === 'f'; eigene.hidden = art !== 'f';
        suche.placeholder = { d: 'Designs suchen, zum Beispiel Hase', e: 'Eigene Bilder suchen', s: 'Szenen suchen', a: 'Abläufe suchen' }[art] || ''; suche.setAttribute('aria-label', suche.placeholder || 'Suchen');
        for (const b of reiter.children) b.setAttribute('aria-pressed', String(b.dataset.art === art));
        fuellen();
      };
      reiter.append(...arten.map(([a, t]) => el('button', { type: 'button', className: 'kn', textContent: t, 'data-art': a, onclick: () => zeigen(a) })));
      const farbe = el('input', { type: 'color', value: '#ff8000', 'aria-label': 'Eigene Farbe' });
      eigene.append(farbe, el('button', { type: 'button', className: 'kn', textContent: 'Diese Farbe hinzufügen', onclick: () => { const i = 'f' + farbe.value.slice(1).toLowerCase(); if (!e.bilder.includes(i)) um(i); } }));
      oben(); zeigen('d');
      return el('div', {}, zahl, el('p', { textContent: 'Das zeigt der Vorhang der Reihe nach. Mit den Pfeilen verschiebst du, mit dem Kreuz nimmst du etwas heraus.' }), gewaehlt, el('b', { textContent: 'Hinzufügen' }), reiter, suche, eigene, wahl);
    }
    async _bilderLaden(wo) {
      const b = [...wo.querySelectorAll('img[data-nr]')], fehlt = [...new Set(b.map((x) => x.dataset.nr))].filter((n) => !(n in this._bild));
      for (let i = 0; i < fehlt.length; i += 40) {
        const teil = fehlt.slice(i, i + 40), eigene = teil.filter((n) => n[0] === 'e');
        try {
          const d = await this._ws({ aktion: 'bilder', nrn: teil.filter((n) => n[0] !== 'e'), ...(eigene.length ? { entwuerfe: eigene.map((n) => n.slice(1)) } : {}) });
          for (const [n, x] of Object.entries(d.bilder)) this._bild[n] = 'data:image/png;base64,' + x;
          for (const [n, x] of Object.entries(d.entwuerfe || {})) this._bild['e' + n] = this._malen(x);
        } catch { /* ohne Vorschau weiter */ }
      }
      for (const x of b) if (this._bild[x.dataset.nr]) x.src = this._bild[x.dataset.nr];
    }
    /** Eigene Bilder kommen als Punkte (40 x 26, je 3 Byte), nicht als PNG */
    _malen(b64) {
      const roh = atob(b64), c = el('canvas', { width: 40, height: 26 }), x = c.getContext('2d'), p = x.createImageData(40, 26);
      for (let i = 0; i < 1040; i++) { for (let k = 0; k < 3; k++) p.data[i * 4 + k] = roh.charCodeAt(i * 3 + k); p.data[i * 4 + 3] = 255; }
      x.putImageData(p, 0, 0);
      return c.toDataURL();
    }
    async _dienst(d, s, daten) { try { await this._hass.callService(d, s, daten); } catch (e) { this._sagen(e?.message || 'Das hat nicht geklappt.', true); } }
    _sagen(text, schlecht = false) {
      this._meld.textContent = text; this._meld.hidden = false; this._meld.classList.toggle('schlecht', schlecht);
      clearTimeout(this._uhr); this._uhr = setTimeout(() => { this._meld.hidden = true; }, 5000);
    }
  }
  customElements.get('lichtvorhang-events-card') || customElements.define('lichtvorhang-events-card', Karte);
})();
