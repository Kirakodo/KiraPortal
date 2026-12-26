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
  auto: ["mdi:car", "Standort und Tempo aus Traccar"],
  grocy: ["mdi:cart", "Vorräte und Einkauf in Grocy"],
  wetter: ["mdi:weather-partly-cloudy", "Jetzt und die nächsten Tage"],
  familie: ["mdi:account-group", "Wer zu Hause ist"],
  raeume: ["mdi:thermometer", "Temperatur und Luftfeuchte"],
  kalender: ["mdi:calendar", "Termine der nächsten 14 Tage"],
  listen: ["mdi:format-list-checks", "Einkauf und Aufgaben"],
};
const REITER = { uebersicht: "Übersicht", seiten: "Seiten", live: "Live-Seiten", benutzer: "Benutzer", einstellungen: "Einstellungen" };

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
      :focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
      .feld:not(.nah) { font-size: 14px; color: var(--secondary-text-color); }
      label.feld, div.feld:not(.nah) { display: grid; gap: 4px; margin: 12px 0; font-size: 14px; color: var(--secondary-text-color); }
      .feld input { min-height: 44px; padding: 0 12px; font: inherit; font-size: 16px; color: var(--primary-text-color); background: var(--primary-background-color); border: 1px solid var(--divider-color); border-radius: 8px; width: 100%; }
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
      this._reiter(), ...this._inhalt()].filter(Boolean));
    if (oben) [...this._main.querySelectorAll("[aria-label]")].find((x) => x.getAttribute("aria-label") === oben)?.focus();
  }

  _reiter() {
    return el("nav", { className: "reiter" }, ...Object.entries(REITER).map(([id, titel]) =>
      el("button", { type: "button", textContent: titel, "aria-label": titel, "aria-current": id === this._wo ? "page" : "false", onclick: () => { this._wo = id; this._malen(); } })));
  }

  _inhalt() {
    return {
      uebersicht: () => [this._portal(), this._stand(), this._anmeldungen()],
      seiten: () => [this._seiten(), this._ordnung(), this._apps()],
      live: () => [this._live()],
      benutzer: () => [this._neuerBenutzer(), this._leute(true), this._leute(false)].filter(Boolean),
      einstellungen: () => this._technik(),
    }[this._wo]();
  }

  _stand() {
    const d = this._d, a = d.einst.adresse, z = d.zertifikat, tage = z.bis ? Math.floor((z.bis - d.jetzt) / 86400) : 0;
    const zeile = (titel, wert, art = "") => el("div", { className: "zeile" }, el("span", { textContent: titel }), el("span", { className: "wert " + art }, wert));
    const an = d.benutzer.filter((b) => b.an && !b.hinweis).length, geraete = d.benutzer.reduce((n, b) => n + b.angemeldet, 0);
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
      el("p", { textContent: "Eine eigene Karte für ThinkKira-Geräte. Die Geräte schicken ihre Position an die Webhook-Adresse der Seite. Danach unter „Benutzer“ freigeben." }),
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
      return el("section", {}, el("div", { className: "zeile" }, el("h2", { textContent: x.titel }), schalter(x.an, `Live-Seite ${x.titel}`, (ev) => ruf("aendern", { seite: x.id, an: ev.target.checked }))),
        !x.an ? el("p", { textContent: "Ausgeschaltet. Meldungen der Geräte werden abgelehnt." }) : el("div", { className: "gruppe" },
          ...(a.cloud ? adresse("Webhook-Adresse", "Geht aus jedem Netz, über die Cloud von Home Assistant.", a.cloud) : []),
          ...(a.portal ? adresse(a.cloud ? "Webhook-Adresse ohne Cloud" : "Webhook-Adresse", "Führt direkt zum Portal. Hat dein Anschluss nur IPv6, braucht das Gerät auch IPv6.", a.portal) : []),
          a.cloud || a.portal ? el("p", { textContent: "Im Konfigurator des Geräts unter GPS → Live-Standort eintragen. Wer die Adresse kennt, kann Positionen senden und lesen." })
            : el("p", { className: "fehler", textContent: "Trage zuerst unter „Einstellungen“ die Adresse des Portals ein." }),
          el("h3", { textContent: "Geräte" }), ...(x.geraete.length ? x.geraete.map((g) => el("div", { className: "zeile" }, el("span", {}, g.name, el("small", { textContent: g.id })),
            el("span", { className: "wert", textContent: `${zeit(g.zeit)}${g.ort ? "" : ", ohne Position"}` }))) : [el("p", { textContent: "Noch hat sich kein Gerät gemeldet." })])),
        el("div", { className: "knoepfe" }, x.an ? sicher("Neue Adresse", "schluessel") : null, sicher("Positionen leeren", "leeren"), sicher("Seite löschen", "loeschen")));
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
    const worte = { auto: "Autos aus Traccar", wetter: "Orte", familie: "Personen", raeume: "Räume", kalender: "Kalender", listen: "Listen" };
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
    const d = this._d, offen = d.ordnung, liste = d.benutzer.filter((b) => b.eigen === eigen);
    if (eigen && !liste.length) return null;
    const s = el("section", {}, el("h2", { textContent: eigen ? "Nur fürs Portal" : "Aus Home Assistant" }),
      el("p", { textContent: eigen ? "Schalter aus: Der Benutzer ist gesperrt, bleibt aber gespeichert." : "Alle Benutzer und Personen aus Home Assistant. Neue legst du unter Einstellungen → Personen an. Name und Passwort gelten auch im Portal." }));
    for (const b of liste) {
      const senden = (neu) => this._ruf("benutzer", { user: b.id, neu: { an: b.an, seiten: b.seiten, geraete: b.geraete, ...neu } });
      const wahl = (feld, x) => el("div", { className: "zeile" }, el("span", { textContent: x.titel || x.name }),
        schalter(b[feld].includes(x.id), `${b.name}: ${x.titel || x.name}`, (ev) =>
          senden({ [feld]: ev.target.checked ? [...b[feld], x.id] : b[feld].filter((i) => i !== x.id) })));
      const p = el("div", { className: "person" }, el("div", { className: "zeile" }, el("b", { textContent: b.name }),
        schalter(b.an && !b.hinweis, `${b.name}: Zugang`, (ev) => senden({ an: ev.target.checked }), !!b.hinweis)));
      if (b.hinweis) p.append(el("p", { textContent: b.hinweis }));
      else if (b.an) {
        const alias = el("input", { value: b.alias.join(", "), autocomplete: "off", spellcheck: false, placeholder: "Zum Beispiel Mama, Oma", "aria-label": `${b.name}: Aliasnamen`,
          onchange: () => senden({ alias: alias.value.split(",").map((a) => a.trim()).filter(Boolean) }) });
        const g = el("div", { className: "gruppe" });
        if (!offen.some((x) => b.seiten.includes(x.id))) g.append(el("p", { className: "fehler", textContent: "Schalte mindestens eine Seite ein, sonst geht die Anmeldung nicht." }));
        g.append(el("h3", { textContent: "Seiten" }), ...offen.map((x) => wahl("seiten", x)),
          el("h3", { textContent: "Geräte" }), ...d.geraete.map((x) => wahl("geraete", x)));
        if (!d.geraete.length) g.append(el("p", { textContent: "Noch keine ThinkKira-Geräte in Home Assistant." }));
        g.append(el("label", { className: "feld" }, "Aliasnamen", alias, el("span", { textContent: "Damit geht die Anmeldung auch, mit demselben Passwort. Mehrere mit Komma trennen." })));
        if (b.angemeldet) g.append(el("div", { className: "zeile" }, el("span", { textContent: `Angemeldet auf ${b.angemeldet} ${b.angemeldet === 1 ? "Gerät" : "Geräten"}` }),
          el("button", { type: "button", className: "knopf leicht", textContent: "Überall abmelden", onclick: () => this._ruf("abmelden", { user: b.id }) })));
        p.append(g);
      }
      if (eigen) p.append(this._konto(b));
      s.append(p);
    }
    return s;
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
        adresse: ["Adresse des Portals", "Nur der Name, ohne https://. Wer die Hauptdomain eintippt, landet dann auch hier.", "portal.example.de"],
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
