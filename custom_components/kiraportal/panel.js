// Menüpunkt „KiraPortal“ in Home Assistant: ein- und ausschalten, wer sieht was. Farben und Schrift kommen von Home Assistant.
const el = (tag, werte = {}, ...kinder) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(werte)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k in e) e[k] = v;
    else e.setAttribute(k, v);
  }
  e.append(...kinder.filter((x) => x != null));
  return e;
};
const schalter = (an, titel, onchange, aus = false) =>
  el("input", { type: "checkbox", role: "switch", className: "schalter", checked: an, disabled: aus, "aria-label": titel, onchange });

class KiraPortalPanel extends HTMLElement {
  set hass(h) {
    this._hass = h;
    if (!this._da) {
      this._da = true;
      this._aufbauen();
      this._ruf("lesen");
    }
  }
  // Beim Zurückkommen neu lesen: Inzwischen können Benutzer oder Geräte dazugekommen sein
  connectedCallback() {
    if (this._da) this._ruf("lesen");
    this._sichtbar = () => { if (!document.hidden && this._da) this._ruf("lesen"); };
    document.addEventListener("visibilitychange", this._sichtbar);
  }
  disconnectedCallback() { document.removeEventListener("visibilitychange", this._sichtbar); }
  set narrow(n) { this.toggleAttribute("schmal", !!n); }

  _aufbauen() {
    this.attachShadow({ mode: "open" }).innerHTML = `<style>
      :host { display: block; min-height: 100vh; background: var(--primary-background-color); color: var(--primary-text-color); font-family: var(--ha-font-family-body, Roboto, sans-serif); }
      * { box-sizing: border-box; }
      header { display: flex; align-items: center; gap: 8px; height: var(--header-height, 56px); padding: 0 16px; font-size: 20px; background: var(--app-header-background-color); color: var(--app-header-text-color); border-bottom: var(--app-header-border-bottom, none); }
      header button { display: none; width: 44px; height: 44px; margin-left: -10px; border: 0; background: none; color: inherit; cursor: pointer; }
      :host([schmal]) header button { display: block; }
      main { max-width: 720px; margin: 0 auto; padding: 16px; display: grid; gap: 16px; }
      section { background: var(--ha-card-background, var(--card-background-color)); border: 1px solid var(--ha-card-border-color, var(--divider-color)); border-radius: var(--ha-card-border-radius, 12px); padding: 16px; }
      h2 { font-size: 18px; font-weight: 500; margin: 0 0 8px; }
      p { margin: 4px 0; color: var(--secondary-text-color); line-height: 1.45; }
      .zeile { display: flex; align-items: center; gap: 16px; min-height: 48px; }
      .zeile > :first-child { flex: 1; min-width: 0; overflow-wrap: anywhere; }
      .gruppe { margin: 4px 0 0 4px; padding-left: 14px; border-left: 2px solid var(--divider-color); }
      .gruppe h3 { font-size: 14px; font-weight: 500; margin: 12px 0 0; color: var(--secondary-text-color); }
      .zeile small { display: block; color: var(--secondary-text-color); }
      .person + .person { border-top: 1px solid var(--divider-color); margin-top: 8px; padding-top: 8px; }
      .fehler { color: var(--error-color); }
      .gut { color: var(--success-color); }
      /* Eigene Farben und das Wort dazu: In manchen Designs sind Hauptfarbe und Grau kaum zu unterscheiden */
      .schalter { appearance: none; flex: none; box-sizing: border-box; width: 68px; height: 30px; margin: 0; border: 2px solid #9ca3af; border-radius: 15px; background: #374151; color: #fff; position: relative; cursor: pointer; transition: background .15s, border-color .15s; }
      .schalter::before { content: "Aus"; position: absolute; top: 0; right: 9px; font: 600 13px/26px Roboto, system-ui, sans-serif; }
      .schalter::after { content: ""; position: absolute; top: 3px; left: 3px; width: 20px; height: 20px; border-radius: 50%; background: #d1d5db; transition: transform .15s; }
      .schalter:checked { background: #15803d; border-color: #4ade80; }
      .schalter:checked::before { content: "An"; right: auto; left: 11px; }
      .schalter:checked::after { transform: translateX(38px); background: #fff; }
      .schalter:disabled { opacity: .5; cursor: default; }
      :focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
      label.feld { display: grid; gap: 4px; margin: 12px 0; font-size: 14px; color: var(--secondary-text-color); }
      label.feld input { min-height: 44px; padding: 0 12px; font: inherit; font-size: 16px; color: var(--primary-text-color); background: var(--primary-background-color); border: 1px solid var(--divider-color); border-radius: 8px; width: 100%; }
      .knopf { min-height: 40px; padding: 0 16px; border: 0; border-radius: 20px; background: var(--primary-color); color: var(--text-primary-color, #fff); font: inherit; font-weight: 500; white-space: nowrap; cursor: pointer; }
      .knopf.leicht { background: none; color: var(--primary-color); padding: 0 8px; }
    </style>
    <header><button type="button" aria-label="Menü"><svg viewBox="0 0 24 24" width="24" height="24" fill="currentColor"><path d="M3 6h18v2H3zm0 5h18v2H3zm0 5h18v2H3z"/></svg></button>KiraPortal</header>
    <main></main>`;
    this.shadowRoot.querySelector("header button").onclick = () => this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
    this._main = this.shadowRoot.querySelector("main");
  }

  async _ruf(befehl, daten = {}) {
    let fehler = "";
    try {
      this._d = await this._hass.callWS({ type: "kiraportal/" + befehl, ...daten });
    } catch (e) {
      fehler = "Nicht gespeichert: " + (e.message || e.code || "keine Verbindung");
    }
    this._malen(fehler);
    return !fehler;
  }

  _malen(fehler = "") {
    if (!this._d) {
      this._main.replaceChildren(el("section", {}, el("p", { className: "fehler", textContent: fehler || "Lädt …" })));
      return;
    }
    const oben = this.shadowRoot.activeElement?.getAttribute("aria-label");
    this._main.replaceChildren(...[fehler ? el("section", {}, el("p", { className: "fehler", role: "alert", textContent: fehler })) : null,
      this._portal(), this._seiten(), this._apps(), this._leute(), this._technik()].filter(Boolean));
    if (oben) [...this._main.querySelectorAll("[aria-label]")].find((x) => x.getAttribute("aria-label") === oben)?.focus();
  }

  _portal() {
    const d = this._d, e = d.einst;
    const s = el("section", {}, el("div", { className: "zeile" }, el("h2", { textContent: "Portal" }),
      schalter(e.an, "Portal", (x) => this._ruf("setzen", { neu: { an: x.target.checked } }))));
    if (d.fehler) s.append(el("p", { className: "fehler", textContent: d.fehler }));
    else if (!d.laeuft) s.append(el("p", { textContent: "Ausgeschaltet. Niemand kommt auf die Webseite." }));
    else if (d.https) s.append(el("p", { className: "gut", textContent: `Läuft mit https auf Port ${e.port}.` }));
    else s.append(el("p", { textContent: `Läuft ohne Zertifikat auf Port ${e.port}. So geht es nur zu Hause${e.proxy ? " oder über den eingetragenen Proxy" : ""}. Von außen braucht es https.` }));
    return s;
  }

  // Was hier aus ist, sieht niemand, egal was bei den Benutzern steht
  _seiten() {
    const d = this._d, e = d.einst;
    const worte = { auto: "Autos aus Traccar", wetter: "Orte", familie: "Personen", raeume: "Räume", kalender: "Kalender", listen: "Listen" };
    const s = el("section", {}, el("h2", { textContent: "Seiten" }),
      el("p", { textContent: "Was es im Portal gibt. Danach unten je Benutzer freigeben." }));
    for (const x of d.seiten) {
      s.append(el("div", { className: "zeile" }, el("span", { textContent: x.titel }), schalter(x.an, `Seite ${x.titel}`, (ev) =>
        this._ruf("setzen", { neu: { aktiv: ev.target.checked ? [...e.aktiv, x.id] : e.aktiv.filter((i) => i !== x.id) } }))));
      if (x.an && x.id in d.app_fehler) {
        const f = d.app_fehler[x.id];
        s.append(el("p", { className: f ? "fehler" : "", textContent: f || "Öffnet Grocy im Portal. Wer die Seite sieht, kann dort alles, was sein Grocy-Benutzer darf." }));
      }
      const quellen = d.quellen[x.id];
      if (!x.an || !quellen) continue;
      const wahl = e.quellen[x.id] || [];
      s.append(el("div", { className: "gruppe" }, el("h3", { textContent: `${worte[x.id]} auf dieser Seite` }),
        ...quellen.map((q) => el("div", { className: "zeile" }, el("span", { textContent: q.name }), schalter(wahl.includes(q.id), `${x.titel}: ${q.name}`, (ev) =>
          this._ruf("setzen", { neu: { quellen: { ...e.quellen, [x.id]: ev.target.checked ? [...wahl, q.id] : wahl.filter((i) => i !== q.id) } } })))),
        quellen.length ? null : el("p", { textContent: x.id === "auto"
          ? "Noch keine Autos. Dafür unter Einstellungen → Geräte & Dienste die Integration „Traccar Server“ einrichten." : "Dafür gibt es in Home Assistant noch nichts." })));
    }
    return s;
  }

  _apps() {
    const apps = this._d.einst.apps, setzen = (neu) => this._ruf("setzen", { neu: { apps: neu } });
    const stand = JSON.stringify(apps);
    if (stand === this._appsStand) return this._appsFeld; // halb Eingetipptes stehen lassen
    this._appsStand = stand;
    const titel = el("input", { maxLength: 40, autocomplete: "off" }), url = el("input", { type: "url", spellcheck: false, autocomplete: "off", placeholder: "https://" });
    const s = el("section", {}, el("h2", { textContent: "Eigene Apps" }),
      el("p", { textContent: "Webseiten als Kachel auf der Startseite. Sie öffnen sich in einem neuen Tab und brauchen ihre eigene Adresse aus dem Internet." }),
      ...apps.map((a) => el("div", { className: "zeile" }, el("span", {}, a.titel, el("small", { textContent: a.url })),
        el("button", { type: "button", className: "knopf leicht", textContent: "Löschen", "aria-label": `${a.titel} löschen`, onclick: () => setzen(apps.filter((x) => x.id !== a.id)) }),
        schalter(a.an, `App ${a.titel}`, (ev) => setzen(apps.map((x) => x.id === a.id ? { ...x, an: ev.target.checked } : x))))),
      el("form", { noValidate: true, onsubmit: (ev) => {
        ev.preventDefault();
        setzen([...apps, { id: "app-" + Date.now().toString(36), titel: titel.value.trim(), url: url.value.trim(), an: true }]);
      } }, el("label", { className: "feld" }, "Name", titel), el("label", { className: "feld" }, "Adresse", url),
        el("button", { className: "knopf", textContent: "App hinzufügen" })));
    return (this._appsFeld = s);
  }

  _leute() {
    const d = this._d, s = el("section", {}, el("h2", { textContent: "Benutzer" }),
      el("p", { textContent: "Alle Benutzer und Personen aus Home Assistant. Neue legst du unter Einstellungen → Personen an. Name und Passwort gelten auch im Portal." }));
    const offen = [...d.seiten, ...d.einst.apps].filter((x) => x.an);
    for (const b of d.benutzer) {
      const senden = (neu) => this._ruf("benutzer", { user: b.id, neu: { an: b.an, seiten: b.seiten, geraete: b.geraete, ...neu } });
      const wahl = (feld, x) => el("div", { className: "zeile" }, el("span", { textContent: x.titel || x.name }),
        schalter(b[feld].includes(x.id), `${b.name}: ${x.titel || x.name}`, (ev) =>
          senden({ [feld]: ev.target.checked ? [...b[feld], x.id] : b[feld].filter((i) => i !== x.id) })));
      const p = el("div", { className: "person" }, el("div", { className: "zeile" }, el("b", { textContent: b.name }),
        schalter(b.an && !b.hinweis, `${b.name}: Zugang`, (ev) => senden({ an: ev.target.checked }), !!b.hinweis)));
      if (b.hinweis) p.append(el("p", { textContent: b.hinweis }));
      else if (b.an) {
        const g = el("div", { className: "gruppe" }, el("h3", { textContent: "Seiten" }), ...offen.map((x) => wahl("seiten", x)),
          el("h3", { textContent: "Geräte" }), ...d.geraete.map((x) => wahl("geraete", x)));
        if (!d.geraete.length) g.append(el("p", { textContent: "Noch keine ThinkKira-Geräte in Home Assistant." }));
        if (!offen.some((x) => b.seiten.includes(x.id))) g.append(el("p", { textContent: "Ohne eine Seite kann sich dieser Benutzer nicht anmelden." }));
        if (b.angemeldet) g.append(el("div", { className: "zeile" }, el("span", { textContent: `Angemeldet auf ${b.angemeldet} ${b.angemeldet === 1 ? "Gerät" : "Geräten"}` }),
          el("button", { type: "button", className: "knopf leicht", textContent: "Überall abmelden", onclick: () => this._ruf("abmelden", { user: b.id }) })));
        p.append(g);
      }
      s.append(p);
    }
    return s;
  }

  _technik() {
    const d = this._d, e = d.einst, felder = {};
    // Halb ausgefüllte Felder stehen lassen, wenn nebenan ein Schalter umgelegt wird
    const stand = JSON.stringify([{ ...e, an: 0 }, d.live_fehler]);
    if (stand === this._technikStand) return this._technikFeld;
    this._technikStand = stand;
    const feld = (name, titel, hilfe = "") => {
      felder[name] = el("input", { value: e[name], spellcheck: false, autocomplete: "off", type: name === "port" ? "number" : "text" });
      return el("label", { className: "feld" }, titel, felder[name], hilfe ? el("span", { textContent: hilfe }) : null);
    };
    const form = el("form", { noValidate: true, onsubmit: (ev) => {
      ev.preventDefault();
      const neu = Object.fromEntries(Object.entries(felder).map(([k, f]) => [k, k === "port" ? Number(f.value) : f.value.trim()]));
      this._ruf("setzen", { neu });
    } },
      feld("live", "Adresse der Live-Seite", "Für Positionen unterwegs, zum Beispiel https://devsven.de/ThinkKira/Live?k=…"),
      d.live_fehler ? el("p", { className: "fehler", textContent: d.live_fehler }) : null,
      feld("port", "Port", "Von außen ohne Portnummer erreichbar: 443"), feld("zertifikat", "Zertifikat"), feld("schluessel", "Schlüssel zum Zertifikat"),
      feld("proxy", "Vertrauter Proxy", "Nur ausfüllen, wenn ein Proxy wie Nginx davor steht, zum Beispiel 172.30.33.0/24"),
      el("button", { className: "knopf", textContent: "Speichern" }));
    return (this._technikFeld = el("section", {}, el("h2", { textContent: "Einstellungen" }), form));
  }
}
if (!customElements.get("kiraportal-panel")) customElements.define("kiraportal-panel", KiraPortalPanel);
