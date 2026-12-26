// Große Bilder für den Lichtvorhang mit Herz (Lieblingsszenen).
// szenen: [{k: 2-Zeichen-Kürzel, id: Govee-Szene, name, e: Emoji, a, b: Farben}]
// Die Kürzel der Lieblinge stehen hintereinander in input_text.lichtvorhang_lieblinge.
const FAV = 'input_text.lichtvorhang_lieblinge';
const CSS = `
:host{display:block}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:8px}
.k{position:relative}
.b{display:block;width:100%;padding:0;border:1px solid var(--divider-color,#333);border-radius:var(--ha-card-border-radius,12px);overflow:hidden;background:#14161c;color:#fff;font:inherit;cursor:pointer}
.b:active{transform:scale(.97)}
.b:focus-visible,.h:focus-visible{outline:2px solid var(--primary-color)}
.p{height:72px;display:flex;align-items:center;justify-content:center;font-size:40px;line-height:1}
.n{padding:4px 6px;font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.h{position:absolute;top:0;right:0;width:40px;height:40px;border:0;background:none;padding:8px;cursor:pointer}
.h svg{display:block;width:24px;height:24px;fill:rgba(0,0,0,.35);stroke:#fff;stroke-width:2}
.h.an svg{fill:#ff3355;stroke:#fff}
.s{display:block;width:100%;box-sizing:border-box;height:44px;padding:0 14px;margin-bottom:8px;border:1px solid var(--divider-color,#333);border-radius:var(--ha-card-border-radius,12px);background:#14161c;color:#fff;font:inherit;font-size:16px}
.l{color:var(--secondary-text-color);padding:8px 4px}`;
const HERZ = '<svg viewBox="0 0 24 24"><path d="M12 20.5 4.2 12.8a5 5 0 0 1 7.1-7.1l.7.7.7-.7a5 5 0 0 1 7.1 7.1z"/></svg>';
const klein = (t) => t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ß/g, 'ss');
const lies = (h) => { const s = h.states[FAV]; return s && !['unknown', 'unavailable'].includes(s.state) ? s.state.match(/../g) || [] : []; };
class LichtvorhangSzenenCard extends HTMLElement {
  setConfig(c) {
    if (c.suchliste) c = { ...c, szenen: c.suchliste, suche: true };
    if (!Array.isArray(c.szenen)) throw new Error('szenen fehlt');
    this._c = c; this._alt = null;
    if (!this.shadowRoot) this.attachShadow({ mode: 'open' });
    this._baue();
    if (this._hass) this.hass = this._hass;
  }
  set hass(h) {
    this._hass = h;
    const s = h.states[FAV], neu = s ? s.state : '';
    if (neu === this._alt || !this._c) return;
    this._alt = neu; this._zeige();
  }
  _baue() {
    this.shadowRoot.innerHTML = '<style>' + CSS + '</style>';
    this._r = document.createElement('div');
    if (this._c.suche) {
      const i = this._i = document.createElement('input');
      i.className = 's'; i.type = 'search'; i.placeholder = 'Suchen, zum Beispiel Regen';
      i.setAttribute('aria-label', 'Große Bilder suchen');
      i.addEventListener('input', () => this._zeige());
      this.shadowRoot.append(i);
    }
    this.shadowRoot.append(this._r);
  }
  _zeige() {
    if (!this._hass) return;
    const fav = lies(this._hass), r = this._r;
    r.innerHTML = '';
    let liste = this._c.nur_lieblinge ? this._c.szenen.filter((s) => fav.includes(s.k)) : this._c.szenen;
    if (this._c.suche) {
      const w = klein(this._i ? this._i.value : '').split(/\s+/).filter(Boolean);
      if (!w.length) return;
      liste = liste.filter((s) => { const t = klein([s.name, s.id, s.gruppe || ''].join(' ')); return w.every((x) => t.includes(x)); });
    }
    if (!liste.length) {
      const l = document.createElement('div'); l.className = 'l';
      l.textContent = this._c.suche ? 'Nichts gefunden.' : 'Noch keine Lieblinge. Tippe unter „Große Bilder“ bei einem Bild auf das Herz.';
      r.append(l); return;
    }
    const g = document.createElement('div'); g.className = 'g';
    for (const s of liste) {
      const k = document.createElement('div'); k.className = 'k';
      const b = document.createElement('button'); b.className = 'b'; b.title = s.name;
      const p = document.createElement('div'); p.className = 'p'; p.textContent = s.e;
      p.style.background = `radial-gradient(rgba(255,255,255,.22) .7px,transparent .8px) 0 0/4px 4px,linear-gradient(135deg,${s.a},${s.b})`;
      const n = document.createElement('div'); n.className = 'n'; n.textContent = s.name;
      b.append(p, n);
      b.addEventListener('click', () => this._hass.callService('script', 'lichtvorhang_gross', { szene: s.id }));
      const an = fav.includes(s.k), h = document.createElement('button');
      h.className = an ? 'h an' : 'h'; h.innerHTML = HERZ;
      h.setAttribute('aria-pressed', String(an));
      h.setAttribute('aria-label', s.name + (an ? ': Herz entfernen' : ': Herz geben'));
      h.addEventListener('click', () => this._herz(s.k));
      k.append(b, h); g.append(k);
    }
    r.append(g);
  }
  _herz(k) {
    if (!this._hass.states[FAV]) return;
    const f = lies(this._hass), neu = f.includes(k) ? f.filter((x) => x !== k) : [...f, k];
    this._hass.callService('input_text', 'set_value', { entity_id: FAV, value: neu.join('') });
  }
  getCardSize() { return 4; }
  getGridOptions() { return { columns: 'full', rows: 'auto' }; }
}
customElements.get('lichtvorhang-szenen-card') || customElements.define('lichtvorhang-szenen-card', LichtvorhangSzenenCard);
