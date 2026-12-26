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
    gehe(art(wunsch) && ich.seiten.some((s) => s.id === wunsch) ? wunsch : "start");
  }

  function sagen(text) {
    meldung.textContent = text;
    meldung.hidden = !text;
  }

  let gehe = () => {}, menue = () => {};
  const SEITEN = {
    start: { sek: 60, bauen: startBauen }, live: { sek: 15, bauen: liveBauen }, geraete: { sek: 30, bauen: geraeteBauen },
    auto: { sek: 30, bauen: liveBauen }, grocy: { sek: 60, bauen: grocyBauen },
    wetter: { sek: 300, bauen: wetterBauen }, familie: { sek: 60, bauen: familieBauen }, raeume: { sek: 60, bauen: raeumeBauen },
    kalender: { sek: 300, bauen: kalenderBauen }, listen: { sek: 60, bauen: listenBauen },
  };
  // Selbst angelegte Live-Seiten heißen „lp-…“ und sehen aus wie die Live-Karte, eigene Unterseiten heißen „us-…“
  const UNTERSEITE = { sek: 30, bauen: (main) => unterseiteBauen(main, seite) };
  const art = (id) => id.startsWith("lp-") ? SEITEN.live : id.startsWith("us-") ? UNTERSEITE : Object.hasOwn(SEITEN, id) ? SEITEN[id] : null;
  function zeigen(id, main, nav) {
    clearInterval(takt);
    const nr = ++aufbau;
    seite = id;
    history.replaceState(null, "", "#" + id);
    for (const b of nav.children) b.dataset.seite === id ? b.setAttribute("aria-current", "page") : b.setAttribute("aria-current", "false");
    nav.querySelector("[aria-current=page]")?.scrollIntoView({ block: "nearest", inline: "center" });
    document.body.classList.toggle("fest", art(id).bauen === liveBauen || id === "grocy");
    main.replaceChildren();
    const malen = art(id).bauen(main);
    const laden = async () => {
      if (document.hidden) return;
      try {
        const { ok, status, d } = await ruf(id);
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
    if (id === "auto") return `${k.zahl} von ${k.alle} auf der Karte`;
    if (id === "grocy") return "Vorräte und Einkauf in Grocy";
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
        const zeile = [g.ort ? vor(jetzt - g.zeit) : "Noch keine Position", g.tempo, g.akku != null ? `Akku ${g.akku} %` : "", g.adresse].filter(Boolean).join(" · ");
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

  // ----- Grocy, die echte App aus Home Assistant
  function grocyBauen(main) {
    let da = "";
    return ({ pfad, fehler }) => {
      if (pfad && pfad === da) return; // nicht neu laden, während jemand etwas einträgt
      da = pfad || "";
      main.replaceChildren(pfad ? el("iframe", { className: "app", src: pfad, title: "Bestandsliste", allow: "camera" }) : leer(fehler));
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
