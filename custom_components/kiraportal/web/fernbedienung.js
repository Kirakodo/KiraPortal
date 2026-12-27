// Fernbedienungen für die Fernseher, im Vollbild so groß wie der Bildschirm. Alle Maße hängen an der Schriftgröße (em).
(() => {
  if (customElements.get("kira-fernbedienung")) return;
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith("on") ? e.addEventListener(n.slice(2), v) : n in e ? e[n] = v : e.setAttribute(n, v);
    e.append(...k.filter((x) => x != null));
    return e;
  };
  const LINIEN = {
    hoch: "M6 15l6-6 6 6", runter: "M6 9l6 6 6-6", links: "M15 6l-6 6 6 6", rechts: "M9 6l6 6-6 6", plus: "M12 5v14M5 12h14", minus: "M5 12h14",
    power: "M12 3v9M6.500 6.500a8 8 0 1 0 11 0", zurueck: "M10 6l-6 6 6 6M4 12h16", home: "M3 11.500 12 4l9 7.500M5.500 10v10h13V10",
    stumm: "M4 9.500v5h3.500L12 19V5L7.500 9.500ZM16 9.500l5 5M21 9.500l-5 5", abspielen: "M8 5l11 7-11 7Z", pause: "M8.500 5v14M15.500 5v14",
    spulen_zurueck: "M11 6l-7 6 7 6ZM20 6l-7 6 7 6Z", spulen_vor: "M13 6l7 6-7 6ZM4 6l7 6-7 6Z", gross: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5", klein: "M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5",
  };
  function symbol(id) {
    const ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg"), p = document.createElementNS(ns, "path");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("aria-hidden", "true");
    p.setAttribute("d", LINIEN[id]);
    s.append(p);
    return s;
  }
  const HALTEN = new Set(["hoch", "runter", "links", "rechts", "lauter", "leiser", "sender_vor", "sender_zurueck"]);
  const STIL = `
:host { display: block; color: #e6edf6; font: 16px/1.4 Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color-scheme: dark; --blau: #3b82f6; --tuerkis: #2dd4bf; --leise: #a9b6c6; --rand: #2b3646; --panel: #131a24; --tief: #0a0d12; }
* { box-sizing: border-box; } [hidden] { display: none !important; } p, h2 { margin: 0; }
svg { width: 1.6em; height: 1.6em; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
button { display: grid; place-items: center; min-width: 0; min-height: 3em; padding: 0 .4em; font: inherit; font-weight: 600; color: inherit; white-space: nowrap; background: #1a2331; border: 1px solid var(--rand); border-radius: .9em; cursor: pointer; touch-action: manipulation; user-select: none; -webkit-user-select: none; -webkit-tap-highlight-color: transparent; }
button:hover { border-color: var(--tuerkis); } button:active, button.druck { background: #1d4ed8; border-color: var(--blau); }
:focus-visible { outline: 2px solid var(--tuerkis); outline-offset: 2px; }
.halten { touch-action: none; }
.wahl { display: flex; gap: 4px; max-width: 26em; margin: 0 auto 14px; padding: 4px; background: var(--tief); border: 1px solid var(--rand); border-radius: 12px; }
.wahl button { flex: 1; display: flex; align-items: center; justify-content: center; gap: .5em; min-height: 46px; color: var(--leise); background: transparent; border: 0; border-radius: 9px; }
.wahl button[aria-pressed=true] { color: #0e1116; background: var(--tuerkis); }
.wahl i { width: 9px; height: 9px; border-radius: 50%; border: 2px solid currentColor; } .wahl i.an { background: currentColor; }
.geraet { display: grid; grid-template-columns: minmax(0, 1fr); gap: 1em; max-width: 26em; margin: 0 auto; padding: 1.2em; background: var(--panel); border: 1px solid var(--rand); border-radius: 1.6em; }
.kopf { display: flex; align-items: center; gap: .7em; } .kopf div { flex: 1; min-width: 0; } .kopf h2 { font-size: 1.15em; } .kopf p { overflow: hidden; color: var(--leise); font-size: .85em; text-overflow: ellipsis; white-space: nowrap; }
.kopf button { flex: none; width: 3.2em; height: 3.2em; padding: 0; } .power { border-radius: 50%; } .power.an { background: #b91c1c; border-color: #ef4444; }
.hinweis { padding: .6em .9em; color: var(--leise); font-size: .9em; background: var(--tief); border-radius: .8em; } .hinweis.fehler { color: #fecaca; background: #3b1d1d; }
.links, .rest { display: grid; grid-template-columns: minmax(0, 1fr); gap: .8em; align-content: center; } .aus { opacity: .35; }
.mitte { display: grid; grid-template-columns: 3.6em minmax(0, 1fr) 3.6em; align-items: center; gap: 1em; }
.wippe { display: grid; grid-template-rows: 1fr auto 1fr; height: 12.5em; text-align: center; background: var(--tief); border: 1px solid var(--rand); border-radius: 1.8em; overflow: hidden; } .wippe span { color: var(--leise); font-size: .75em; } .wippe button { width: 100%; background: transparent; border: 0; border-radius: 1.8em; }
.kreuz { position: relative; width: 100%; max-width: 13em; aspect-ratio: 1; margin: auto; background: var(--tief); border: 1px solid var(--rand); border-radius: 50%; }
.kreuz button { position: absolute; width: 34%; height: 30%; min-height: 0; padding: 0; background: transparent; border: 0; border-radius: 1.2em; } .kreuz .hoch { left: 33%; top: 1%; } .kreuz .runter { left: 33%; bottom: 1%; } .kreuz .links2 { left: 1%; top: 33%; width: 30%; height: 34%; } .kreuz .rechts { right: 1%; top: 33%; width: 30%; height: 34%; }
.kreuz .ok { left: 32%; top: 32%; width: 36%; height: 36%; font-size: 1.15em; background: #2563eb; border-radius: 50%; } .kreuz button:active, .kreuz button.druck, .wippe button:active, .wippe button.druck { background: #1d4ed8; }
.vier { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .6em; } .drei { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .6em; }
button[aria-pressed=true] { border-color: var(--tuerkis); color: var(--tuerkis); } .wahl button[aria-pressed=true] { color: #0e1116; }
.farbe { min-height: 2em; } .rot { background: #dc2626; } .gruen { background: #16a34a; } .gelb { background: #eab308; } .blau { background: #2563eb; }
.reihe { display: flex; gap: .5em; padding: 2px; overflow-x: auto; scrollbar-width: none; } .reihe button { flex: none; min-height: 2.75em; padding: 0 1em; border-radius: 99px; }
.gross { position: fixed; inset: 0; z-index: 20; display: grid; grid-template-columns: minmax(0, 1fr); padding: env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left); background: #0e1116; overflow: auto; font-size: clamp(13px, min(calc(100vw / 26), calc(100dvh / 42)), 48px); }
.gross .wahl { display: none; } .gross .geraet { width: 26em; max-width: 100%; margin: auto; background: transparent; border: 0; }
@media (orientation: landscape) { .gross { font-size: clamp(12px, min(calc(100vw / 52), calc(100dvh / 25)), 48px); } .gross .geraet { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 1em 3em; width: 50em; } .gross .kopf, .gross .hinweis { grid-column: 1 / -1; } .gross .kreuz { max-width: 16em; } .gross .wippe { height: 15em; } .gross .mitte { grid-template-columns: 4em minmax(0, 1fr) 4em; } }
`;

  class Fernbedienung extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" }).append(el("style", { textContent: STIL }));
      this._feld = el("div");
      this.shadowRoot.append(this._feld);
      this._tv = "";
      this._text = "";
      this._ziffern = false;
      this._voll = () => { if (!document.fullscreenElement && this._echt) this._klein(); };
      this._esc = (e) => { if (e.key === "Escape" && this._gross) this._klein(); };
      this._los = () => { this._halten = 0; };
    }
    connectedCallback() {
      document.addEventListener("fullscreenchange", this._voll);
      document.addEventListener("keydown", this._esc);
      for (const e of ["pointerup", "pointercancel", "blur"]) window.addEventListener(e, this._los);
      document.addEventListener("visibilitychange", this._los);
    }
    disconnectedCallback() {
      this._los();
      if (this._gross) this._klein();
      document.removeEventListener("fullscreenchange", this._voll);
      document.removeEventListener("keydown", this._esc);
      for (const e of ["pointerup", "pointercancel", "blur"]) window.removeEventListener(e, this._los);
      document.removeEventListener("visibilitychange", this._los);
    }
    set daten(d) {
      this._d = d;
      if (this._f()?.an && this._warten) { this._warten = false; this._text = ""; }
      this._malen();
    }
    set ordnung(ids) { this._ordnung = ids; this._stand = ""; this._malen(); }
    _f() {
      const alle = this._d?.fernseher || [];
      return alle.find((f) => f.id === this._tv) || alle.find((f) => f.an) || alle[0];
    }
    async _ruf(befehl) {
      try {
        const d = await this.api({ tv: this._f().id, ...befehl });
        if (this._text && !this._warten) { this._text = ""; this._malen(); }
        if (d.fernseher) this.daten = d;
        return true;
      } catch (e) {
        this._los();
        this._warten = false;
        this._text = e instanceof TypeError ? "Keine Verbindung. Bitte nochmal versuchen." : e?.message || "Das hat nicht geklappt.";
        this._malen();
        return false;
      }
    }
    // Gedrückt halten wiederholt die Taste. Die nächste geht erst raus, wenn die vorige angekommen ist
    async _druck(taste) {
      const nr = this._halten = (this._nr = (this._nr || 0) + 1);
      navigator.vibrate?.(12);
      const pause = (ms) => new Promise((w) => setTimeout(w, ms));
      const erste = this._ruf({ taste });
      if (!HALTEN.has(taste)) return;
      await Promise.all([erste, pause(500)]);
      for (let n = 0; n < 100 && this._halten === nr && this.isConnected && await this._ruf({ taste }); n++) await pause(180);
    }
    _taste(taste, name, inhalt, klasse = "") {
      return el("button", {
        type: "button", className: klasse + (HALTEN.has(taste) ? " halten" : ""), "aria-label": name, "data-taste": taste,
        onpointerdown: (e) => { if (e.button || !HALTEN.has(taste)) return; this._finger = true; this._druck(taste); },
        onclick: (e) => { if (!this._finger) { this._druck(taste); this._los(); } this._finger = false; }, // Übrige Tasten erst beim Loslassen, sonst löst Wischen sie aus
        onpointercancel: () => { this._finger = false; }, onpointerleave: () => this._los(), oncontextmenu: (e) => e.preventDefault(),
      }, LINIEN[inhalt] ? symbol(inhalt) : inhalt || "");
    }
    async _gross_an() {
      this._gross = true;
      this._malen();
      try { await this._feld.requestFullscreen(); this._echt = true; } catch { /* iPhone: dann füllt es nur das Browserfenster */ }
      try { this._wach = await navigator.wakeLock?.request("screen"); } catch { /* der Bildschirm darf auch ausgehen */ }
      if (!this._gross) this._klein();
    }
    _klein() {
      this._gross = this._echt = false;
      this._wach?.release().catch(() => {});
      this._wach = null;
      if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
      if (this.isConnected) { this._malen(); this._feld.querySelector("[data-gross]")?.focus(); }
    }
    _malen() {
      const alle = this._d?.fernseher, f = this._f();
      if (!alle) return;
      const stand = JSON.stringify([alle, f?.id, this._text, this._ziffern, this._gross]);
      if (stand === this._stand) return;
      this._stand = stand;
      this._feld.className = this._gross ? "gross" : "";
      if (!f) return this._feld.replaceChildren(el("p", { className: "hinweis", textContent: "In Home Assistant ist noch kein Fernseher von Samsung oder LG eingerichtet." }));
      const t = (...a) => this._taste(...a);
      const status = f.an ? ["An", f.titel].filter(Boolean).join(" · ") : f.einschalten ? "Aus" : "Aus oder nicht erreichbar";
      const text = this._text || (f.an ? "" : f.einschalten ? "Mit dem runden Knopf einschalten." : "Dieser Fernseher lässt sich gerade nicht von hier einschalten.");
      const kopf = el("div", { className: "kopf" }, el("div", {}, el("h2", { textContent: f.name }), el("p", { textContent: `${f.marke} · ${status}` })),
        el("button", { type: "button", "data-gross": "", "aria-label": this._gross ? "Vollbild beenden" : "Vollbild", title: this._gross ? "Vollbild beenden" : "Vollbild", onclick: () => this._gross ? this._klein() : this._gross_an() }, symbol(this._gross ? "klein" : "gross")),
        el("button", { type: "button", className: "power" + (f.an ? " an" : ""), disabled: !f.an && !f.einschalten, "aria-label": f.an ? "Ausschalten" : "Einschalten", onclick: async () => {
          const an = !f.an;
          if (an) { this._warten = true; this._text = "Wird eingeschaltet. Das kann bis zu 30 Sekunden dauern."; this._malen(); }
          await this._ruf({ an });
        } }, symbol("power")));
      const links = el("div", { className: "links" + (f.an ? "" : " aus"), inert: !f.an }, el("div", { className: "mitte" },
        el("div", { className: "wippe" }, t("lauter", "Lauter", "plus"), el("span", { textContent: "Ton" }), t("leiser", "Leiser", "minus")),
        el("div", { className: "kreuz" }, t("hoch", "Hoch", "hoch", "hoch"), t("links", "Links", "links", "links2"), t("ok", "OK", "OK", "ok"), t("rechts", "Rechts", "rechts", "rechts"), t("runter", "Runter", "runter", "runter")),
        el("div", { className: "wippe" }, t("sender_vor", "Nächster Sender", "hoch"), el("span", { textContent: "Sender" }), t("sender_zurueck", "Voriger Sender", "runter"))),
      el("div", { className: "vier" }, t("zurueck", "Zurück", "zurueck"), t("home", "Startseite", "home"), t("stumm", "Stumm", "stumm"),
        el("button", { type: "button", "aria-pressed": this._ziffern, "aria-label": "Zifferntasten", textContent: "123", onclick: () => { this._ziffern = !this._ziffern; this._malen(); } })));
      if (f.stumm) links.querySelector("[data-taste=stumm]").setAttribute("aria-pressed", "true");
      const reihe = (name, liste, an, tun) => liste.length ? el("div", { className: "reihe", role: "group", "aria-label": name }, ...liste.map((x) => el("button", { type: "button", "aria-pressed": x === an, textContent: x, onclick: () => tun(x) }))) : null;
      const rest = el("div", { className: "rest" + (f.an ? "" : " aus"), inert: !f.an },
        ...[...(this._ziffern ? [["ziffern", el("div", { className: "drei" }, ...[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => t(String(n), String(n), String(n))), el("i"), t("0", "0", "0"))]] : []), ...[
          ["menue", el("div", { className: "vier" }, t("menue", "Menü", "Menü"), t("guide", "Programmführer", "Guide"), t("info", "Info", "Info"), t("beenden", "Beenden", "Exit"))],
          ["spulen", el("div", { className: "vier" }, t("spulen_zurueck", "Zurückspulen", "spulen_zurueck"), t("abspielen", "Abspielen", "abspielen"), t("pause", "Pause", "pause"), t("spulen_vor", "Vorspulen", "spulen_vor"))],
          ["farben", el("div", { className: "vier" }, ...[["rot", "Rot"], ["gruen", "Grün"], ["gelb", "Gelb"], ["blau", "Blau"]].map(([id, n]) => t(id, `Taste ${n}`, "", "farbe " + id)))],
          ["quellen", reihe("Quelle", f.quellen, f.quelle, (quelle) => this._ruf({ quelle }))], ["apps", reihe("Apps", f.apps, null, (app) => this._ruf({ app }))],
        ].filter(([id]) => (!this._ziffern || !["menue", "spulen", "farben"].includes(id)) && (!this._ordnung || this._ordnung.includes(id)))
          .sort(([a], [b]) => this._ordnung ? this._ordnung.indexOf(a) - this._ordnung.indexOf(b) : 0)].map((x) => x[1]).filter(Boolean));
      const weg = [...this._feld.querySelectorAll(".reihe")].map((r) => r.scrollLeft);
      this._feld.replaceChildren(...(alle.length > 1 ? [el("div", { className: "wahl", role: "group", "aria-label": "Fernseher" }, ...alle.map((x) => el("button", { type: "button", "aria-pressed": x === f, onclick: () => { this._tv = x.id; this._text = ""; this._warten = false; this._malen(); } }, el("i", { className: x.an ? "an" : "" }), x.name)))] : []),
        el("div", { className: "geraet" }, kopf, text ? el("p", { className: "hinweis" + (this._text && !this._warten ? " fehler" : ""), role: "status", textContent: text }) : null, links, rest));
      this._feld.querySelectorAll(".reihe").forEach((r, i) => { r.scrollLeft = weg[i] || 0; });
    }
  }
  customElements.define("kira-fernbedienung", Fernbedienung);
})();
