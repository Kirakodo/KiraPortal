// KiraPortal: Oberfläche. Zeigt nur, was der Server für diesen Benutzer liefert.
(() => {
  const app = document.getElementById("app");
  const FARBEN = ["#3b82f6", "#2dd4bf", "#f59e0b", "#a78bfa", "#34d399", "#f472b6", "#facc15", "#60a5fa"]; // Rot heißt SOS
  let ich = null, seite = "", takt = 0, aufbau = 0;

  // Elemente nur über textContent füllen: Gerätenamen sind fremder Text
  function el(tag, werte = {}, ...kinder) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(werte)) {
      if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else if (k in e && k !== "list") e[k] = v;
      else e.setAttribute(k, v);
    }
    e.append(...kinder.filter((x) => x != null));
    return e;
  }

  async function ruf(pfad, daten) {
    const r = await fetch("/api/" + pfad, daten
      ? { method: "POST", headers: { "Content-Type": "application/json", "X-Portal": "1" }, body: JSON.stringify(daten) }
      : { cache: "no-store" });
    let d = {};
    try { d = await r.json(); } catch { /* Fehlerseiten sind Text */ }
    return { ok: r.ok, status: r.status, d };
  }

  // ----- Symbole (eigene Linien, 24er Feld)
  const LINIEN = {
    start: "M3 11.5 12 4l9 7.5M5.5 10v10h13V10M10 20v-6h4v6",
    live: "M12 21s7-6.2 7-11.5a7 7 0 0 0-14 0C5 14.800 12 21 12 21ZM12 12a2.500 2.500 0 1 0 0-5 2.500 2.500 0 0 0 0 5Z",
    geraete: "M7 3h10v18H7zM10.500 18h3M10 6.500h4",
    auto: "M4 16v-3.500l2-5.500h12l2 5.500V16M3 16h18v-3H3zM6 16v2.500M18 16v2.500M7 13v.01M17 13v.01",
    grocy: "M3 4h2.500l2.200 10.500h10.300L20 7.500H6.200M9 19.500a1 1 0 1 0 0-.01M17 19.500a1 1 0 1 0 0-.01",
    wetter: "M8 18.500h9a4 4 0 0 0 .5-7.970 5.500 5.500 0 0 0-10.600-1.200A4.600 4.600 0 0 0 8 18.500Z",
    familie: "M9 11a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7ZM2.500 20c0-3.600 2.900-6 6.500-6s6.500 2.400 6.500 6M16 4.400a3.500 3.500 0 0 1 0 6.200M18 14.500c2.200.8 3.500 2.800 3.500 5.500",
    raeume: "M14 14.500V5a2.500 2.500 0 0 0-5 0v9.500a4.500 4.500 0 1 0 5 0ZM11.500 9v8M17.500 6h3M17.500 10h3",
    kalender: "M4 6h16v14H4zM4 10.500h16M8 3.500V8M16 3.500V8",
    listen: "M10 6h10M10 12h10M10 18h10M4 6l1.200 1.200L7.500 5M4 12l1.200 1.200L7.500 11M4 18l1.200 1.200L7.500 17",
    vorhang: "M3 4h18M5 4v16M9 4v11M12 4v16M15 4v11M19 4v16",
    stift: "M4 20l1-4L16 5l3 3L8 19ZM14 7l3 3",
    info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 11v5.500M12 7.500v.01",
    notiz: "M6 3h9l4 4v14H6zM9 11h7M9 15h7",
    foto: "M4 5h16v14H4zM4 16l5-5 4 4 2.500-2.500L20 17M15.500 9.500v.01",
    kamera: "M3 7h12v10H3zM15 10.500l6-3v9l-6-3",
    herz: "M12 20S4 15 4 9.200A4.200 4.200 0 0 1 12 7a4.200 4.200 0 0 1 8 2.200C20 15 12 20 12 20Z",
    stern: "M12 3.500l2.600 5.400 5.900.8-4.300 4.100 1 5.900L12 16.900l-5.200 2.800 1-5.900L3.500 9.700l5.900-.8Z",
    app: "M14 4h6v6M20 4l-9 9M18 14v6H4V6h6",
  };
  function symbol(id) {
    const ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg"), p = document.createElementNS(ns, "path");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("aria-hidden", "true");
    p.setAttribute("d", LINIEN[id.startsWith("lp-") ? "live" : id] || LINIEN.app);
    s.append(p);
    return s;
  }

  // ----- Anmelden
  function login(hinweis = "") {
    clearInterval(takt);
    aufbau++;
    ich = null;
    document.body.classList.remove("fest");
    const fehler = el("p", { className: "fehler", role: "alert", textContent: hinweis, hidden: !hinweis });
    const name = el("input", { name: "name", autocomplete: "username", autocapitalize: "none", spellcheck: false, required: true });
    const pw = el("input", { name: "passwort", type: "password", autocomplete: "current-password", required: true });
    const code = el("input", { name: "code", inputMode: "numeric", autocomplete: "one-time-code" });
    const codeZeile = el("label", { hidden: true }, "Code", code);
    const knopf = el("button", { className: "haupt", textContent: "Anmelden" });
    const form = el("form", {
      onsubmit: async (e) => {
        e.preventDefault();
        knopf.disabled = true;
        fehler.hidden = true;
        try {
          const { ok, d } = await ruf("anmelden", { name: name.value, passwort: pw.value, code: code.value });
          if (ok && d.code) {
            codeZeile.hidden = false;
            code.required = true;
            code.focus();
          } else if (ok) return start(d);
          else {
            fehler.textContent = d.fehler || "Anmelden hat nicht geklappt.";
            fehler.hidden = false;
          }
        } catch {
          fehler.textContent = "Keine Verbindung. Bitte nochmal versuchen.";
          fehler.hidden = false;
        }
        knopf.disabled = false;
      },
    },
      el("img", { src: "/logo.svg", alt: "" }), el("h1", { textContent: "KiraPortal" }),
      el("p", { textContent: "Melde dich mit deinem Namen an" }),
      el("label", {}, "Name", name), el("label", {}, "Passwort", pw), codeZeile, fehler, knopf);
    app.replaceChildren(el("div", { className: "login" }, form));
    name.focus();
  }

  // ----- Rahmen
  const meldung = el("div", { className: "meldung", role: "status", hidden: true });
  function start(profil) {
    ich = profil;
    const main = el("main");
    const nav = el("nav");
    menue = () => nav.replaceChildren(...[{ id: "start", titel: "Start" }, ...ich.seiten.filter((s) => art(s.id))].map((s) =>
      el("button", { type: "button", "data-seite": s.id, "aria-current": s.id === seite ? "page" : "false", onclick: () => gehe(s.id) }, symbol(s.bild || s.id), s.titel)));
    gehe = (id) => zeigen(id, main, nav);
    menue();
    app.replaceChildren(
      el("header", {}, el("img", { src: "/logo.svg", alt: "" }), el("h1", { textContent: "KiraPortal" }), el("span", { textContent: ich.name }),
        el("button", { type: "button", className: "leicht", textContent: "Abmelden", onclick: async () => {
          try { await ruf("abmelden", {}); login(); } catch { sagen("Keine Verbindung. Du bist noch angemeldet."); }
        } })),
      meldung, main, nav);
    const wunsch = location.hash.slice(1);
    gehe(art(wunsch) && ich.seiten.some((s) => s.id === (UNTER[wunsch] || wunsch)) ? wunsch : "start");
  }

  function sagen(text) {
    meldung.textContent = text;
    meldung.hidden = !text;
  }

  let gehe = () => {}, menue = () => {};
  const UNTER = { designer: "vorhang", designs: "vorhang", grocyapp: "grocy" }; // Unterseite -> Seite, zu der sie gehört
  const SEITEN = {
    start: { sek: 60, bauen: startBauen }, live: { sek: 15, bauen: liveBauen }, geraete: { sek: 30, bauen: geraeteBauen },
    grocy: { sek: 60, bauen: bestandBauen }, grocyapp: { sek: 60, bauen: grocyBauen },
    wetter: { sek: 300, bauen: wetterBauen }, familie: { sek: 60, bauen: familieBauen }, raeume: { sek: 60, bauen: raeumeBauen },
    kalender: { sek: 300, bauen: kalenderBauen }, listen: { sek: 60, bauen: listenBauen },
    vorhang: { sek: 10, bauen: vorhangBauen }, designer: { sek: 3600, bauen: designerBauen }, designs: { sek: 3600, bauen: designsBauen },
  };
  // Selbst angelegte Live-Seiten heißen „lp-…“ und sehen aus wie die Live-Karte, eigene Unterseiten heißen „us-…“
  const UNTERSEITE = { sek: 30, bauen: (main) => unterseiteBauen(main, seite) };
  const art = (id) => id.startsWith("lp-") ? SEITEN.live : id.startsWith("us-") ? UNTERSEITE : Object.hasOwn(SEITEN, id) ? SEITEN[id] : null;
  function zeigen(id, main, nav) {
    clearInterval(takt);
    const nr = ++aufbau;
    seite = id;
    history.replaceState(null, "", "#" + id);
    for (const b of nav.children) b.dataset.seite === (UNTER[id] || id) ? b.setAttribute("aria-current", "page") : b.setAttribute("aria-current", "false");
    nav.querySelector("[aria-current=page]")?.scrollIntoView({ block: "nearest", inline: "center" });
    document.body.classList.toggle("fest", art(id).bauen === liveBauen || id === "grocyapp");
    main.replaceChildren();
    const malen = art(id).bauen(main);
    const laden = async () => {
      if (document.hidden) return;
      try {
        const { ok, status, d } = await ruf(id === "grocyapp" ? "grocy" : id);
        if (nr !== aufbau) return;
        if (status === 401) return login("Bitte neu anmelden.");
        if (status === 403) return gehe("start"); // Freigabe hat sich geändert
        sagen(ok ? "" : "Die Daten sind gerade nicht abrufbar.");
        if (ok) malen(d);
      } catch {
        if (nr === aufbau) sagen("Keine Verbindung. Der letzte Stand bleibt stehen.");
      }
    };
    laden();
    takt = setInterval(laden, art(id).sek * 1000);
    document.onvisibilitychange = () => { if (!document.hidden && ich) laden(); };
  }

  const vor = (s) => s < 90 ? "gerade eben" : s < 5400 ? `vor ${Math.round(s / 60)} Min.` : s < 129600 ? `vor ${Math.round(s / 3600)} Std.` : `vor ${Math.round(s / 86400)} Tagen`;

  // ----- Startseite
  const LAGEN = {
    "clear-night": "Klare Nacht", cloudy: "Bewölkt", exceptional: "Unwetter", fog: "Nebel", hail: "Hagel", lightning: "Gewitter",
    "lightning-rainy": "Gewitter mit Regen", partlycloudy: "Teils bewölkt", pouring: "Starker Regen", rainy: "Regen", snowy: "Schnee",
    "snowy-rainy": "Schneeregen", sunny: "Sonnig", windy: "Windig", "windy-variant": "Windig und bewölkt",
  };
  const zahl = (x) => x.toLocaleString("de-DE", { maximumFractionDigits: 1 });
  const TAG = 86400000;
  // Ganztägige Termine kommen ohne Uhrzeit und gelten überall am selben Tag
  const datum = (s) => s.length <= 10 ? new Date(s + "T00:00") : new Date(s);
  function tagName(d) {
    const heute = new Date(); heute.setHours(0, 0, 0, 0);
    const n = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - heute) / TAG);
    return n === 0 ? "Heute" : n === 1 ? "Morgen" : d.toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
  }
  // Ein Termin, der schon läuft, steht unter „Heute“
  const terminTag = (t) => new Date(Math.max(datum(t.start), new Date().setHours(0, 0, 0, 0)));
  const uhr = (d) => d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });

  function kurzText(id, k = {}) {
    if (id === "live" || id.startsWith("lp-")) return k.sos?.length ? `SOS: ${k.sos.join(", ")}` : `${k.zahl} von ${k.alle} auf der Karte`;
    if (id.startsWith("us-")) return "Ansehen";
    if (id === "vorhang") return !k.da ? "Nicht erreichbar" : !k.an ? "Aus" : k.szene || "An";
    if (id === "grocy") return [k.bald ? `${k.bald} bald aufbrauchen` : "", k.einkauf ? `${k.einkauf} auf der Einkaufsliste` : ""].filter(Boolean).join(" · ") || "Vorräte und Einkauf";
    if (id === "geraete") return `${k.zahl} von ${k.alle} verbunden`;
    if (id === "wetter") return [k.grad != null ? `${zahl(k.grad)}°` : "", LAGEN[k.lage] || ""].filter(Boolean).join(" · ") || "Keine Daten";
    if (id === "familie") return `${k.da} von ${k.alle} zu Hause`;
    if (id === "raeume") return k.grad != null ? `Im Schnitt ${zahl(k.grad)} ${k.einheit}` : "Keine Daten";
    if (id === "kalender") return k.termin ? `${tagName(terminTag(k.termin))}: ${k.termin.titel}` : "Nichts in den nächsten 14 Tagen";
    return k.offen === 1 ? "1 offener Punkt" : `${k.offen} offene Punkte`;
  }
  function startBauen(main) {
    const h = new Date().getHours();
    const feld = el("div", { className: "kacheln" }), nachricht = el("p", { className: "nachricht", hidden: true });
    main.append(el("div", { className: "gruss" }, el("h2", { textContent: `${h < 5 || h >= 18 ? "Guten Abend" : h < 11 ? "Guten Morgen" : "Hallo"}${ich.name ? ", " + ich.name : ""}` }),
      el("p", { textContent: new Date().toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" }) })), nachricht, feld);
    return (d) => {
      nachricht.textContent = d.nachricht;
      nachricht.hidden = !d.nachricht;
      if (JSON.stringify(d.seiten) !== JSON.stringify(ich.seiten)) { ich.seiten = d.seiten; menue(); }
      feld.replaceChildren(...d.seiten.map((s) => {
        const innen = [el("span", { className: "bild" }, symbol(s.bild || s.id)), el("b", { textContent: s.titel })];
        if (s.url) return el("a", { className: "kachel", href: s.url, target: "_blank", rel: "noopener noreferrer" }, ...innen, el("small", { textContent: "Öffnet einen neuen Tab" }));
        return el("button", { type: "button", className: "kachel" + (d.kurz[s.id]?.sos?.length ? " sos" : ""), onclick: () => gehe(s.id) }, ...innen,
          el("small", { textContent: kurzText(s.id, d.kurz[s.id]) }));
      }));
    };
  }

  // ----- Seiten aus Home Assistant
  const leer = (text) => el("p", { className: "leer", textContent: text });
  function wetterBauen(main) {
    const feld = el("div", { className: "karten breit" });
    main.append(feld);
    return ({ orte }) => feld.replaceChildren(...(orte.length ? orte.map((o) => el("section", { className: "karte" }, el("h2", { textContent: o.name }),
      el("div", { className: "gross" }, el("b", { textContent: o.grad == null ? "–" : `${zahl(o.grad)}°` }), el("span", { textContent: LAGEN[o.lage] || "" })),
      el("p", { textContent: [o.feuchte != null ? `Luftfeuchte ${zahl(o.feuchte)} %` : "", o.wind != null ? `Wind ${zahl(o.wind)} ${o.wind_einheit}` : ""].filter(Boolean).join(" · ") }),
      el("ul", { className: "tage" }, ...o.tage.map((t) => el("li", {}, el("span", { textContent: datum(t.tag).toLocaleDateString("de-DE", { weekday: "short" }) }),
        el("span", { textContent: (LAGEN[t.lage] || "") + (t.regen ? ` · ${zahl(t.regen)} %` : "") }),
        el("b", { textContent: [t.min, t.max].filter((x) => x != null).map((x) => `${Math.round(x)}°`).join(" / ") })))))) : [leer("Noch kein Ort ausgewählt.")]));
  }
  function familieBauen(main) {
    const feld = el("div", { className: "karten" });
    main.append(feld);
    return ({ leute }) => feld.replaceChildren(...(leute.length ? leute.map((p) => el("section", { className: "karte person" },
      el("span", { className: "kreis" + (p.da ? " da" : ""), textContent: p.name.trim().slice(0, 1).toUpperCase() }),
      el("div", {}, el("h2", { textContent: p.name }), el("p", { className: p.da ? "an" : "", textContent: p.ort })))) : [leer("Noch niemand ausgewählt.")]));
  }
  function raeumeBauen(main) {
    const feld = el("div", { className: "karten" });
    main.append(feld);
    return ({ raeume, einheit }) => feld.replaceChildren(...(raeume.length ? raeume.map((x) => el("section", { className: "karte" }, el("h2", { textContent: x.name }),
      el("div", { className: "gross" }, el("b", { textContent: x.grad == null ? "–" : `${zahl(x.grad)} ${einheit}` })),
      x.feuchte == null ? null : el("p", { textContent: `Luftfeuchte ${zahl(x.feuchte)} %` }))) : [leer("Noch kein Raum ausgewählt.")]));
  }
  function kalenderBauen(main) {
    const feld = el("div", { className: "spalte" });
    main.append(feld);
    return ({ termine }) => {
      const tage = new Map();
      for (const t of termine) {
        const k = tagName(terminTag(t));
        tage.set(k, [...(tage.get(k) || []), t]);
      }
      feld.replaceChildren(...[...tage].map(([tag, liste]) => el("section", { className: "karte" }, el("h2", { textContent: tag }),
        el("ul", { className: "punkte" }, ...liste.map((t) => el("li", {}, el("span", { className: "zeit", textContent: t.start.length <= 10 ? "Ganztags" : uhr(datum(t.start)) }),
          el("span", {}, t.titel, el("small", { textContent: t.kalender }))))))));
      if (!termine.length) feld.append(leer("Nichts in den nächsten 14 Tagen."));
    };
  }
  // ----- Lichtvorhang
  // Bild je Szene: ein Zeichen, das als Leuchtpunkte erscheint, oder eine Fläche über den ganzen Vorhang
  const MOTIVE = [
    [/fire ?place|flame|bonfire/, "🔥", "feuer"], [/fireflies/, "✨", "funken"], [/starry|night sky/, "🌌", "sterne"], [/snowman/, "⛄"], [/snow|winter/, "❄️", "schnee"],
    [/petals|cherry/, "🌸", "blueten"], [/autumn|leaves/, "🍂", "laub"], [/rainbow/, "🌈", "bogen"], [/waterfall|rain/, "💧", "regen"], [/sunset|sunrise/, "🌇", "abend"],
    [/moon/, "🌙"], [/spectrum|music/, "🎵", "musik"], [/christmas tree/, "🎄"], [/santa/, "🎅"], [/gift/, "🎁"], [/bell/, "🔔"], [/stocking/, "🧦"], [/wreath/, "🌿"],
    [/candy cane/, "🍭"], [/lollipop/, "🍭"], [/gingerbread house/, "🏠"], [/gingerbread/, "🍪"], [/elk|reindeer/, "🦌"], [/sled/, "🛷"], [/countdown/, "⏰"], [/drinks/, "🍹"], [/wine/, "🍷"],
    [/star/, "⭐"], [/flash|lightning/, "⚡"], [/valentine/, "💝"], [/arrow/, "💘"], [/finger heart/, "🫰"], [/heartbeat/, "💓"], [/love|heart/, "❤️"], [/bunny|rabbit/, "🐰"],
    [/easter egg/, "🥚"], [/hatch/, "🐣"], [/butterfly/, "🦋"], [/sunflower/, "🌻"], [/ice-cream/, "🍦"], [/surf/, "🏄"], [/camping/, "🏕️"], [/balloon/, "🎈"], [/soccer/, "⚽"],
    [/pumpkin/, "🎃"], [/ghost/, "👻"], [/graveyard/, "🪦"], [/skeleton/, "💀"], [/bat$/, "🦇"], [/spider/, "🕷️"], [/witch/, "🧙"], [/zombie/, "🧟"], [/fox/, "🦊"],
    [/cake/, "🎂"], [/birthday/, "🥳"], [/carousel/, "🎠"], [/clown/, "🤡"], [/ferris/, "🎡"], [/bubble/, "🫧"],
  ];
  const motiv = (effekt) => MOTIVE.find(([wort]) => wort.test(effekt.toLowerCase())) || null;
  const BREIT = 20, HOCH = 26; // Leuchtpunkte je Vorhang
  const zufall = (n) => { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); };
  const bunt = (h, l = 0.5) => { const f = (n) => { const k = (n + h / 30) % 12; return 255 * (l - Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1))); }; return [f(0), f(8), f(4)]; };
  // Fallende Punkte: jede Spalte hat ihre eigene Geschwindigkeit
  const fallen = (farben, dicht, tempo) => (x, y, t) => {
    const lauf = (y - t * tempo * (0.6 + zufall(x))) + zufall(x + 7) * 90, n = Math.floor(lauf / dicht);
    return Math.floor(lauf) - n * dicht === 0 ? farben[Math.floor(zufall(n * 31 + x) * farben.length)] : null;
  };
  // x und y zählen über den ganzen Vorhang, w ist seine Breite, t die Zeit in Sekunden
  const FLAECHEN = {
    feuer: (x, y, t) => {
      const h = (Math.sin(x * 0.7 + t * 4) + Math.sin(x * 0.31 - t * 5.3) + Math.sin(x * 1.7 + t * 7)) * 2 + 15, k = 1 - (HOCH - y) / h;
      return k <= 0 ? null : [255, 40 + 190 * k * k, 60 * k * k * k];
    },
    funken: (x, y, t) => { const z = zufall(x * 57 + y); return z > 0.94 ? [180, 255, 60].map((f) => f * Math.max(0, Math.sin(t * 1.5 + z * 900))) : [0, y > 18 ? 26 : 8, 0]; },
    sterne: (x, y, t) => { const z = zufall(x * 57 + y); return z > 0.88 ? [255, 250, 215].map((f) => f * (0.55 + 0.45 * Math.sin(t * 2 + z * 900))) : [4, 8, 46]; },
    schnee: fallen([[235, 245, 255], [170, 210, 255]], 9, 4), blueten: fallen([[255, 150, 200], [255, 90, 160], [255, 210, 230]], 8, 3.5),
    laub: fallen([[255, 120, 0], [220, 60, 0], [255, 190, 30]], 8, 4), regen: (x, y, t) => [20, 90, 230].map((f, i) => f + (i + 1) * 20 * Math.sin(y * 0.8 - t * 9 + zufall(x) * 6)),
    bogen: (x, y, t) => bunt((x * 9 + y * 6 + t * 60) % 360),
    abend: (x, y, t, w) => { const d = Math.hypot(x - w / 2, y - 17); return y > 18 ? [30, 40, 110 + 40 * Math.sin(y * 2 + t * 2)] : d < 6 ? [255, 220, 90] : [255 - y, 60 + y * 5, 130 - y * 6]; },
    musik: (x, y, t) => HOCH - y < 4 + 18 * Math.abs(Math.sin(t * 3 + zufall(x >> 1) * 20) * zufall(x >> 1)) ? bunt(((HOCH - y) * 12 + 100) % 360) : null,
  };
  // Große Szenen über den ganzen Vorhang: bewegte Fläche, wo es eine gibt, sonst das Zeichen auf dem Farbverlauf
  const GROSSE = { "🔥": "feuer", "✨": "sterne", "🌠": "sterne", "🌨️": "schnee", "🌸": "blueten", "🌇": "abend", "🌦️": "tropfen", "🌧️": "tropfen", "☔": "tropfen", "💦": "regen" };
  FLAECHEN.tropfen = fallen([[70, 140, 255], [130, 190, 255]], 7, 14);
  const hex = (s) => [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16));
  const zeichen = {}; // Zeichen -> Bildpunkte
  function punkte(z, breit = BREIT) {
    const name = z + breit;
    if (zeichen[name]) return zeichen[name];
    const gross = el("canvas", { width: breit * 6, height: HOCH * 6 }), klein = el("canvas", { width: breit, height: HOCH });
    const g = gross.getContext("2d"), k = klein.getContext("2d");
    g.font = `${breit > BREIT ? 124 : 104}px sans-serif`;
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.fillStyle = "#fff";
    g.fillText(z, gross.width / 2, gross.height / 2 + 6, gross.width);
    k.imageSmoothingQuality = "high";
    k.drawImage(gross, 0, 0, breit, HOCH);
    return zeichen[name] = k.getImageData(0, 0, breit, HOCH).data;
  }
  // Ein PNG in 40 x 26 Punkte
  async function punkteAus(b64) {
    const bild = new Image();
    bild.src = "data:image/png;base64," + b64;
    await bild.decode();
    const c = el("canvas", { width: 40, height: 26 }).getContext("2d");
    c.imageSmoothingEnabled = bild.width > 40;
    c.drawImage(bild, 0, 0, 40, 26);
    const d = c.getImageData(0, 0, 40, 26).data, px = new Uint8ClampedArray(40 * 26 * 3);
    for (let i = 0; i < 40 * 26; i++) px.set(d.subarray(i * 4, i * 4 + 3), i * 3);
    return [{ ms: 1000, px }];
  }
  function vorschau(bild) {
    const ruhig = matchMedia("(prefers-reduced-motion: reduce)").matches, P = 9, c = bild.getContext("2d");
    let teile = [], hell = 1, letzte = 0, gross = null, film = null;
    const farbe = (teil, x, y, t, w) => {
      if (!teil.an) return null;
      if (film) {
        let rest = (t * 1000) % film.reduce((s, b) => s + b.ms, 0), nr = 0;
        while (rest >= film[nr].ms && nr < film.length - 1) rest -= film[nr++].ms;
        const i = (y * 40 + Math.floor(x * 40 / w)) * 3;
        return film[nr].px.subarray(i, i + 3);
      }
      if (gross && !gross.e) return null; // das Bild wird noch geladen
      if (gross) {
        if (GROSSE[gross.e]) return FLAECHEN[GROSSE[gross.e]](x, y, t, w);
        const d = punkte(gross.e, w), i = (Math.max(0, Math.min(HOCH - 1, y + Math.round(Math.sin(t * 1.6)))) * w + x) * 4;
        if (d[i + 3] > 90) return [d[i], d[i + 1], d[i + 2]];
        const v = (x / w + y / HOCH) / 2 + 0.12 * Math.sin(t + x * 0.15), a = hex(gross.a), b = hex(gross.b);
        return a.map((f, n) => (f + (b[n] - f) * Math.max(0, Math.min(1, v))) * 0.75);
      }
      if (!teil.effekt) return teil.farbe;
      const m = motiv(teil.effekt);
      if (m?.[2]) return FLAECHEN[m[2]](x, y, t, w);
      if (!m) return bunt((x * 5 + y * 3 + t * 25) % 360, 0.3); // unbekannte Szene
      const d = punkte(m[1]), i = ((y + Math.round(Math.sin(t * 1.6))) * BREIT + x % BREIT) * 4;
      if (d[i + 3] > 90) return [d[i], d[i + 1], d[i + 2]];
      const z = zufall(x * 57 + y);
      return z > 0.95 ? [255, 255, 255].map((f) => f * 0.5 * Math.max(0, Math.sin(t * 2 + z * 900))) : null;
    };
    const malen = (ms) => {
      const w = teile.length * BREIT, t = ms / 1000;
      c.fillStyle = "#07090d";
      c.fillRect(0, 0, bild.width, bild.height);
      for (let x = 0; x < w; x++) for (let y = 0; y < HOCH; y++) {
        const f = farbe(teile[Math.floor(x / BREIT)], x, y, t, w);
        c.fillStyle = f && f[0] + f[1] + f[2] > 24 ? `rgb(${[...f].map((v) => Math.max(0, Math.min(255, v * hell)) | 0)})` : "#161c26";
        c.beginPath();
        c.arc((x + 0.5) * P, (y + 0.5) * P, P * 0.36, 0, 7);
        c.fill();
      }
    };
    const lauf = (ms) => {
      if (!bild.isConnected) return;
      if (ms - letzte > 80) { letzte = ms; malen(ms); }
      requestAnimationFrame(lauf);
    };
    return (neu, prozent, szene, bilder) => {
      film = bilder;
      const erst = !teile.length;
      gross = szene;
      teile = neu;
      hell = 0.55 + 0.45 * (prozent ?? 100) / 100; // auch dunkel gestellt soll man noch etwas erkennen
      if (bild.width !== neu.length * BREIT * P) { bild.width = neu.length * BREIT * P; bild.height = HOCH * P; }
      if (ruhig) malen(1000);
      else if (erst) requestAnimationFrame(lauf);
    };
  }

  function vorhangBauen(main) {
    const bild = el("canvas", { className: "vorschau", role: "img" }), zeigen = vorschau(bild);
    const titel = el("h2"), hinweis = el("p"), feld = el("div", { className: "szenen" });
    const an = el("button", { type: "button", textContent: "An", onclick: () => los({ an: true }) }), ab = el("button", { type: "button", textContent: "Aus", onclick: () => los({ an: false }) });
    const wert = el("b"), regler = el("input", { type: "range", min: 1, max: 100, "aria-label": "Helligkeit",
      oninput: () => { wert.textContent = regler.value + " %"; }, onchange: () => los({ hell: Number(regler.value) }) });
    const bedienung = el("div", { className: "schalten" }, el("div", { className: "anaus" }, an, ab), el("label", {}, el("span", {}, "Helligkeit ", wert), regler));
    const zahlFans = el("small");
    const fans = el("button", { type: "button", className: "kachel", hidden: true, onclick: () => gehe("designs") }, el("span", { className: "bild" }, symbol("stern")), el("b", { textContent: "Fan-Designs" }), zahlFans);
    main.append(el("div", { className: "spalte vorhang" }, el("section", { className: "karte" }, el("div", { className: "kopfzeile" }, titel, el("small", { textContent: "Vorschau" })), bild, hinweis, bedienung),
      fans,
      el("button", { type: "button", className: "kachel", onclick: () => gehe("designer") }, el("span", { className: "bild" }, symbol("stift")), el("b", { textContent: "Eigene Bilder" }), el("small", { textContent: "Selbst malen und animieren" })), feld));
    const offen = new Set(); // aufgeklappte Gruppen
    let gruppen = "", arbeit = false, danach = null;
    async function los(befehl, knopf) {
      if (arbeit) { danach = [befehl, knopf]; return; } // der letzte Wunsch zählt
      arbeit = true;
      main.setAttribute("aria-busy", "true");
      knopf?.classList.add("laeuft");
      try {
        const { ok, status, d } = await ruf("vorhang", befehl);
        if (status === 401) return login("Bitte neu anmelden.");
        if (status === 403) return gehe("start");
        sagen(ok ? "" : d.fehler || "Der Lichtvorhang hat nicht reagiert.");
        if (ok) malen(d);
        // Der Vorhang meldet seinen neuen Stand erst kurz danach
        setTimeout(async () => { try { const r = await ruf("vorhang"); if (r.ok && bild.isConnected && !arbeit) malen(r.d); } catch { /* die nächste Runde holt es nach */ } }, 2500);
      } catch {
        sagen("Keine Verbindung. Bitte nochmal versuchen.");
      } finally {
        arbeit = false;
        main.removeAttribute("aria-busy");
        knopf?.classList.remove("laeuft");
        const naechster = danach;
        danach = null;
        if (naechster && bild.isConnected) los(...naechster);
      }
    }
    // Fan-Designs und eigene Bilder: ihre echten Punkte einmal holen
    const geholt = {};
    function bilderVon(g) {
      const k = g?.design ? "d" + g.design : g?.entwurf ? "e" + g.entwurf : "";
      if (!k) return null;
      if (!(k in geholt)) {
        geholt[k] = null;
        (g.design ? ruf("designs", { aktion: "bilder", nrn: [g.design] }).then((r) => punkteAus(r.d.bilder[g.design]))
          : ruf("designer", { aktion: "lesen", id: g.entwurf }).then((r) => r.d.entwurf.bilder.map((b) => ({ ms: b.ms, px: Uint8ClampedArray.from(atob(b.rgb), (c) => c.charCodeAt(0)) }))))
          .then((b) => { geholt[k] = b; if (letzter) malen(letzter); }).catch(() => { delete geholt[k]; });
      }
      return geholt[k];
    }
    let letzter = null;
    function malen(d) {
      letzter = d;
      const namen = d.gross ? [d.gross.name] : [...new Set(d.teile.map((t) => t.name).filter(Boolean))], fremd = !d.gross && d.teile.some((t) => t.an && t.effekt && !motiv(t.effekt));
      titel.textContent = !d.da ? "Nicht erreichbar" : !d.an ? "Aus" : namen.join(" & ") || "Eine Farbe";
      bild.setAttribute("aria-label", "Vorschau: " + titel.textContent);
      hinweis.textContent = !d.da ? "Der Lichtvorhang meldet sich gerade nicht. Vielleicht ist er ohne Strom oder WLAN."
        : (d.teile.some((t) => !t.da) ? "Eine Hälfte meldet sich gerade nicht. " : "") + (fremd ? "Für diese Szene gibt es noch kein eigenes Bild." : `${d.gross?.design || d.gross?.entwurf ? "" : "Nachgezeichnet, in echt sieht es etwas anders aus. "}Was in der Govee-App gestartet wurde, fehlt hier manchmal.`);
      zeigen(d.teile, d.hell, d.gross, bilderVon(d.gross));
      an.setAttribute("aria-pressed", d.an);
      ab.setAttribute("aria-pressed", d.da && !d.an);
      for (const x of bedienung.querySelectorAll("button, input")) x.disabled = !d.da;
      if (document.activeElement !== regler || !regler.matches(":active")) { regler.value = d.hell ?? 100; wert.textContent = d.hell == null ? "" : d.hell + " %"; }
      fans.hidden = !d.designs;
      zahlFans.textContent = `${d.designs} Bilder und Animationen`;
      const stand = JSON.stringify(d.gruppen);
      if (stand !== gruppen) {
        gruppen = stand;
        const knopf = (k) => {
          const s = k.gross, b = el("button", { type: "button", className: k.effekte.length > 1 ? "paar" : "", "data-szene": s ? "gross:" + s.id : JSON.stringify(k.effekte), onclick: () => los({ knopf: k.id }, b) },
            k.farbe ? el("i", { style: `background:rgb(${k.farbe.join()})` })
              : s ? el("span", { className: "farbbild", "aria-hidden": "true", style: `background:linear-gradient(135deg,${s.a},${s.b})`, textContent: s.e })
                : el("span", { "aria-hidden": "true", textContent: k.effekte.map((e) => motiv(e)?.[1] || "✨").join("") }), k.name);
          if (!s || k.herz == null) return b;
          return el("div", { className: "mitherz" }, b, el("button", { type: "button", className: "herz", "aria-pressed": k.herz, "aria-label": `${k.name} als Liebling`, onclick: () => los({ herz: { k: s.k, an: !k.herz } }) }, symbol("herz")));
        };
        // Farben und Lieblinge stehen offen da, die Themen mit vielen Szenen zum Aufklappen
        const lang = (g) => g.knoepfe.length > 6 && g.knoepfe[0].gross && !g.lieblinge;
        feld.replaceChildren(...d.gruppen.map((g) => {
          const innen = el("div", {}, ...(g.knoepfe.length ? g.knoepfe.map(knopf) : [el("p", { textContent: "Noch keine. Tippe bei einer Szene auf das Herz." })]));
          if (!lang(g)) return el("section", {}, el("h2", { textContent: g.titel }), innen);
          return el("details", { open: offen.has(g.titel), ontoggle: (e) => e.target.open ? offen.add(g.titel) : offen.delete(g.titel) },
            el("summary", {}, el("h2", { textContent: g.titel }), el("small", { textContent: `${g.knoepfe.length} Szenen` })), innen);
        }));
      }
      const laeuft = d.teile.map((t) => t.an ? t.effekt : ""), alle = JSON.stringify(laeuft), eine = laeuft[0] && new Set(laeuft).size === 1 ? JSON.stringify([laeuft[0]]) : "";
      for (const b of feld.querySelectorAll("button")) {
        const s = b.dataset.szene;
        if (s) b.setAttribute("aria-pressed", d.gross ? d.an && s === "gross:" + d.gross.id : s !== "[]" && laeuft.every(Boolean) && (s === alle || s === eine));
        b.disabled = s != null && !d.da;
      }
    }
    return (d) => { if (!arbeit) malen(d); };
  }

  // Unterseiten des Lichtvorhangs. Was sie können, steht in designer.js und designs.js
  function designerBauen(main) { return unterBauen(main, "designer", "Eigene Bilder"); }
  function designsBauen(main) { return unterBauen(main, "designs", "Fan-Designs"); }
  function unterBauen(main, was, titel) {
    const feld = el("kira-" + was);
    feld.api = async (befehl) => {
      const { ok, status, d } = await ruf(was, befehl);
      if (status === 401) login("Bitte neu anmelden.");
      if (!ok) throw new Error(d.fehler || "Das hat nicht geklappt.");
      return d;
    };
    main.append(el("div", { className: "designer" }, el("div", { className: "kopfzeile" }, el("h2", { textContent: titel }), el("button", { type: "button", className: "leicht", textContent: "Zum Lichtvorhang", onclick: () => gehe("vorhang") })), feld));
    return () => {};
  }

  function listenBauen(main) {
    const feld = el("div", { className: "karten" });
    main.append(feld);
    return ({ listen }) => feld.replaceChildren(...(listen.length ? listen.map((l) => el("section", { className: "karte" }, el("h2", { textContent: l.name }),
      l.punkte.length ? el("ul", { className: "punkte" }, ...l.punkte.map((p) => el("li", { textContent: p }))) : el("p", { textContent: "Nichts offen." }))) : [leer("Noch keine Liste ausgewählt.")]));
  }

  // ----- Eigene Unterseiten
  function unterseiteBauen(main, id) {
    const feld = el("div", { className: "spalte" });
    main.append(feld);
    let stand = "", neu = [];
    const wert = (w) => w.art === "zahl" ? `${Number(w.wert).toLocaleString("de-DE", { maximumFractionDigits: 2 })} ${w.einheit}`
      : w.art === "zeit" ? `${tagName(datum(w.wert))}, ${uhr(datum(w.wert))}` : `${w.wert} ${w.einheit}`;
    // Je Baustein: Aufbau und, wenn sich etwas ändern kann, was bei neuen Daten passiert
    const bauen = {
      text: (b) => [el("p", { className: "text", textContent: b.text })],
      bild: (b) => [el("img", { className: "foto", src: `/api/${id}/${b.nr}?v=${b.bild}`, alt: b.titel, loading: "lazy" })],
      link: (b) => [el("a", { className: "haupt knopf", href: b.url, ...(b.url.startsWith("https:") ? { target: "_blank", rel: "noopener noreferrer" } : {}) }, b.titel || b.url.replace(/^(https:\/\/|tel:|mailto:)/, ""))],
      werte: () => {
        const liste = el("ul", { className: "daten" });
        return [liste, (b) => liste.replaceChildren(...(b.werte.length ? b.werte.map((w) => el("li", {}, el("span", { textContent: w.name }), el("b", { textContent: wert(w).trim() }))) : [leer("Keine Daten.")]))];
      },
      karte: () => {
        const kasten = el("div", { className: "kartenfeld" });
        let karte, ebene, gepasst = false;
        return [kasten, (b) => {
          if (!karte) { karte = karteBauen(kasten); ebene = L.layerGroup().addTo(karte); }
          ebene.clearLayers();
          b.orte.forEach((o, i) => marke(ebene, o.ort, o.name, FARBEN[i % FARBEN.length]));
          if (!gepasst && b.orte.length) { gepasst = true; einpassen(karte, b.orte.map((o) => o.ort)); }
        }];
      },
      kamera: (b) => {
        const bild = el("img", { className: "foto", alt: b.titel || "Kamera", onerror: () => { bild.hidden = true; weg.hidden = false; }, onload: () => { bild.hidden = false; weg.hidden = true; } });
        const weg = el("p", { textContent: "Die Kamera liefert gerade kein Bild.", hidden: true });
        return [el("div", {}, bild, weg), () => { bild.src = `/api/${id}/${b.nr}?t=${Date.now()}`; }];
      },
    };
    return ({ bausteine }) => {
      const jetzt = JSON.stringify(bausteine.map(({ werte, orte, ...fest }) => fest));
      if (jetzt !== stand) {
        stand = jetzt;
        const teile = bausteine.map((b) => bauen[b.art](b));
        neu = teile.map((t) => t[1]);
        feld.replaceChildren(...teile.map((t, i) => el("section", { className: "karte" }, bausteine[i].titel && bausteine[i].art !== "link" ? el("h2", { textContent: bausteine[i].titel }) : null, t[0])));
        if (!bausteine.length) feld.append(leer("Hier steht noch nichts."));
      }
      bausteine.forEach((b, i) => neu[i]?.(b));
    };
  }

  // ----- Karten
  function karteBauen(feld) {
    const karte = L.map(feld).setView([51.2, 10.4], 6);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap" }).addTo(karte);
    return karte;
  }
  function marke(ebene, ort, name, farbe, sos = false) {
    L.circleMarker(ort, { radius: sos ? 12 : 9, weight: 3, color: "#fff", fillColor: farbe, fillOpacity: 1 }).addTo(ebene)
      .bindTooltip(((sos ? "SOS " : "") + name).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]),
        { permanent: true, direction: "top", offset: [0, -10], className: "schild" + (sos ? " sos" : "") });
  }
  const einpassen = (karte, orte) => orte.length === 1 ? karte.setView(orte[0], 15) : karte.fitBounds(L.latLngBounds(orte).pad(0.3));

  // ----- Live-Karte
  function liveBauen(main) {
    const feld = el("div", { id: "karte" }), liste = el("div", { className: "liste" });
    main.append(el("div", { className: "live" }, feld, liste));
    const karte = karteBauen(feld);
    const ebene = L.layerGroup().addTo(karte);
    const ohneWeg = new Set();
    let gepasst = false, letzte;
    const malen = ({ jetzt, geraete, fehler }) => {
      letzte = { jetzt, geraete, fehler };
      ebene.clearLayers();
      const orte = [];
      liste.replaceChildren(...geraete.map((g, i) => {
        const sos = typeof g.sos === "string", farbe = sos ? "#dc2626" : FARBEN[i % FARBEN.length];
        if (g.ort) {
          orte.push(g.ort);
          if (g.weg?.length > 1 && !ohneWeg.has(g.name)) L.polyline(g.weg, { color: farbe, weight: 4, opacity: 0.6 }).addTo(ebene);
          marke(ebene, g.ort, g.name, farbe, sos);
        }
        const punkt = el("span", { className: "punkt" });
        if (g.ort) punkt.style.background = farbe;
        const zeile = [g.ort ? vor(jetzt - g.zeit) : "Noch keine Position", g.akku != null ? `Akku ${g.akku} %` : ""].filter(Boolean).join(" · ");
        const wo = g.ort?.map((n) => n.toFixed(5)).join(","), karten = "https://www.google.com/maps/search/?api=1&query=" + wo;
        const text = `${sos ? "SOS! " : ""}Standort ${g.name} (${g.ort ? vor(jetzt - g.zeit) : ""}): ${karten}`;
        const link = (name, href) => el("a", { href, target: "_blank", rel: "noopener noreferrer", textContent: name });
        const tun = g.ort ? el("div", { className: "tun" }, g.weg?.length > 1 ? el("button", { type: "button", textContent: "Weg", "aria-pressed": String(!ohneWeg.has(g.name)),
          onclick: () => { ohneWeg.delete(g.name) || ohneWeg.add(g.name); malen(letzte); } }) : null,
        link("Google Maps", karten), link("WhatsApp", "https://wa.me/?text=" + encodeURIComponent(text)), link("E-Mail", `mailto:?subject=${encodeURIComponent("Standort " + g.name)}&body=${encodeURIComponent(text)}`)) : null;
        return el("div", { className: "eintrag" + (sos ? " sos" : "") }, el("button", { type: "button", disabled: !g.ort, onclick: () => karte.setView(g.ort, Math.max(karte.getZoom(), 15)) },
          punkt, el("b", { textContent: g.name }), sos ? el("small", { textContent: "SOS" + (g.sos ? ": " + g.sos : "") }) : null, el("small", { textContent: zeile })), tun);
      }));
      if (!geraete.length) liste.append(el("p", { className: "leer", textContent: fehler || "Hier ist noch nichts freigegeben." }));
      if (!gepasst && orte.length) {
        gepasst = true;
        einpassen(karte, orte);
      }
    };
    return malen;
  }

  // ----- Bestandsliste: Vorräte und Einkaufsliste aus Grocy
  function bestandBauen(main) {
    let daten = null, tab = "vorrat", filter = "alle", wort = "", offen = 0, stand = "", arbeit = Promise.resolve(), wartet = 0;
    const suche = el("input", { type: "search", placeholder: "Suchen", "aria-label": "Vorräte durchsuchen", oninput: () => { wort = suche.value.trim().toLowerCase(); malen(); } });
    const reiter = (id, titel) => el("button", { type: "button", role: "tab", textContent: titel, onclick: () => { tab = id; malen(); } });
    const vorrat = reiter("vorrat", "Vorrat"), einkauf = reiter("einkauf", "Einkaufsliste");
    const filterZeile = el("div", { className: "chips", role: "group", "aria-label": "Filter" }), feld = el("div", { className: "bestandfeld" });
    const neu = el("input", { placeholder: "Etwas aufschreiben", "aria-label": "Auf die Einkaufsliste schreiben", maxLength: 200, enterKeyHint: "done" });
    const zettel = el("form", { className: "zettel", onsubmit: async (e) => {
      e.preventDefault();
      if (neu.value.trim() && await los({ aktion: "notiz", text: neu.value })) neu.value = "";
    } }, neu, el("button", { className: "haupt", textContent: "Aufschreiben" }));
    const toast = el("div", { className: "bestandtoast", role: "status", hidden: true });
    const ganz = el("button", { type: "button", className: "leicht ganz", textContent: "Vollständiges Grocy öffnen", onclick: () => gehe("grocyapp") });
    main.append(el("div", { className: "bestand" }, el("div", { className: "anaus", role: "tablist" }, vorrat, einkauf), suche, filterZeile, zettel, feld, ganz), toast);

    let toastUhr = 0;
    function melden(text, buchung) {
      clearTimeout(toastUhr);
      toast.replaceChildren(el("span", { textContent: text }), ...(buchung ? [el("button", { type: "button", textContent: "Rückgängig", onclick: () => los({ aktion: "zurueck", buchung }, "Rückgängig gemacht") })] : []));
      toast.hidden = false;
      toastUhr = setTimeout(() => { toast.hidden = true; }, buchung ? 7000 : 3000);
    }
    // Buchungen laufen nacheinander, damit schnelles Tippen richtig zählt
    function los(befehl, text) {
      wartet++;
      const lauf = arbeit.then(async () => {
        try {
          const { ok, status, d } = await ruf("grocy", befehl);
          if (status === 401) { login("Bitte neu anmelden."); return false; }
          if (status === 403) { gehe("start"); return false; }
          sagen(ok ? "" : d.fehler || "Das hat nicht geklappt.");
          if (!ok) return false;
          daten = d;
          if (text) melden(text, befehl.aktion === "zurueck" ? null : d.buchung);
          return true;
        } catch {
          sagen("Keine Verbindung. Bitte nochmal versuchen.");
          return false;
        } finally {
          wartet--;
          if (feld.isConnected) malen();
        }
      });
      arbeit = lauf;
      return lauf;
    }

    const mit = (n, [eine, viele]) => `${n.toLocaleString("de-DE", { maximumFractionDigits: 2 })} ${n === 1 ? eine : viele}`.trim();
    const tage = (p) => p.bis ? Math.round((datum(p.bis) - datum(daten.heute)) / TAG) : null;
    function frist(p) {
      const n = tage(p);
      if (n == null) return null;
      if (n < 0) return [p.verbrauch ? "schlecht" : "warn", p.verbrauch ? "Abgelaufen" : "Mindesthaltbarkeit vorbei"];
      return [n <= 7 ? "warn" : "", n === 0 ? "Noch heute" : n === 1 ? "Noch bis morgen" : n <= 7 ? `Noch ${n} Tage` : "Bis " + datum(p.bis).toLocaleDateString("de-DE", { day: "numeric", month: "short", year: "numeric" })];
    }
    const FILTER = {
      alle: ["Alles da", (p) => p.menge > 0], bald: ["Bald aufbrauchen", (p) => p.menge > 0 && p.bis && tage(p) <= 7],
      knapp: ["Wird knapp", (p) => p.knapp > 0], leer: ["Nicht da", (p) => !p.menge],
    };
    const passt = (p) => filter in FILTER ? FILTER[filter][1](p) : p.menge > 0 && p.orte.includes(filter);

    function produkt(p) {
      const f = frist(p), auf = offen === p.id, menge = Math.min(p.schritt, p.menge);
      const marken = [f && el("span", { className: "marke " + f[0], textContent: f[1] }), p.offen ? el("span", { className: "marke", textContent: p.offen === p.menge ? "Offen" : `${mit(p.offen, ["", ""])} offen` }) : null,
        p.knapp ? el("span", { className: "marke warn", textContent: "Wird knapp" }) : null, p.liste ? el("span", { className: "marke gut", textContent: "Auf der Einkaufsliste" }) : null].filter(Boolean);
      const zeile = el("li", { className: "produkt" + (p.menge ? "" : " leerstand") },
        el("button", { type: "button", className: "wer", "aria-expanded": auf, onclick: () => { offen = auf ? 0 : p.id; malen(); feld.querySelector(`[data-id="${p.id}"]`)?.focus(); }, "data-id": p.id },
          el("b", { textContent: p.name }), el("small", { textContent: p.menge ? mit(p.menge, p.einheit) : "Nicht da" }), marken.length ? el("span", { className: "marken" }, ...marken) : null),
        p.nurlesen ? null : el("div", { className: "stufen" },
          el("button", { type: "button", disabled: !p.menge, "aria-label": `${mit(menge || p.schritt, p.einheit)} ${p.name} verbrauchen`, textContent: "−", onclick: () => los({ aktion: "nehmen", id: p.id, menge }, `${p.name}: ${mit(menge, p.einheit)} verbraucht`) }),
          el("button", { type: "button", "aria-label": `${mit(p.schritt, p.einheit)} ${p.name} dazulegen`, textContent: "+", onclick: () => los({ aktion: "dazu", id: p.id, menge: p.schritt }, `${p.name}: ${mit(p.schritt, p.einheit)} dazugelegt`) })));
      if (auf) zeile.append(mehr(p));
      return zeile;
    }
    // Aufgeklappt: genaue Menge, Datum und was seltener gebraucht wird
    function mehr(p) {
      const wieviel = el("input", { type: "number", inputMode: "decimal", min: 0, step: "any", value: p.schritt }), bis = el("input", { type: "date", min: daten.heute });
      const zahlVon = () => { const n = Number(wieviel.value); if (n > 0) return n; wieviel.focus(); return 0; };
      const tun = (titel, mach, aus) => el("button", { type: "button", className: "leicht", textContent: titel, disabled: !!aus, onclick: () => { const n = zahlVon(); if (n) mach(n); } });
      if (p.nurlesen) return el("p", { className: "mehr", textContent: "Dieses Produkt wird mit Behälter gewogen. Das geht nur in Grocy selbst." });
      return el("div", { className: "mehr" }, el("div", { className: "zwei" }, el("label", {}, `Menge${p.einheit[1] ? " in " + p.einheit[1] : ""}`, wieviel), el("label", {}, "Neues haltbar bis", bis)),
        el("div", { className: "knoepfe" },
          tun("Dazulegen", (n) => los({ aktion: "dazu", id: p.id, menge: n, bis: bis.value }, `${p.name}: ${mit(n, p.einheit)} dazugelegt`)),
          tun("Verbrauchen", (n) => los({ aktion: "nehmen", id: p.id, menge: n }, `${p.name}: ${mit(n, p.einheit)} verbraucht`), !p.menge),
          p.auf ? tun("Öffnen", (n) => los({ aktion: "oeffnen", id: p.id, menge: n }, `${p.name}: ${mit(n, p.einheit)} geöffnet`), p.menge <= p.offen) : null,
          tun("Weggeworfen", (n) => los({ aktion: "nehmen", id: p.id, menge: n, verdorben: true }, `${p.name}: ${mit(n, p.einheit)} weggeworfen`), !p.menge),
          tun("Auf die Einkaufsliste", (n) => los({ aktion: "einkaufen", id: p.id, menge: n }, `${p.name} steht auf der Einkaufsliste`))),
        p.gruppe ? el("small", { textContent: p.gruppe }) : null);
    }

    function vorratMalen() {
      const chips = [...Object.entries(FILTER).map(([id, [titel, f]]) => [id, titel, daten.produkte.filter(f).length]),
        ...daten.orte.map((o) => [o.id, o.name, daten.produkte.filter((p) => p.menge && p.orte.includes(o.id)).length])].filter(([id, , n]) => n || id === "alle" || id === filter);
      const weg = filterZeile.scrollLeft;
      filterZeile.replaceChildren(...chips.map(([id, titel, n]) => el("button", { type: "button", className: id === "bald" || id === "knapp" ? "warn" : "", "aria-pressed": id === filter, onclick: () => { filter = id; malen(); } }, titel, el("small", { textContent: n }))));
      filterZeile.scrollLeft = weg;
      // Die Suche geht über alles, auch über Dinge, die gerade nicht da sind
      const liste = daten.produkte.filter((p) => wort ? `${p.name} ${p.gruppe}`.toLowerCase().includes(wort) : passt(p));
      const gruppen = new Map(daten.orte.map((o) => [o.id, []]));
      for (const p of liste) gruppen.get(typeof filter === "number" && p.orte.includes(filter) ? filter : p.orte[0])?.push(p);
      const teile = [...gruppen].filter(([, l]) => l.length).map(([id, l]) => el("section", {}, el("h2", {}, daten.orte.find((o) => o.id === id).name, el("small", { textContent: l.length })),
        el("ul", {}, ...l.sort((a, b) => (a.bis || "9").localeCompare(b.bis || "9")).map(produkt))));
      if (filter === "knapp" && !wort && liste.some((p) => !p.liste)) teile.unshift(el("button", { type: "button", className: "haupt", textContent: "Alles Knappe auf die Einkaufsliste", onclick: () => los({ aktion: "knappes" }, "Steht auf der Einkaufsliste") }));
      feld.replaceChildren(...(teile.length ? teile : [leer(wort ? `Nichts gefunden für „${suche.value.trim()}“.` : "Hier ist gerade nichts.")]));
    }
    function einkaufMalen() {
      const punkt = (e) => el("li", {}, el("button", { type: "button", className: "haken", role: "checkbox", "aria-checked": e.fertig, onclick: () => { e.fertig = !e.fertig; los({ aktion: "abhaken", id: e.id, fertig: e.fertig }); malen(); } },
        el("i", { "aria-hidden": "true" }), el("span", {}, e.name, e.notiz ? el("small", { textContent: e.notiz }) : null), e.menge ? el("b", { textContent: mit(e.menge, e.einheit) }) : null));
      const da = daten.einkauf.filter((e) => !e.fertig), fertig = daten.einkauf.filter((e) => e.fertig);
      feld.replaceChildren(da.length ? el("ul", { className: "einkauf" }, ...da.map(punkt)) : leer(fertig.length ? "Alles eingekauft." : "Die Einkaufsliste ist leer."),
        ...(fertig.length ? [el("section", {}, el("h2", {}, "Erledigt", el("small", { textContent: fertig.length })), el("ul", { className: "einkauf" }, ...fertig.map(punkt)),
          el("button", { type: "button", className: "leicht", textContent: "Erledigtes entfernen", onclick: () => los({ aktion: "aufraeumen" }, "Erledigtes entfernt") }))] : []));
    }
    function malen() {
      if (!daten) return;
      for (const [b, id] of [[vorrat, "vorrat"], [einkauf, "einkauf"]]) { b.setAttribute("aria-selected", id === tab); b.setAttribute("aria-pressed", id === tab); }
      ganz.hidden = !daten.pfad;
      const geht = !!daten.produkte, n = geht ? daten.einkauf.filter((e) => !e.fertig).length : 0;
      einkauf.textContent = "Einkaufsliste" + (n ? ` (${n})` : "");
      suche.hidden = filterZeile.hidden = !geht || tab !== "vorrat";
      zettel.hidden = !geht || tab !== "einkauf";
      if (!geht) feld.replaceChildren(leer(daten.fehler || "Die Bestandsliste ist gerade nicht erreichbar."));
      else if (tab === "vorrat") vorratMalen();
      else einkaufMalen();
    }
    return (d) => {
      const jetzt = JSON.stringify(d);
      if (wartet || jetzt === stand || feld.querySelector(".mehr")) return; // nicht umbauen, während jemand etwas einträgt
      stand = jetzt;
      daten = d;
      malen();
    };
  }

  // ----- Das vollständige Grocy, die echte App aus Home Assistant
  function grocyBauen(main) {
    let da = "";
    const feld = el("div", { className: "appfeld" });
    main.append(el("div", { className: "kopfzeile appkopf" }, el("h2", { textContent: "Grocy" }), el("button", { type: "button", className: "leicht", textContent: "Zur Bestandsliste", onclick: () => gehe("grocy") })), feld);
    return ({ pfad, fehler }) => {
      if (pfad && pfad === da) return; // nicht neu laden, während jemand etwas einträgt
      da = pfad || "";
      feld.replaceChildren(pfad ? el("iframe", { className: "app", src: pfad, title: "Grocy", allow: "camera" }) : leer(fehler));
    };
  }

  // ----- Geräte
  function geraeteBauen(main) {
    const feld = el("div", { className: "karten" });
    main.append(feld);
    return ({ geraete }) => {
      feld.replaceChildren(...geraete.map((g) => {
        const k = el("section", { className: "karte" }, el("h2", { textContent: g.name }), el("p", { textContent: g.modell || "ThinkKira" }),
          el("div", { className: "werte" },
            el("span", { className: g.online ? "an" : "aus", textContent: g.online ? "Verbunden" : g.online === false ? "Nicht zu Hause erreichbar" : "Unterwegs" }),
            el("span", { textContent: g.akku == null ? "" : `${g.laedt ? "Lädt " : ""}${g.akku} %` })));
        if (g.akku != null) {
          const i = el("i", { className: g.akku < 20 ? "wenig" : "" });
          i.style.width = g.akku + "%";
          k.append(el("div", { className: "balken" }, i));
        }
        return k;
      }));
      if (!geraete.length) feld.append(el("p", { className: "leer", textContent: "Für dich ist noch kein Gerät freigegeben." }));
    };
  }

  ruf("ich").then(({ ok, d }) => ok ? start(d) : login()).catch(() => login("Keine Verbindung."));
})();
