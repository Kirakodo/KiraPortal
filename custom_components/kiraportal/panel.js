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

const datum = (s) => new Date(s * 1000).toLocaleDateString("de-DE", { day: "numeric", month: "long", year: "numeric" });
const zeit = (s) => new Date(s * 1000).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
const SEITE = {
  live: ["mdi:map-marker-radius", "Wo die ThinkKira-Geräte sind"],
  geraete: ["mdi:cellphone-link", "Verbunden oder nicht, Akku"],
  grocy: ["mdi:cart", "Vorräte und Einkauf in Grocy"],
  wetter: ["mdi:weather-partly-cloudy", "Jetzt und die nächsten Tage"],
  familie: ["mdi:account-group", "Wer zu Hause ist"],
  raeume: ["mdi:thermometer", "Temperatur und Luftfeuchte"],
  kalender: ["mdi:calendar", "Termine der nächsten 14 Tage"],
  listen: ["mdi:format-list-checks", "Einkauf und Aufgaben"],
  gesundheit: ["mdi:heart-pulse", "Tabletten, Messwerte, Tagebuch"],
  arbeitszeit: ["mdi:briefcase-clock", "Stempeln, Pause, Überstunden, Stundenzettel"],
  vorhang: ["mdi:curtains", "An/aus, Helligkeit und Szenen, mit Vorschau"],
};
// Zeichen für eigene Unterseiten, die Namen kennt auch das Portal
const SYMBOLE = {
  info: ["mdi:information-outline", "Info"], notiz: ["mdi:note-text-outline", "Notiz"], start: ["mdi:home-outline", "Haus"], live: ["mdi:map-marker-outline", "Ort"],
  foto: ["mdi:image-outline", "Foto"], kamera: ["mdi:video-outline", "Kamera"], herz: ["mdi:heart-outline", "Herz"], stern: ["mdi:star-outline", "Stern"],
  auto: ["mdi:car", "Auto"], wetter: ["mdi:weather-cloudy", "Wetter"], familie: ["mdi:account-group-outline", "Familie"], raeume: ["mdi:thermometer", "Temperatur"],
  kalender: ["mdi:calendar-blank-outline", "Kalender"], listen: ["mdi:format-list-checks", "Liste"], grocy: ["mdi:cart-outline", "Einkauf"], app: ["mdi:open-in-new", "Link"],
};
const BAUSTEINE = {
  text: ["mdi:text", "Text"], bild: ["mdi:image-outline", "Bild"], link: ["mdi:link-variant", "Link"],
  werte: ["mdi:gauge", "Werte"], karte: ["mdi:map-outline", "Karte"], kamera: ["mdi:video-outline", "Kamera"],
};
const MEINE = new URL(import.meta.url).searchParams.get("v");
const REITER = { uebersicht: "Übersicht", seiten: "Seiten", eigene: "Eigene Seiten", live: "Live-Seiten", benutzer: "Benutzer", einstellungen: "Einstellungen" };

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
      header span { flex: 1; min-width: 0; }
      .aufrufen { display: flex; align-items: center; gap: 8px; min-height: 40px; padding: 0 16px; border-radius: 20px; background: var(--primary-color); color: var(--text-primary-color, #fff); font-size: 14px; font-weight: 500; text-decoration: none; white-space: nowrap; --mdc-icon-size: 18px; }
      .aufrufen[hidden] { display: none; }
      .kopf { display: flex; align-items: center; gap: 14px; margin-bottom: 8px; }
      .kopf h2 { margin: 0; }
      .kopf ha-icon { flex: none; display: grid; place-items: center; width: 40px; height: 40px; border-radius: 10px; color: #2dd4bf; background: color-mix(in srgb, #2dd4bf 16%, transparent); }
      .nah { display: flex; gap: 8px; }
      .nah input { flex: 1; min-width: 0; }
      summary { min-height: 44px; display: flex; align-items: center; gap: 8px; color: var(--primary-color); font-weight: 500; cursor: pointer; }
      summary::before { content: "›"; font-size: 20px; transition: transform .2s; }
      details[open] > summary::before { transform: rotate(90deg); }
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
      .reiter { display: flex; flex-wrap: wrap; gap: 8px; }
      .reiter button { min-height: 44px; padding: 0 16px; border: 1px solid var(--divider-color); border-radius: 22px; background: var(--ha-card-background, var(--card-background-color)); color: var(--primary-text-color); font: inherit; white-space: nowrap; cursor: pointer; }
      .reiter button[aria-current=page] { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
      .zeile > .wert { flex: 0 1 auto; max-width: 60%; text-align: right; overflow-wrap: anywhere; }
      a { color: var(--primary-color); }
      .adresse { display: flex; align-items: center; gap: 8px; margin: 4px 0 8px; }
      .adresse input { flex: 1; min-width: 0; min-height: 40px; padding: 0 10px; font: 13px ui-monospace, monospace; color: var(--primary-text-color); background: var(--primary-background-color); border: 1px solid var(--divider-color); border-radius: 8px; }
      .knoepfe { display: flex; flex-wrap: wrap; gap: 4px 8px; }
      .pfeil { flex: none; width: 44px; height: 44px; border: 1px solid var(--divider-color); border-radius: 8px; background: none; color: inherit; font-size: 18px; cursor: pointer; }
      .pfeil:disabled { opacity: .35; cursor: default; }
      .fehler { color: var(--error-color); }
      .gut { color: var(--success-color); }
      /* Eigene Farben, weil Hauptfarbe und Grau in manchen Designs kaum zu unterscheiden sind. Haken und Lage zeigen den Zustand auch ohne Farbe */
      .schalter { appearance: none; flex: none; width: 50px; height: 28px; margin: 0; border-radius: 14px; background: #4b5563; box-shadow: inset 0 0 0 1px rgba(255, 255, 255, .14); position: relative; cursor: pointer; transition: background .2s, box-shadow .2s; }
      .schalter::before { content: ""; position: absolute; inset: -8px; } /* größere Fläche für den Finger */
      .schalter::after { content: ""; position: absolute; top: 4px; left: 4px; width: 20px; height: 20px; border-radius: 50%; background: #cbd5e1 center / 14px no-repeat; transition: transform .2s, background-color .2s; }
      .schalter:checked { background: #0f9f8f; box-shadow: 0 0 10px rgba(45, 212, 191, .5); }
      .schalter:checked::after { transform: translateX(22px); background-color: #fff; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%230f766e' stroke-width='3.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M5 12.5l4.500 4.500L19 7.500'/%3E%3C/svg%3E"); }
      .schalter:disabled { opacity: .4; cursor: default; }
      @media (prefers-reduced-motion: reduce) { .schalter, .schalter::after { transition: none; } }
      .seite { display: flex; align-items: center; gap: 14px; min-height: 64px; }
      .seite > span { flex: 1; min-width: 0; }
      .seite small { display: block; color: var(--secondary-text-color); line-height: 1.35; }
      .seite ha-icon { flex: none; display: grid; place-items: center; width: 40px; height: 40px; border-radius: 10px; color: var(--secondary-text-color); background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
      .seite.an ha-icon { color: #2dd4bf; background: color-mix(in srgb, #2dd4bf 16%, transparent); }
      textarea { width: 100%; min-height: 120px; padding: 10px 12px; font: inherit; font-size: 16px; line-height: 1.45; color: var(--primary-text-color); background: var(--primary-background-color); border: 1px solid var(--divider-color); border-radius: 8px; resize: vertical; }
      .symbole { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px; }
      .symbole button { display: grid; place-items: center; width: 44px; height: 44px; border: 1px solid var(--divider-color); border-radius: 10px; background: none; color: inherit; cursor: pointer; }
      .symbole button[aria-pressed=true] { border-color: #2dd4bf; color: #2dd4bf; background: color-mix(in srgb, #2dd4bf 16%, transparent); }
      .wahl { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
      .wahl button { display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 14px; border: 1px solid var(--divider-color); border-radius: 10px; background: none; color: inherit; font: inherit; white-space: nowrap; cursor: pointer; }
      .treffer { display: grid; margin: 4px 0; border: 1px solid var(--divider-color); border-radius: 8px; overflow: hidden; }
      .treffer:empty { display: none; }
      .treffer button { padding: 10px 12px; text-align: left; border: 0; border-bottom: 1px solid var(--divider-color); background: none; color: inherit; font: inherit; cursor: pointer; overflow-wrap: anywhere; }
      .treffer button:last-child { border-bottom: 0; }
      .treffer small { display: block; color: var(--secondary-text-color); }
      .vorschau { display: block; max-width: 100%; max-height: 260px; border-radius: 8px; margin: 8px 0; }
      .vorschau:not([src]) { display: none; }
      :focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
      .feld:not(.nah) { font-size: 14px; color: var(--secondary-text-color); }
      label.feld, div.feld:not(.nah) { display: grid; gap: 4px; margin: 12px 0; font-size: 14px; color: var(--secondary-text-color); }
      .feld input, .feld select { min-height: 44px; padding: 0 12px; font: inherit; font-size: 16px; color: var(--primary-text-color); background: var(--primary-background-color); border: 1px solid var(--divider-color); border-radius: 8px; width: 100%; }
      .knopf { min-height: 40px; padding: 0 16px; border: 0; border-radius: 20px; background: var(--primary-color); color: var(--text-primary-color, #fff); font: inherit; font-weight: 500; white-space: nowrap; cursor: pointer; }
      .knopf.leicht { background: none; color: var(--primary-color); padding: 0 8px; }
    </style>
    <header><button type="button" aria-label="Menü"><svg viewBox="0 0 24 24" width="24" height="24" fill="currentColor"><path d="M3 6h18v2H3zm0 5h18v2H3zm0 5h18v2H3z"/></svg></button><span>KiraPortal</span><a class="aufrufen" target="_blank" rel="noopener" hidden><ha-icon icon="mdi:open-in-new"></ha-icon>Seite aufrufen</a></header>
    <main></main>`;
    this.shadowRoot.querySelector("header button").onclick = () => this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
    this._wo = "uebersicht";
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
    const d = this._d, auf = this.shadowRoot.querySelector(".aufrufen"), e = d.einst;
    auf.hidden = !d.laeuft;
    auf.href = e.adresse ? `https://${e.adresse}/` : `${d.https ? "https" : "http"}://${location.hostname}:${e.port}/`;
    const oben = this.shadowRoot.activeElement?.getAttribute("aria-label");
    this._main.replaceChildren(...[fehler ? el("section", {}, el("p", { className: "fehler", role: "alert", textContent: fehler })) : null,
      this._neues(), this._reiter(), ...this._inhalt()].filter(Boolean));
    if (oben) [...this._main.querySelectorAll("[aria-label]")].find((x) => x.getAttribute("aria-label") === oben)?.focus();
  }

  _reiter() {
    return el("nav", { className: "reiter" }, ...Object.entries(REITER).map(([id, titel]) =>
      el("button", { type: "button", textContent: titel, "aria-label": titel, "aria-current": id === this._wo ? "page" : "false", onclick: () => { this._wo = id; this._malen(); } })));
  }

  /** Nach einem Update ohne Neustart zeigt ein offener Tab noch die alte Oberfläche. */
  _neues() {
    const { version, wartet } = this._d, alt = MEINE && version && MEINE !== version;
    if (!alt && !wartet) return null;
    return el("section", { className: "zeile", role: "status" }, el("p", { style: "margin:0", textContent: alt ? `KiraPortal ${version} ist da. Diese Seite zeigt noch die alte Oberfläche.` : wartet }),
      alt ? el("button", { type: "button", className: "knopf", textContent: "Seite neu laden", onclick: () => location.reload() }) : null);
  }
  _inhalt() {
    return {
      uebersicht: () => [this._portal(), this._stand(), this._anmeldungen()],
      seiten: () => [this._seiten(), this._ordnung(), this._apps(), this._todo()].filter(Boolean),
      eigene: () => this._entwurf ? [this._editorFeld] : [this._unterseiten()],
      live: () => [this._live()],
      benutzer: () => [this._neuerBenutzer(), this._leute(true), this._leute(false)].filter(Boolean),
      einstellungen: () => this._technik(),
    }[this._wo]();
  }

  _stand() {
    const d = this._d, a = d.einst.adresse, z = d.zertifikat, tage = z.bis ? Math.floor((z.bis - d.jetzt) / 86400) : 0;
    const zeile = (titel, wert, art = "") => el("div", { className: "zeile" }, el("span", { textContent: titel }), el("span", { className: "wert " + art }, wert));
    const an = d.benutzer.filter((b) => b.an && !b.hinweis && !b.zu).length, geraete = d.benutzer.reduce((n, b) => n + b.angemeldet, 0);
    return el("section", {}, el("h2", { textContent: "Zustand" }),
      zeile("Adresse", a ? el("a", { href: `https://${a}`, target: "_blank", rel: "noopener", textContent: a }) : "Unter Einstellungen eintragen"),
      a && d.ziel ? zeile("Eintrag im Internet", d.ziel === "ja" ? "Zeigt auf dieses Gerät" : "Zeigt nicht auf dieses Gerät", d.ziel === "ja" ? "gut" : "fehler") : null,
      zeile("Zertifikat", z.bis ? (tage < 0 ? "Abgelaufen" : `Gültig bis ${datum(z.bis)}`) : "Keins", z.bis && tage >= 14 ? "gut" : "fehler"),
      z.namen?.length ? zeile("Zertifikat gilt für", z.namen.join(", ")) : null,
      d.dyndns.zeit ? zeile(`DynDNS für ${d.dyndns.domain}`, d.dyndns.fehler || `Gemeldet am ${zeit(d.dyndns.zeit)}`, d.dyndns.fehler ? "fehler" : "gut") : null,
      zeile("Benutzer mit Zugang", String(an)), zeile("Angemeldete Geräte", String(geraete)));
  }

  _anmeldungen() {
    const p = this._d.protokoll;
    return el("section", {}, el("h2", { textContent: "Letzte Anmeldungen" }),
      ...(p.length ? p.slice(0, 15).map((x) => el("div", { className: "zeile" },
        el("span", {}, x.name, el("small", { textContent: [zeit(x.zeit), x.womit, x.ip].filter(Boolean).join(" · ") })),
        el("span", { className: "wert " + (x.fehler ? "fehler" : "gut"), textContent: x.fehler || "Angemeldet" }))) : [el("p", { textContent: "Noch keine Anmeldung seit Version 0.5.0." })]));
  }

  _ordnung() {
    const o = this._d.ordnung, ids = o.map((x) => x.id);
    const tauschen = (i, j) => { const neu = [...ids]; [neu[i], neu[j]] = [neu[j], neu[i]]; this._ruf("setzen", { neu: { reihenfolge: neu } }); };
    return el("section", {}, el("h2", { textContent: "Reihenfolge" }), el("p", { textContent: "So stehen die Kacheln und das Menü im Portal." }),
      ...o.map((x, i) => el("div", { className: "zeile" }, el("span", { textContent: x.titel }),
        el("button", { type: "button", className: "pfeil", textContent: "↑", "aria-label": `${x.titel} nach oben`, disabled: !i, onclick: () => tauschen(i, i - 1) }),
        el("button", { type: "button", className: "pfeil", textContent: "↓", "aria-label": `${x.titel} nach unten`, disabled: i === o.length - 1, onclick: () => tauschen(i, i + 1) }))));
  }

  _live() {
    const d = this._d, ruf = (aktion, x = {}) => this._ruf("live_seite", { aktion, ...x });
    const titel = this._liveTitel ||= el("input", { maxLength: 40, autocomplete: "off", placeholder: "Zum Beispiel Wanderung" });
    const s = el("section", {}, el("h2", { textContent: "Neue Live-Seite" }),
      el("p", { textContent: "Eine eigene Karte für ThinkKira-Geräte. Jede Seite hat einen Link, den du im Gerät einträgst. Damit schickt es seine Position. Danach unter „Benutzer“ freigeben." }),
      el("form", { noValidate: true, onsubmit: async (ev) => {
        ev.preventDefault();
        if (titel.value.trim() && await ruf("neu", { titel: titel.value.trim() })) titel.value = "";
      } }, el("label", { className: "feld" }, "Name", titel), el("button", { className: "knopf", textContent: "Live-Seite erstellen" })));
    const adresse = (name, hilfe, url) => {
      const f = el("input", { value: url, readOnly: true, "aria-label": name, onfocus: () => f.select() });
      const k = el("button", { type: "button", className: "knopf leicht", textContent: "Kopieren", onclick: async () => {
        // Ohne https gibt es keine Zwischenablage, dann hilft der alte Weg über die Markierung
        try { await navigator.clipboard.writeText(url); } catch { f.focus(); f.select(); document.execCommand("copy"); }
        k.textContent = "Kopiert";
      } });
      return [el("h3", { textContent: name }), el("p", { textContent: hilfe }), el("div", { className: "adresse" }, f, k)];
    };
    return el("div", { style: "display:grid;gap:16px" }, s, ...d.live_seiten.map((x) => {
      const sicher = (text, aktion) => this._sicher(text, () => ruf(aktion, { seite: x.id }));
      const a = x.adressen;
      const neuerLink = (this._linkName ||= {})[x.id] ||= el("input", { maxLength: 40, autocomplete: "off", placeholder: "Name des Geräts", "aria-label": `${x.titel}: Name für einen weiteren Link` });
      return el("section", {}, el("div", { className: "zeile" }, el("h2", { textContent: x.titel }), schalter(x.an, `Live-Seite ${x.titel}`, (ev) => ruf("aendern", { seite: x.id, an: ev.target.checked }))),
        !x.an ? el("p", { textContent: "Ausgeschaltet. Meldungen der Geräte werden abgelehnt." }) : el("div", { className: "gruppe" },
          ...(a.cloud ? adresse("Link für Geräte", "Geht aus jedem Netz, über die Cloud von Home Assistant.", a.cloud) : []),
          ...(a.portal ? adresse(a.cloud ? "Link ohne Cloud" : "Link für Geräte", "Führt direkt zum Portal. Hat dein Anschluss nur IPv6, braucht das Gerät auch IPv6.", a.portal) : []),
          a.cloud || a.portal ? el("p", { textContent: "Im Konfigurator des Geräts unter GPS → Live-Standort eintragen. Wer den Link kennt, kann Positionen senden und lesen." })
            : el("p", { className: "fehler", textContent: "Trage zuerst unter „Einstellungen“ die Adresse des Portals ein." }),
          ...x.links.flatMap((l) => [...adresse(l.name, l.adressen.cloud ? "Weiterer Link, geht aus jedem Netz." : "Weiterer Link, führt direkt zum Portal.", l.adressen.cloud || l.adressen.portal),
            el("div", {}, this._sicher("Link löschen", () => ruf("link_loeschen", { seite: x.id, link: l.id })))]),
          a.cloud || a.portal ? el("form", { className: "feld", noValidate: true, onsubmit: async (ev) => {
            ev.preventDefault();
            if (neuerLink.value.trim() && await ruf("link_neu", { seite: x.id, titel: neuerLink.value.trim() })) neuerLink.value = "";
          } }, "Weiterer Link, zum Beispiel für jedes Gerät einen", el("div", { className: "adresse" }, neuerLink, el("button", { className: "knopf leicht", textContent: "Link erstellen" }))) : null,
          el("h3", { textContent: "Geräte" }), ...(x.geraete.length ? x.geraete.map((g) => el("div", { className: "zeile" }, el("span", {}, g.name, el("small", { textContent: g.id })),
            el("span", { className: "wert", textContent: `${zeit(g.zeit)}${g.ort ? "" : ", ohne Position"}` }))) : [el("p", { textContent: "Noch hat sich kein Gerät gemeldet." })])),
        el("div", { className: "knoepfe" }, x.an ? sicher("Neuer Hauptlink", "schluessel") : null, sicher("Positionen leeren", "leeren"), sicher("Seite löschen", "loeschen")));
    }));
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
    const worte = { wetter: "Orte", familie: "Personen", raeume: "Räume", kalender: "Kalender", listen: "Listen" };
    const s = el("section", {}, el("h2", { textContent: "Seiten" }),
      el("p", { textContent: "Was es im Portal gibt. Danach unter „Benutzer“ freigeben." }));
    for (const x of d.seiten) {
      const [bild, text] = SEITE[x.id] || ["mdi:web", ""];
      s.append(el("div", { className: "seite" + (x.an ? " an" : "") }, el("ha-icon", { icon: bild }), el("span", {}, x.titel, el("small", { textContent: text })), schalter(x.an, `Seite ${x.titel}`, (ev) =>
        this._ruf("setzen", { neu: { aktiv: ev.target.checked ? [...e.aktiv, x.id] : e.aktiv.filter((i) => i !== x.id) } }))));
      if (x.an && x.id in d.app_fehler) {
        const f = d.app_fehler[x.id];
        s.append(el("p", { className: f ? "fehler" : "", textContent: f || "Öffnet Grocy im Portal. Wer die Seite sieht, kann dort alles, was sein Grocy-Benutzer darf." }));
      }
      if (x.an && x.id === "vorhang") s.append(el("p", { textContent: "Wer die Seite sieht, kann den Lichtvorhang auch schalten. Die Szenen kommen aus dem Dashboard „licht-vorhang“." }));
      if (x.an && x.id === "gesundheit") s.append(el("p", { textContent: "Kommt aus Gesundheit+. Jeder sieht und ändert nur die Person, die dort mit seinem Benutzer verknüpft ist." }));
      if (x.an && x.id === "arbeitszeit") s.append(el("p", { textContent: "Jeder stempelt für sich und sieht nur die eigenen Zeiten, auch Verwalter." }));
      const quellen = d.quellen[x.id];
      if (!x.an || !quellen) continue;
      const wahl = e.quellen[x.id] || [];
      s.append(el("div", { className: "gruppe" }, el("h3", { textContent: `${worte[x.id]} auf dieser Seite` }),
        ...quellen.map((q) => el("div", { className: "zeile" }, el("span", { textContent: q.name }), schalter(wahl.includes(q.id), `${x.titel}: ${q.name}`, (ev) =>
          this._ruf("setzen", { neu: { quellen: { ...e.quellen, [x.id]: ev.target.checked ? [...wahl, q.id] : wahl.filter((i) => i !== q.id) } } })))),
        quellen.length ? null : el("p", { textContent: "Dafür gibt es in Home Assistant noch nichts." })));
    }
    return s;
  }

  /** Betrifft die To-do-Seite von Home Assistant, nicht das Portal. Ausgeblendet heißt nur: dort nicht zu sehen. */
  _todo() {
    const h = this._hass, listen = Object.keys(h.states).filter((i) => i.startsWith("todo.") && h.entities[i])
      .map((i) => ({ i, name: h.states[i].attributes.friendly_name || i, google: h.entities[i].platform === "google_tasks" })).sort((a, b) => a.name.localeCompare(b.name, "de"));
    if (!listen.length) return null;
    const stellen = async (ev, i) => {
      try {
        await h.callWS({ type: "config/entity_registry/update", entity_id: i, hidden_by: ev.target.checked ? null : "user" });
      } catch (e) {
        ev.target.checked = !ev.target.checked;
        this._malen("Nicht gespeichert: " + (e.message || e.code || "keine Verbindung"));
      }
    };
    return el("section", {}, el("h2", { textContent: "To-do-Seite in Home Assistant" }),
      el("p", { textContent: "Welche Listen dort zu sehen sind. Ausgeblendete Listen laufen weiter, auch der Abgleich mit Grocy, Jarvis und die Seiten im Portal." }),
      ...listen.map((x) => el("div", { className: "zeile" },
        el("span", {}, x.name, el("small", { textContent: x.google ? "Google Tasks" : x.i === "todo.einkaufsliste" ? "Grocy" : "" })),
        schalter(!h.entities[x.i].hidden, `To-do-Liste ${x.name}`, (ev) => stellen(ev, x.i)))));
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

  _unterseiten() {
    const d = this._d;
    const s = el("section", {}, el("h2", { textContent: "Eigene Seiten" }),
      el("p", { textContent: "Baue dir Seiten aus Texten, Bildern, Links, Werten, Karten und Kameras. Danach unter „Benutzer“ freigeben." }));
    for (const x of d.unterseiten) s.append(el("div", { className: "seite" + (x.an ? " an" : "") }, el("ha-icon", { icon: SYMBOLE[x.bild][0] }),
      el("span", {}, x.titel, el("small", { textContent: x.bausteine.length === 1 ? "1 Baustein" : `${x.bausteine.length} Bausteine` })),
      el("button", { type: "button", className: "knopf leicht", textContent: "Bearbeiten", "aria-label": `${x.titel} bearbeiten`, onclick: () => this._bearbeiten(x) }),
      schalter(x.an, `Seite ${x.titel}`, (ev) => this._ruf("unterseite", { aktion: "schalten", seite: x.id, an: ev.target.checked }))));
    s.append(el("div", { style: "margin-top:12px" }, el("button", { type: "button", className: "knopf", textContent: "Neue Seite", onclick: () => this._bearbeiten({ titel: "", bild: "info", bausteine: [] }) })));
    return s;
  }

  // Bearbeitet wird eine Kopie. Erst „Speichern“ ändert etwas im Portal
  _bearbeiten(x) {
    this._entwurf = x && structuredClone(x);
    if (x) this._editor();
    this._malen();
  }

  _editor() {
    const x = this._entwurf, b = x.bausteine, neu = () => { this._editor(); this._malen(); };
    const feld = (name, e, hilfe) => el("label", { className: "feld" }, name, e, hilfe ? el("span", { textContent: hilfe }) : null);
    const ein = (o, k, mehr = {}) => el("input", { value: o[k] || "", autocomplete: "off", ...mehr, oninput: (ev) => { o[k] = ev.target.value; } });
    const name = (id) => this._hass.states[id]?.attributes.friendly_name || id;
    // Entitäten über den Namen suchen, statt ihre Kennung zu tippen
    const suche = (bereiche, da, dazu) => {
      const treffer = el("div", { className: "treffer" });
      const f = el("input", { type: "search", autocomplete: "off", placeholder: "Namen eintippen", oninput: () => {
        const w = f.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
        treffer.replaceChildren(...(w.length ? Object.keys(this._hass.states).filter((i) => (!bereiche || bereiche.includes(i.split(".")[0])) && !da.includes(i)
          && w.every((t) => (name(i) + " " + i).toLowerCase().includes(t))).slice(0, 12) : []).map((i) =>
          el("button", { type: "button", onclick: () => { dazu(i); neu(); } }, name(i), el("small", { textContent: i }))));
      } });
      return el("div", {}, feld("Hinzufügen", f), treffer);
    };
    const gewaehlt = (liste, weg) => liste.map((i) => el("div", { className: "zeile" }, el("span", {}, name(i), el("small", { textContent: i })),
      el("button", { type: "button", className: "knopf leicht", textContent: "Entfernen", "aria-label": `${name(i)} entfernen`, onclick: () => { weg(i); neu(); } })));
    const inhalt = {
      text: (y) => [feld("Text", el("textarea", { value: y.text || "", maxLength: 5000, oninput: (ev) => { y.text = ev.target.value; } }))],
      bild: (y) => {
        const bild = el("img", { className: "vorschau", alt: "Vorschau" }), hinweis = el("p", { className: "fehler", hidden: true });
        if (y.bild) this._hass.callWS({ type: "kiraportal/bild_lesen", bild: y.bild }).then((a) => { if (a.daten) bild.src = "data:image/jpeg;base64," + a.daten; }).catch(() => {});
        return [bild, hinweis, feld(y.bild ? "Anderes Bild wählen" : "Bild wählen", el("input", { type: "file", accept: "image/*", style: "padding:10px 12px", onchange: async (ev) => {
          const datei = ev.target.files[0];
          if (!datei) return;
          hinweis.hidden = true;
          try {
            const daten = await this._verkleinern(datei);
            y.bild = (await this._hass.callWS({ type: "kiraportal/bild", daten })).bild;
            bild.src = "data:image/jpeg;base64," + daten;
          } catch (e) { hinweis.textContent = e.message || "Das Bild lässt sich nicht öffnen."; hinweis.hidden = false; }
        } }), "Es wird verkleinert. Ort und Kameradaten werden dabei entfernt.")];
      },
      link: (y) => [feld("Adresse", ein(y, "url", { spellcheck: false, autocapitalize: "none", placeholder: "https://" }), "Oder tel:+49… zum Anrufen, mailto:… für eine E-Mail")],
      werte: (y) => [...gewaehlt(y.werte ||= [], (i) => { y.werte = y.werte.filter((w) => w !== i); }), suche(null, y.werte, (i) => y.werte.push(i))],
      karte: (y) => [...gewaehlt(y.orte ||= [], (i) => { y.orte = y.orte.filter((w) => w !== i); }), suche(["person", "device_tracker", "zone"], y.orte, (i) => y.orte.push(i))],
      kamera: (y) => [...(y.kamera ? gewaehlt([y.kamera], () => { y.kamera = ""; }) : [suche(["camera"], [], (i) => { y.kamera = i; })]),
        el("p", { textContent: "Zeigt alle 30 Sekunden ein neues Bild. Jeder mit dieser Seite kann es sehen." })],
    };
    const tauschen = (i, j) => { [b[i], b[j]] = [b[j], b[i]]; neu(); };
    const karten = b.map((y, i) => {
      const [bild, art] = BAUSTEINE[y.art], nr = `${art} ${i + 1}`;
      return el("section", {}, el("div", { className: "zeile" }, el("div", { className: "kopf", style: "margin:0" }, el("ha-icon", { icon: bild }), el("h2", { textContent: art })),
        el("button", { type: "button", className: "pfeil", textContent: "↑", "aria-label": `${nr} nach oben`, disabled: !i, onclick: () => tauschen(i, i - 1) }),
        el("button", { type: "button", className: "pfeil", textContent: "↓", "aria-label": `${nr} nach unten`, disabled: i === b.length - 1, onclick: () => tauschen(i, i + 1) }),
        el("button", { type: "button", className: "pfeil", textContent: "✕", "aria-label": `${nr} entfernen`, onclick: () => { b.splice(i, 1); neu(); } })),
      feld(y.art === "link" ? "Beschriftung" : "Überschrift", ein(y, "titel", { maxLength: 80, placeholder: y.art === "link" ? "" : "Kann leer bleiben" })), ...inhalt[y.art](y));
    });
    const meldung = el("p", { className: "fehler", role: "alert", hidden: true });
    const speichern = async () => {
      const fehlt = { text: (y) => !y.text?.trim(), bild: (y) => !y.bild, link: (y) => !y.url?.trim(), werte: (y) => !y.werte?.length, karte: (y) => !y.orte?.length, kamera: (y) => !y.kamera };
      const i = b.findIndex((y) => fehlt[y.art](y)), link = b.find((y) => y.art === "link" && !/^(https:\/\/|tel:|mailto:)/.test(y.url?.trim() || ""));
      meldung.textContent = !x.titel.trim() ? "Gib der Seite einen Namen." : i >= 0 ? `Baustein ${i + 1} (${BAUSTEINE[b[i].art][1]}) ist noch leer.`
        : link ? "Die Adresse beim Link muss mit https://, tel: oder mailto: beginnen." : "";
      meldung.hidden = !meldung.textContent;
      if (!meldung.hidden) return;
      if (await this._ruf("unterseite", { aktion: "speichern", ...(x.id ? { seite: x.id } : {}), titel: x.titel.trim(), bild: x.bild, bausteine: b })) this._bearbeiten(null);
    };
    this._editorFeld = el("div", { style: "display:grid;gap:16px" },
      el("section", {}, el("h2", { textContent: x.id ? "Seite bearbeiten" : "Neue Seite" }), feld("Name", ein(x, "titel", { maxLength: 40, placeholder: "Zum Beispiel Notfall-Nummern" })),
        el("div", { className: "feld" }, "Symbol", el("div", { className: "symbole" }, ...Object.entries(SYMBOLE).map(([k, [icon, titel]]) =>
          el("button", { type: "button", title: titel, "aria-label": `Symbol ${titel}`, "aria-pressed": String(x.bild === k), onclick: () => { x.bild = k; neu(); } }, el("ha-icon", { icon })))))),
      ...karten,
      el("section", {}, el("h2", { textContent: "Baustein hinzufügen" }), el("div", { className: "wahl" }, ...Object.entries(BAUSTEINE).map(([art, [icon, titel]]) =>
        el("button", { type: "button", "aria-label": `${titel} hinzufügen`, onclick: () => { b.push({ art, titel: "" }); neu(); } }, el("ha-icon", { icon }), titel)))),
      el("section", {}, meldung, el("div", { className: "knoepfe" }, el("button", { type: "button", className: "knopf", textContent: "Speichern", onclick: speichern }),
        el("button", { type: "button", className: "knopf leicht", textContent: "Abbrechen", onclick: () => this._bearbeiten(null) }),
        x.id ? this._sicher("Seite löschen", async () => { if (await this._ruf("unterseite", { aktion: "loeschen", seite: x.id })) this._bearbeiten(null); }) : null)));
  }

  // Bilder vom Handy sind groß und enthalten oft den Aufnahmeort. Neu gezeichnet bleibt nur das Bild selbst
  async _verkleinern(datei) {
    const roh = await createImageBitmap(datei).catch(() => { throw new Error("Das Bild lässt sich nicht öffnen. Nimm ein JPEG oder PNG."); });
    const f = Math.min(1, 1600 / Math.max(roh.width, roh.height)), c = el("canvas", { width: Math.round(roh.width * f), height: Math.round(roh.height * f) }), g = c.getContext("2d");
    g.fillStyle = "#131a24";
    g.fillRect(0, 0, c.width, c.height);
    g.drawImage(roh, 0, 0, c.width, c.height);
    return c.toDataURL("image/jpeg", 0.82).split(",")[1];
  }

  // Zweimal drücken statt eines Fensters, damit nichts aus Versehen weg ist
  _sicher(text, tun) {
    const k = el("button", { type: "button", className: "knopf leicht", textContent: text, onclick: () => {
      if (k.dataset.sicher) return tun();
      k.dataset.sicher = "1"; k.textContent = "Wirklich? Nochmal drücken"; k.classList.add("fehler");
    } });
    return k;
  }

  // Passwortfeld zum Vergeben: lesbar, weil es hier jemand für einen anderen einträgt
  _passwortfeld(titel) {
    const f = el("input", { maxLength: 72, autocomplete: "off", autocapitalize: "none", spellcheck: false, placeholder: "Mindestens 8 Zeichen", "aria-label": titel });
    // Ohne Zeichen, die sich leicht verwechseln lassen
    const abc = "abcdefghjkmnpqrstuvwxyz23456789";
    const vorschlag = el("button", { type: "button", className: "knopf leicht", textContent: "Vorschlagen", onclick: () => {
      const w = [];
      while (w.length < 12) { const z = crypto.getRandomValues(new Uint8Array(1))[0]; if (z < 248) w.push(abc[z % 31]); }
      f.value = [w.slice(0, 4), w.slice(4, 8), w.slice(8)].map((t) => t.join("")).join("-");
    } });
    return [f, el("div", { className: "feld nah" }, f, vorschlag)];
  }

  _neuerBenutzer() {
    if (this._neu) return this._neu; // halb Eingetipptes stehen lassen
    const name = el("input", { maxLength: 40, autocomplete: "off", spellcheck: false, placeholder: "Zum Beispiel Oma" }), [pw, zeile] = this._passwortfeld("Passwort");
    return (this._neu = el("section", {}, el("h2", { textContent: "Neuer Benutzer nur fürs Portal" }),
      el("p", { textContent: "Er kommt nur auf diese Webseite und nicht in Home Assistant." }),
      el("form", { noValidate: true, onsubmit: async (ev) => {
        ev.preventDefault();
        if (await this._ruf("konto", { aktion: "neu", name: name.value.trim(), passwort: pw.value })) name.value = pw.value = "";
      } }, el("label", { className: "feld" }, "Name", name), el("div", { className: "feld" }, "Passwort", zeile),
        el("p", { textContent: "Schreib dir das Passwort auf. Später lässt es sich nicht mehr anzeigen, nur neu vergeben." }),
        el("button", { className: "knopf", textContent: "Benutzer anlegen" }))));
  }

  // Ändern und Löschen gibt es nur bei eigenen Benutzern, die anderen verwaltet Home Assistant
  _konto(b) {
    const alt = (this._konten ||= {})[b.id];
    if (alt?.name === b.name) return alt.feld;
    const name = el("input", { value: b.name, maxLength: 40, autocomplete: "off", spellcheck: false, "aria-label": `${b.name}: Name` }), [pw, zeile] = this._passwortfeld(`${b.name}: Neues Passwort`);
    const feld = el("details", {}, el("summary", { textContent: "Name, Passwort, Löschen" }), el("form", { noValidate: true, onsubmit: async (ev) => {
      ev.preventDefault();
      const neu = { ...(name.value.trim() !== b.name ? { name: name.value.trim() } : {}), ...(pw.value ? { passwort: pw.value } : {}) };
      if (Object.keys(neu).length && await this._ruf("konto", { aktion: "aendern", user: b.id, ...neu })) { pw.value = ""; feld.open = false; }
    } }, el("label", { className: "feld" }, "Name", name), el("div", { className: "feld" }, "Neues Passwort", zeile),
      el("p", { textContent: "Leer lassen, wenn es bleiben soll. Mit einem neuen Passwort muss er sich überall neu anmelden." }),
      el("div", { className: "knoepfe" }, el("button", { className: "knopf", textContent: "Speichern" }),
        this._sicher("Benutzer löschen", () => this._ruf("konto", { aktion: "loeschen", user: b.id })))));
    this._konten[b.id] = { name: b.name, feld };
    return feld;
  }

  _leute(eigen) {
    const d = this._d, offen = d.ordnung, da = new Set(d.benutzer.map((b) => b.id)), liste = d.benutzer.filter((b) => b.eigen === eigen && !(b.zu && da.has(b.zu))); // Zusammengefasste stehen bei ihrem Login
    if (eigen && !liste.length) return null;
    const s = el("section", {}, el("h2", { textContent: eigen ? "Nur fürs Portal" : "Aus Home Assistant" }),
      el("p", { textContent: eigen ? "Schalter aus: Der Benutzer ist gesperrt, bleibt aber gespeichert." : "Alle, die sich in Home Assistant anmelden dürfen. Neue legst du unter Einstellungen → Personen an. Name und Passwort gelten auch im Portal." }));
    // Wer sich nicht anmelden darf, steht nur auf Wunsch in der Liste
    // oder wer von Hand ausgeblendet ist. Wer Zugang zum Portal hat, bleibt immer sichtbar
    const versteckt = d.einst.ausgeblendet, istWeg = (b) => (!!b.hinweis && !b.zu) || (!b.an && versteckt.includes(b.id)), weg = liste.filter(istWeg);
    for (const b of this._alleZeigen ? liste : liste.filter((b) => !istWeg(b))) {
      const senden = (neu) => this._ruf("benutzer", { user: b.id, neu: { an: b.an, seiten: b.seiten, geraete: b.geraete, ...neu } });
      const wahl = (feld, x) => el("div", { className: "zeile" }, el("span", { textContent: x.titel || x.name }),
        schalter(b[feld].includes(x.id), `${b.name}: ${x.titel || x.name}`, (ev) =>
          senden({ [feld]: ev.target.checked ? [...b[feld], x.id] : b[feld].filter((i) => i !== x.id) })));
      const p = el("div", { className: "person" }, el("div", { className: "zeile" }, el("span", {}, el("b", { textContent: b.name }),
        b.login ? el("small", { textContent: `Benutzername: ${b.login}${b.alias.length ? ` · Alias: ${b.alias.join(", ")}` : ""}` }) : null),
        schalter(b.an && !b.hinweis, `${b.name}: Zugang`, (ev) => senden({ an: ev.target.checked }), !!b.hinweis)));
      for (const x of d.benutzer.filter((x) => x.zu && x.zu === b.id)) p.append(el("div", { className: "zeile" }, el("span", {}, `Zusammengefasst mit ${x.name}`, el("small", { textContent: `Der Name „${x.login}“ geht auch, mit dem Passwort von ${b.name}` })),
        el("button", { type: "button", className: "knopf leicht", textContent: "Trennen", "aria-label": `${b.name} und ${x.name} trennen`, onclick: () => this._ruf("zusammenfassen", { user: x.id, zu: "" }) })));
      if (b.zu) p.append(el("p", { textContent: "War mit einem Benutzer zusammengefasst, den es nicht mehr gibt." }), el("button", { type: "button", className: "knopf leicht", textContent: "Trennen", onclick: () => this._ruf("zusammenfassen", { user: b.id, zu: "" }) }));
      else if (b.hinweis) p.append(el("p", { textContent: b.hinweis }));
      else if (!b.an) {
        const da = versteckt.includes(b.id);
        p.append(el("button", { type: "button", className: "knopf leicht", textContent: da ? "Einblenden" : "Ausblenden", "aria-label": `${b.name} ${da ? "einblenden" : "ausblenden"}`,
          onclick: () => this._ruf("setzen", { neu: { ausgeblendet: da ? versteckt.filter((i) => i !== b.id) : [...versteckt, b.id] } }) }));
      }
      else if (b.an) {
        const alias = el("input", { value: b.alias.join(", "), autocomplete: "off", spellcheck: false, placeholder: "Zum Beispiel Mama, Oma", "aria-label": `${b.name}: Aliasnamen`,
          onchange: () => senden({ alias: alias.value.split(",").map((a) => a.trim()).filter(Boolean) }) });
        const g = el("div", { className: "gruppe" });
        if (!offen.some((x) => b.seiten.includes(x.id))) g.append(el("p", { className: "fehler", textContent: "Schalte mindestens eine Seite ein, sonst geht die Anmeldung nicht." }));
        g.append(el("h3", { textContent: "Seiten" }), ...offen.map((x) => wahl("seiten", x)),
          el("h3", { textContent: "Geräte" }), ...d.geraete.map((x) => wahl("geraete", x)));
        if (!d.geraete.length) g.append(el("p", { textContent: "Noch keine ThinkKira-Geräte in Home Assistant." }));
        g.append(el("label", { className: "feld" }, "Aliasnamen", alias, el("span", { textContent: "Damit geht die Anmeldung auch, mit demselben Passwort. Mehrere mit Komma trennen." })));
        g.append(...this._zusammen(b));
        if (b.angemeldet) g.append(el("div", { className: "zeile" }, el("span", { textContent: `Angemeldet auf ${b.angemeldet} ${b.angemeldet === 1 ? "Gerät" : "Geräten"}` }),
          el("button", { type: "button", className: "knopf leicht", textContent: "Überall abmelden", onclick: () => this._ruf("abmelden", { user: b.id }) })));
        p.append(g);
      }
      if (eigen) p.append(this._konto(b));
      s.append(p);
    }
    if (weg.length) s.append(el("button", { type: "button", className: "knopf leicht", textContent: this._alleZeigen ? "Weniger anzeigen" : `Ausgeblendete anzeigen (${weg.length})`,
      onclick: () => { this._alleZeigen = !this._alleZeigen; this._malen(); } }));
    return s;
  }

  // Zwei Benutzer, ein Login: Wer hier dazukommt, verliert im Portal sein eigenes Passwort
  _zusammen(b) {
    const d = this._d, mit = d.benutzer.filter((x) => x.id && x.id !== b.id && !x.zu && !x.hinweis && !d.benutzer.some((y) => y.zu === x.id));
    if (!mit.length) return [];
    const wahl = el("select", { "aria-label": `${b.name}: zusammenfassen mit` }, el("option", { value: "", textContent: "Benutzer auswählen" }), ...mit.map((x) => el("option", { value: x.id, textContent: x.login && x.login !== x.name ? `${x.name} (${x.login})` : x.name })));
    const text = el("p", { hidden: true }), feld = el("div", { hidden: true });
    wahl.onchange = () => {
      const x = mit.find((y) => y.id === wahl.value);
      text.hidden = feld.hidden = !x;
      if (!x) return;
      text.textContent = `Danach gibt es im Portal nur noch den Login von ${b.name}. Der Name „${x.login}“ geht weiter, aber mit dem Passwort von ${b.name}. ${b.name} sieht dann auch alles, was ${x.name} sehen darf. In Home Assistant ändert sich nichts.`;
      feld.replaceChildren(this._sicher(`Mit ${x.name} zusammenfassen`, () => this._ruf("zusammenfassen", { user: x.id, zu: b.id })));
    };
    return [el("label", { className: "feld" }, "Mit einem anderen Benutzer zusammenfassen", wahl), text, feld];
  }

  // Jede Karte speichert nur ihre eigenen Felder. Halb Ausgefülltes bleibt stehen, wenn sich nebenan etwas ändert
  _karte(id, bild, titel, text, felder, fehler = "") {
    const e = this._d.einst, stand = JSON.stringify([Object.keys(felder).map((k) => e[k]), fehler]), alt = (this._karten ||= {})[id];
    if (alt?.stand === stand) return alt.karte;
    const ein = {};
    const knopf = el("button", { className: "knopf", textContent: "Speichern", "aria-label": `${titel} speichern` });
    const karte = el("section", {}, el("div", { className: "kopf" }, el("ha-icon", { icon: bild }), el("div", {}, el("h2", { textContent: titel }), el("p", { textContent: text }))),
      el("form", { noValidate: true, onsubmit: async (ev) => {
        ev.preventDefault();
        const neu = Object.fromEntries(Object.entries(ein).map(([k, f]) => [k, k === "port" ? Number(f.value) : f.value.trim()]));
        if (!await this._ruf("setzen", { neu })) return;
        const k = this._karten[id].knopf;
        k.textContent = "Gespeichert";
        setTimeout(() => { k.textContent = "Speichern"; }, 2500);
      } }, ...Object.entries(felder).map(([k, [name, hilfe, platz = ""]]) => {
        ein[k] = el("input", { value: e[k], placeholder: platz, spellcheck: false, autocomplete: "off", autocapitalize: "none", type: k === "port" ? "number" : "text" });
        return el("label", { className: "feld" }, name, ein[k], hilfe ? el("span", { textContent: hilfe }) : null);
      }), fehler ? el("p", { className: "fehler", textContent: fehler }) : null, knopf));
    this._karten[id] = { stand, karte, knopf };
    return karte;
  }

  _technik() {
    return [
      this._karte("allgemein", "mdi:home-account", "Portal", "Adresse und Begrüßung", {
        adresse: ["Adresse des Portals", "Nur der Name, ohne https://. Das Portal öffnet sich auch auf der Hauptdomain.", "portal.example.de"],
        nachricht: ["Nachricht an alle", "Steht auf der Startseite. Leer: keine Nachricht.", "Zum Beispiel: Sonntag sind wir zu Hause."],
      }),
      this._karte("live", "mdi:map-marker-radius", "Live-Karte unterwegs", "Positionen von der bisherigen Live-Seite", {
        live: ["Adresse der bisherigen Live-Seite", "Eigene Live-Seiten legst du oben unter „Live-Seiten“ an, dafür braucht es hier nichts.", "https://devsven.de/ThinkKira/Live?k=…"],
      }, this._d.live_fehler),
      this._karte("technik", "mdi:server-network", "Technik", "Nur ändern, wenn sich an Router oder Zertifikat etwas ändert. Falsche Werte sperren alle aus.", {
        port: ["Port", "Von außen ohne Portnummer erreichbar: 443"],
        zertifikat: ["Zertifikat", ""],
        schluessel: ["Schlüssel zum Zertifikat", ""],
        proxy: ["Vertrauter Proxy", "Nur ausfüllen, wenn ein Proxy wie Nginx davor steht.", "172.30.33.0/24"],
      }),
    ];
  }
}
if (!customElements.get("kiraportal-panel")) customElements.define("kiraportal-panel", KiraPortalPanel);
