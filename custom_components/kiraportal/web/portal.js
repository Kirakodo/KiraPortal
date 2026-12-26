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
      el("p", { textContent: "Anmelden wie in Home Assistant" }),
      el("label", {}, "Name", name), el("label", {}, "Passwort", pw), codeZeile, fehler, knopf);
    app.replaceChildren(el("div", { className: "login" }, form));
    name.focus();
  }

  // ----- Rahmen
  const meldung = el("div", { className: "meldung", role: "status", hidden: true });
  function start(profil) {
    ich = profil;
    const main = el("main");
    const nav = el("nav", { hidden: ich.seiten.length < 2 }, ...ich.seiten.map((s) =>
      el("button", { type: "button", textContent: s.titel, "data-seite": s.id, onclick: () => zeigen(s.id, main, nav) })));
    app.replaceChildren(
      el("header", {}, el("img", { src: "/logo.svg", alt: "" }), el("h1", { textContent: "KiraPortal" }), el("span", { textContent: ich.name }),
        el("button", { type: "button", className: "leicht", textContent: "Abmelden", onclick: async () => {
          try { await ruf("abmelden", {}); login(); } catch { sagen("Keine Verbindung. Du bist noch angemeldet."); }
        } })),
      meldung, main, nav);
    const wunsch = location.hash.slice(1);
    zeigen(ich.seiten.some((s) => s.id === wunsch) ? wunsch : ich.seiten[0].id, main, nav);
  }

  function sagen(text) {
    meldung.textContent = text;
    meldung.hidden = !text;
  }

  const SEITEN = { live: { sek: 15, bauen: liveBauen }, geraete: { sek: 30, bauen: geraeteBauen } };
  function zeigen(id, main, nav) {
    clearInterval(takt);
    const nr = ++aufbau;
    seite = id;
    history.replaceState(null, "", "#" + id);
    for (const b of nav.children) b.dataset.seite === id ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current");
    document.body.classList.toggle("fest", id === "live");
    main.replaceChildren();
    const malen = SEITEN[id].bauen(main);
    const laden = async () => {
      if (document.hidden) return;
      try {
        const { ok, status, d } = await ruf(id);
        if (nr !== aufbau) return;
        if (status === 401) return login("Bitte neu anmelden.");
        if (status === 403) return location.reload(); // Freigabe hat sich geändert
        sagen(ok ? "" : "Die Daten sind gerade nicht abrufbar.");
        if (ok) malen(d);
      } catch {
        if (nr === aufbau) sagen("Keine Verbindung. Der letzte Stand bleibt stehen.");
      }
    };
    laden();
    takt = setInterval(laden, SEITEN[id].sek * 1000);
    document.onvisibilitychange = () => { if (!document.hidden && ich) laden(); };
  }

  const vor = (s) => s < 90 ? "gerade eben" : s < 5400 ? `vor ${Math.round(s / 60)} Min.` : s < 129600 ? `vor ${Math.round(s / 3600)} Std.` : `vor ${Math.round(s / 86400)} Tagen`;

  // ----- Live-Karte
  function liveBauen(main) {
    const feld = el("div", { id: "karte" }), liste = el("div", { className: "liste" });
    main.append(el("div", { className: "live" }, feld, liste));
    const karte = L.map(feld).setView([51.2, 10.4], 6);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap" }).addTo(karte);
    const ebene = L.layerGroup().addTo(karte);
    let gepasst = false;
    return ({ jetzt, geraete }) => {
      ebene.clearLayers();
      const orte = [];
      liste.replaceChildren(...geraete.map((g, i) => {
        const sos = typeof g.sos === "string", farbe = sos ? "#dc2626" : FARBEN[i % FARBEN.length];
        if (g.ort) {
          orte.push(g.ort);
          L.circleMarker(g.ort, { radius: sos ? 12 : 9, weight: 3, color: "#fff", fillColor: farbe, fillOpacity: 1 }).addTo(ebene)
            .bindTooltip(((sos ? "SOS " : "") + g.name).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]),
              { permanent: true, direction: "top", offset: [0, -10], className: "schild" + (sos ? " sos" : "") });
        }
        const punkt = el("span", { className: "punkt" });
        if (g.ort) punkt.style.background = farbe;
        const zeile = [g.ort ? vor(jetzt - g.zeit) : "Noch keine Position", g.akku != null ? `Akku ${g.akku} %` : ""].filter(Boolean).join(" · ");
        return el("button", { type: "button", className: sos ? "sos" : "", disabled: !g.ort, onclick: () => karte.setView(g.ort, Math.max(karte.getZoom(), 15)) },
          punkt, el("b", { textContent: g.name }), sos ? el("small", { textContent: "SOS" + (g.sos ? ": " + g.sos : "") }) : null, el("small", { textContent: zeile }));
      }));
      if (!geraete.length) liste.append(el("p", { className: "leer", textContent: "Für dich ist noch kein Gerät freigegeben." }));
      if (!gepasst && orte.length) {
        gepasst = true;
        orte.length === 1 ? karte.setView(orte[0], 15) : karte.fitBounds(L.latLngBounds(orte).pad(0.3));
      }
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
