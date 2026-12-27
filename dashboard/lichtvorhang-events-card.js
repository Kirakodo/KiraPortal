// Unterseite „Events“: Festtage am Lichtvorhang ein- und ausschalten und einstellen.
// Quelle ist sensor.lichtvorhang_events, gespeichert wird in input_boolean/input_text.lichtvorhang_ev_<id>.
(() => {
  const SENSOR = 'sensor.lichtvorhang_events', MAX = 20;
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
  /** Einstellungen als ein Text: ignorieren|von|bis|Wechsel|Bilder|Gruß|MM-TT MM-TT|Name (höchstens 255 Zeichen) */
  const packen = (e, tage) => [e.immer ? 1 : 0, e.von, e.bis, e.wechsel, e.bilder.join(','), e.gruss, tage, e.eigen ? e.name.replace(/\|/g, ' ').trim().slice(0, 30) : ''].join('|');
  const gruss = (t) => glatt(t).toUpperCase().replace(/[^A-Z0-9 ]/g, '').split(/\s+/).filter(Boolean);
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
.bilder{display:grid;grid-template-columns:repeat(5,1fr);gap:6px;margin-top:12px}.bilder img,.wahl img{display:block;width:100%;aspect-ratio:40/26;object-fit:contain;image-rendering:pixelated;background:#05070c;border-radius:6px}
.fuss{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin-top:12px;color:var(--leise);font-size:.88rem}.fuss span{flex:1;min-width:150px}
.kn{min-height:44px;padding:0 16px;white-space:nowrap;background:none;border:1px solid var(--rand);border-radius:12px}.kn.haupt{color:#fff;background:var(--akzent);border-color:var(--akzent)}
.form{display:grid;gap:16px;margin-top:16px;padding-top:16px;border-top:1px solid var(--rand)}.form p{margin:2px 0 0;color:var(--leise);font-size:.88rem}
.felder{display:flex;flex-wrap:wrap;gap:12px}.felder label{display:grid;gap:4px;font-size:.88rem;color:var(--leise)}.felder input,.felder select,.suche{min-height:44px;padding:0 12px;font-size:16px;color:var(--primary-text-color);background:var(--flaeche);border:1px solid var(--rand);border-radius:10px;color-scheme:dark}.suche{width:100%}
.wahl{display:grid;grid-template-columns:repeat(auto-fill,minmax(96px,1fr));gap:8px;max-height:380px;overflow:auto;margin-top:10px}.wahl button{position:relative;padding:3px;background:none;border:2px solid transparent;border-radius:9px;font-size:.76rem;text-align:left}.wahl button[aria-pressed=true]{border-color:var(--akzent)}.wahl span{display:block;height:2.4em;margin-top:3px;overflow:hidden;line-height:1.2}
.knoepfe{display:flex;flex-wrap:wrap;gap:10px}
.meldung{position:fixed;z-index:9;left:16px;right:16px;bottom:calc(24px + env(safe-area-inset-bottom));max-width:460px;margin:0 auto;padding:12px 16px;color:#fff;text-align:center;background:#1e3a8a;border-radius:12px;pointer-events:none}.meldung.schlecht{background:#991b1b}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}`;

  class Karte extends HTMLElement {
    constructor() { super(); this._bild = {}; this._designs = []; this.attachShadow({ mode: 'open' }); }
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
      try { this._designs = (await this._ws({ aktion: 'liste' })).designs; } catch { setTimeout(() => this.isConnected && this._holen(), 6000); return; }
      this._zeigen();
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
    _schalter(an, name, wenn) { return el('button', { className: 'an-aus', type: 'button', role: 'switch', 'aria-checked': String(an), 'aria-label': name, onclick: wenn }); }
    _kurz(e) {
      if (e.art === 'ablauf') return e.immer ? '23:00 bis 01:30 Uhr, egal was der Zeitplan sagt' : 'Nur, wenn der Zeitplan um diese Zeit an ist';
      return e.immer ? `${e.von} bis ${e.bis} Uhr, egal was der Zeitplan sagt` : 'Solange der Zeitplan an ist';
    }
    _karte(e) {
      const k = el('section', { className: `ev${e.an ? '' : ' aus'}${e.jetzt ? ' jetzt' : ''}` });
      k.append(el('div', { className: 'zeile' }, icon(e.icon), el('div', {}, el('b', { textContent: e.name }), el('small', { textContent: zeitraum(e) + (e.jetzt ? ', läuft gerade' : '') })),
        this._schalter(e.an, `${e.name} an oder aus`, () => this._dienst('input_boolean', e.an ? 'turn_off' : 'turn_on', { entity_id: 'input_boolean.lichtvorhang_ev_' + e.id }))),
      el('div', { className: 'bilder' }, ...e.bilder.slice(0, 5).map((n) => el('img', { alt: '', 'data-nr': n }))),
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
      let von = e.beginn, bis = e.ende, wahl, zahl;
      if (e.eigen) {
        const tag = (t, w, s) => el('label', {}, t, el('input', { type: 'date', value: w, onchange: (x) => s(x.target.value) }));
        form.append(el('div', {}, el('div', { className: 'felder' }, el('label', {}, 'Name', el('input', { type: 'text', value: e.name, maxLength: 30, onchange: (x) => { e.name = x.target.value; } })), tag('Erster Tag', von, (w) => { von = w; }), tag('Letzter Tag', bis, (w) => { bis = w; })), el('p', { textContent: 'Wiederholt sich jedes Jahr. Für einen einzigen Tag reicht „Erster Tag“.' })));
      }
      if (!ablauf) {
        zahl = el('b');
        const wechsel = el('select', { onchange: (x) => { e.wechsel = Number(x.target.value); } }, ...[[0, 'nie'], [10, 'alle 10 Minuten'], [15, 'alle 15 Minuten'], [30, 'alle 30 Minuten'], [60, 'jede Stunde']].map(([w, t]) => el('option', { value: w, textContent: t, selected: w === e.wechsel })));
        form.append(el('div', {}, el('div', { className: 'felder' }, el('label', {}, 'Bild wechseln', wechsel), el('label', {}, 'Gruß zum Start', el('input', { type: 'text', value: e.gruss, onchange: (x) => { e.gruss = x.target.value; } }))), el('p', { textContent: 'Der Gruß erscheint Wort für Wort: höchstens 4 Wörter mit je 6 Buchstaben. Leer heißt kein Gruß.' })));
        wahl = el('div', { className: 'wahl' });
        const suche = el('input', { className: 'suche', type: 'search', placeholder: 'Bilder suchen, zum Beispiel Hase', 'aria-label': 'Bilder suchen', oninput: () => fuellen() });
        const zaehlen = () => { zahl.textContent = `Bilder (${e.bilder.length} ausgewählt)`; };
        const fuellen = () => {
          const w = glatt(suche.value).split(/\s+/).filter(Boolean);
          const g = w.length ? this._designs.filter((d) => w.every((x) => glatt(`${d.name} ${d.suchworte || ''}`).includes(x))).slice(0, 60) : e.bilder.map((n) => this._designs.find((d) => d.nr === n) || { nr: n, name: 'Nr. ' + n });
          wahl.replaceChildren(...g.map((d) => { const b = el('button', { type: 'button', title: d.name, 'aria-pressed': String(e.bilder.includes(d.nr)), onclick: () => {
            const da = e.bilder.includes(d.nr);
            if (!da && e.bilder.length >= MAX) return this._sagen(`Höchstens ${MAX} Bilder je Event.`, true);
            e.bilder = da ? e.bilder.filter((n) => n !== d.nr) : [...e.bilder, d.nr];
            b.setAttribute('aria-pressed', String(!da)); zaehlen();
          } }, el('img', { alt: '', 'data-nr': d.nr }), el('span', { textContent: d.name })); return b; }));
          this._bilderLaden(wahl);
        };
        zaehlen(); fuellen();
        form.append(el('div', {}, zahl, el('p', { textContent: 'Tippe ein Bild an, um es aufzunehmen oder herauszunehmen.' }), suche, wahl));
      }
      const zu = () => { this._offen = null; this._zeigen(); };
      form.append(el('div', { className: 'knoepfe' }, el('button', { className: 'kn haupt', type: 'button', textContent: 'Speichern', onclick: async () => {
        try {
          if (!ablauf) {
            if (!e.bilder.length) throw new Error('Bitte mindestens ein Bild auswählen.');
            const min = (t) => { const [h, m] = t.split(':').map(Number); return (h * 60 + m + 1140) % 1440; };
            if (e.immer && (!e.von || !e.bis || min(e.bis) <= min(e.von))) throw new Error('„Bis“ muss nach „Von“ liegen und spätestens 04:59 Uhr sein.');
            const g = gruss(e.gruss);
            if (g.length > 4 || g.some((w) => w.length > 6)) throw new Error('Der Gruß darf höchstens 4 Wörter mit je 6 Buchstaben haben.');
            e.gruss = g.join(' ');
          }
          const tage = e.eigen && von ? `${von.slice(5)} ${(bis && bis >= von ? bis : von).slice(5)}` : '';
          const text = packen(e, tage);
          if (text.length > 255) throw new Error('Das sind zu viele Bilder. Bitte ein paar herausnehmen.');
          await this._hass.callService('input_text', 'set_value', { entity_id: 'input_text.lichtvorhang_ev_' + e.id, value: text });
          this._sagen(`${e.name} ist gespeichert.`); zu();
        } catch (f) { this._sagen(f?.message || 'Das Event wurde nicht gespeichert.', true); }
      } }), el('button', { className: 'kn', type: 'button', textContent: 'Abbrechen', onclick: zu })));
      neu.append(form);
      const alt = k || [...this._liste.children].find((x) => x.querySelector('b')?.textContent === e0.name);
      alt.replaceWith(neu); this._bilderLaden(neu);
      neu.scrollIntoView({ block: 'nearest' });
    }
    async _bilderLaden(wo) {
      const b = [...wo.querySelectorAll('img[data-nr]')], fehlt = [...new Set(b.map((x) => x.dataset.nr))].filter((n) => !(n in this._bild));
      for (let i = 0; i < fehlt.length; i += 40) {
        try { for (const [n, x] of Object.entries((await this._ws({ aktion: 'bilder', nrn: fehlt.slice(i, i + 40) })).bilder)) this._bild[n] = 'data:image/png;base64,' + x; } catch { /* ohne Vorschau weiter */ }
      }
      for (const x of b) if (this._bild[x.dataset.nr]) x.src = this._bild[x.dataset.nr];
    }
    async _dienst(d, s, daten) { try { await this._hass.callService(d, s, daten); } catch (e) { this._sagen(e?.message || 'Das hat nicht geklappt.', true); } }
    _sagen(text, schlecht = false) {
      this._meld.textContent = text; this._meld.hidden = false; this._meld.classList.toggle('schlecht', schlecht);
      clearTimeout(this._uhr); this._uhr = setTimeout(() => { this._meld.hidden = true; }, 5000);
    }
  }
  customElements.get('lichtvorhang-events-card') || customElements.define('lichtvorhang-events-card', Karte);
})();
