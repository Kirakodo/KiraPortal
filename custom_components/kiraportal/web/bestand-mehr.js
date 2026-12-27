// Bestandsliste, zweiter Teil: Scannen, Rezepte, Speiseplan, Verlauf und Stammdaten. Den ersten Teil lädt bestand.js.
(() => {
  if (window.kiraBestandMehr) return;
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith("on") ? e.addEventListener(n.slice(2), v) : n in e ? e[n] = v : e.setAttribute(n, v);
    e.append(...k.filter((x) => x != null));
    return e;
  };
  const leicht = (text, tun, aus) => el("button", { type: "button", className: "leicht", textContent: text, disabled: !!aus, onclick: tun });
  const haupt = (text, tun) => el("button", { type: tun ? "button" : "submit", className: "haupt", textContent: text, ...(tun ? { onclick: tun } : {}) });
  const leer = (text) => el("p", { className: "leer", textContent: text });
  const auswahl = (liste, wert, ohne) => {
    const s = el("select", {}, ...(ohne != null ? [el("option", { value: "", textContent: ohne })] : []), ...liste.map((x) => el("option", { value: x.id, textContent: x.name })));
    s.value = wert ?? "";
    if (s.selectedIndex < 0) s.selectedIndex = 0;
    return s;
  };
  const chips = (liste, an, tun) => el("div", { className: "chips", role: "group" }, ...liste.map(([id, titel]) => el("button", { type: "button", "aria-pressed": id === an, textContent: titel, onclick: () => tun(id) })));
  /** Zweimal tippen für alles, was sich nicht zurücknehmen lässt. */
  function sicher(text, frage, tun) {
    let bereit = 0;
    const b = leicht(text, () => {
      if (Date.now() < bereit) return tun();
      bereit = Date.now() + 5000;
      b.textContent = frage;
      b.classList.add("gefahr");
      setTimeout(() => { b.textContent = text; b.classList.remove("gefahr"); bereit = 0; }, 5000);
    });
    return b;
  }

  // ----- Handscanner: tippt wie eine Tastatur, nur viel schneller, und drückt am Ende Enter
  function tastatur(wirt, fertig) {
    let puffer = "", start = 0, letzte = 0, feld = null, vorher = "";
    const hoeren = (e) => {
      if (!wirt.isConnected || !wirt.getClientRects().length || e.ctrlKey || e.metaKey || e.altKey) return;
      const t = performance.now();
      if (e.key === "Enter" || e.key === "Tab") {
        const code = puffer;
        const schnell = code.length >= 4 && t - letzte < 150 && (letzte - start) / code.length < 45;
        puffer = "";
        if (!schnell) return;
        e.preventDefault();
        e.stopImmediatePropagation();
        if (feld) { feld.value = vorher; feld.dispatchEvent(new Event("input", { bubbles: true })); } // der Code stand schon im Textfeld
        fertig(code);
        return;
      }
      if (e.key.length !== 1) return;
      if (t - letzte > 120) puffer = "";
      if (!puffer) {
        start = t;
        const ziel = e.composedPath()[0];
        feld = ziel?.tagName === "INPUT" && !ziel.hasAttribute("data-code") ? ziel : null;
        vorher = feld ? feld.value : "";
      } else if (!feld) e.stopImmediatePropagation(); // sonst hält Home Assistant Buchstaben für Tastenkürzel
      puffer += e.key;
      letzte = t;
    };
    window.addEventListener("keydown", hoeren, true);
    return () => window.removeEventListener("keydown", hoeren, true);
  }

  // ----- Kamera: der Scanner der Home-Assistant-App, sonst die Kamera im Browser
  function appScanner(hass, fertig, ende) {
    const app = hass?.auth?.external;
    if (!app?.config?.hasBarCodeScanner) return false;
    const vorher = window.externalBus;
    const weg = () => { window.externalBus = vorher; };
    window.externalBus = (m) => {
      if (m?.type !== "command" || !/^bar_code\//.test(m.command || "")) return vorher?.(m);
      app.fireMessage({ id: m.id, type: "result", success: true, result: null });
      weg();
      if (m.command === "bar_code/scan_result") {
        app.fireMessage({ type: "bar_code/close" });
        fertig(String(m.payload?.rawValue || ""));
      } else ende();
    };
    app.fireMessage({ type: "bar_code/scan", payload: { title: "Strichcode scannen", description: "Halte die Kamera auf den Strichcode.", alternative_option_label: "Von Hand eingeben" } });
    return true;
  }
  const laden = (adresse) => new Promise((ja, nein) => document.head.append(el("script", { src: adresse, onload: ja, onerror: () => nein(new Error("Der Scanner ließ sich nicht laden.")) })));
  /** Liest, bis „gefunden“ falsch liefert. Derselbe Strichcode zählt erst wieder, wenn er kurz aus dem Bild war. */
  async function kamera(wirt, video, gefunden) {
    if (!navigator.mediaDevices?.getUserMedia) throw new Error("Die Kamera geht hier nur in der Home-Assistant-App oder im Portal, denn der Browser verlangt dafür eine sichere Adresse (https).");
    let strom;
    try {
      strom = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 1280 } } });
    } catch (e) {
      throw new Error(e.name === "NotAllowedError" ? "Der Browser darf die Kamera nicht benutzen. Bitte erlaube sie für diese Seite." : "Es wurde keine Kamera gefunden.");
    }
    let laeuft = true;
    const stopp = () => { laeuft = false; strom.getTracks().forEach((t) => t.stop()); video.srcObject = null; };
    try {
      video.srcObject = strom;
      await video.play();
      let lesen;
      const formate = ["ean_13", "ean_8", "upc_a", "upc_e", "code_128", "code_39", "itf", "qr_code"];
      const kann = "BarcodeDetector" in window ? await BarcodeDetector.getSupportedFormats().catch(() => []) : [];
      if (kann.includes("ean_13")) {
        const d = new BarcodeDetector({ formats: formate.filter((f) => kann.includes(f)) });
        lesen = async () => (await d.detect(video))[0]?.rawValue;
      } else {
        if (!window.ZXing) await laden((wirt.basis || "/") + "zxing.js");
        const r = new window.ZXing.BrowserMultiFormatReader();
        lesen = async () => { try { return r.decode(video).getText(); } catch { return null; } };
      }
      const ende = (async () => {
        for (let zuletzt = "", fertig = "", gesehen = 0; laeuft;) {
          const c = await lesen().catch(() => null), t = performance.now();
          if (c && c === fertig && t - gesehen < 1500) gesehen = t;
          else if (c && c === zuletzt) { // zweimal dasselbe gelesen, dann stimmt es
            [fertig, gesehen, zuletzt] = [c, t, ""];
            if (!await gefunden(c)) return;
          } else zuletzt = c || zuletzt;
          await new Promise((w) => setTimeout(w, 120));
        }
      })();
      return { ende: ende.finally(stopp), stopp };
    } catch (e) {
      stopp();
      throw e;
    }
  }

  const kern = (c) => c.replace(/^0+/, "");
  function finden(produkte, code) {
    const g = /^grcy:p:(\d+)/i.exec(code);
    if (g) return [produkte.find((p) => p.id === Number(g[1])), 0];
    for (const p of produkte) for (const [c, menge] of p.codes) if (c === code || (/^\d{8,14}$/.test(code) && kern(c) === kern(code))) return [p, menge];
    return [null, 0];
  }

  // ----- Eine Buchung mit allen Angaben. Steht in der Liste und beim Scannen
  const ARTEN = [["dazu", "Dazulegen"], ["nehmen", "Verbrauchen"], ["oeffnen", "Öffnen"], ["zaehlen", "Zählen"], ["umlagern", "Umlagern"], ["wegwerfen", "Wegwerfen"], ["einkaufen", "Einkaufsliste"]];
  function buchen(k, p, art, menge, danach) {
    const d = k.daten(), wurzel = el("div", { className: "buchen" });
    const geht = ARTEN.filter(([a]) => (p.menge || !["nehmen", "oeffnen", "umlagern", "wegwerfen"].includes(a)) && (a !== "oeffnen" || (p.auf && p.menge > p.offen)) && (a !== "umlagern" || d.orte.length > 1));
    if (!geht.some(([a]) => a === art)) art = "dazu";
    function malen() {
      const eh = art === "dazu" && !menge ? p.kaufeh : p.eh, faktor = () => p.einheiten.find((x) => String(x.id) === einheit.value)?.faktor || 1;
      const anfang = menge || (art === "zaehlen" ? p.menge : art === "dazu" ? 1 : Math.min(p.schritt, p.menge || p.schritt));
      const wieviel = el("input", { type: "number", inputMode: "decimal", min: 0, step: "any", value: Math.round(anfang * 1000) / 1000 });
      const einheit = auswahl(p.einheiten.map((x) => ({ id: x.id, name: x.viele })), eh);
      const bis = el("input", { type: "date" }), preis = el("input", { type: "number", inputMode: "decimal", min: 0, step: "any" });
      const ort = auswahl(d.orte, art === "dazu" || art === "zaehlen" ? p.ort : p.orte[0], art === "nehmen" ? "Egal" : null), nach = auswahl(d.orte.filter((o) => o.id !== p.orte[0]));
      if (art === "nehmen") ort.value = "";
      const laden_ = auswahl(d.laeden, p.laden, "Keine Angabe"), zettel = auswahl(d.zettel, d.zettel[0]?.id);
      const feld = (titel, e) => el("label", {}, titel, e);
      const neu = art === "dazu" || art === "zaehlen";
      const felder = [feld("Menge", wieviel), p.einheiten.length > 1 ? feld("Einheit", einheit) : null, neu ? feld("Haltbar bis", bis) : null,
        neu || (art === "nehmen" && p.orte.length > 1) ? feld("Ort", ort) : null, ...(art === "umlagern" ? [feld("Von", ort), feld("Nach", nach)] : []),
        ...(art === "dazu" ? [d.laeden.length ? feld("Geschäft", laden_) : null, feld("Preis je Einheit", preis)] : []), art === "einkaufen" && d.zettel.length > 1 ? feld("Liste", zettel) : null];
      wurzel.replaceChildren(chips(geht, art, (a) => { art = a; menge = 0; malen(); }), el("form", { className: "buchform", onsubmit: async (e) => {
        e.preventDefault();
        const n = Math.round(Number(wieviel.value) * faktor() * 10000) / 10000, was = `${p.name}: ${k.mit(n, p.einheit)}`;
        if (!(n > 0) && !(art === "zaehlen" && wieviel.value !== "" && n === 0)) return wieviel.focus();
        const o = Number(ort.value) || undefined, extra = neu ? { bis: bis.value || undefined, ort: o, ...(preis.value !== "" && art === "dazu" ? { preis: Number(preis.value) / faktor() } : {}), ...(art === "dazu" && laden_.value ? { laden: Number(laden_.value) } : {}) } : {};
        const [befehl, text] = {
          dazu: [{ aktion: "dazu", ...extra }, was + " dazugelegt"],
          nehmen: [{ aktion: "nehmen", ort: o }, was + " verbraucht"],
          wegwerfen: [{ aktion: "nehmen", verdorben: true }, was + " weggeworfen"],
          oeffnen: [{ aktion: "oeffnen" }, was + " geöffnet"],
          zaehlen: [{ aktion: "inventur", ...extra }, was + " eingetragen"],
          umlagern: [{ aktion: "umlagern", von: o, nach: Number(nach.value) }, was + " umgelagert"],
          einkaufen: [{ aktion: "einkaufen", zettel: Number(zettel.value) || undefined }, `${p.name} steht auf der Einkaufsliste`],
        }[art];
        if (await k.los({ ...befehl, id: p.id, menge: n }, text)) danach?.(text);
      } }, el("div", { className: "zwei" }, ...felder.filter(Boolean)), haupt({ dazu: "Dazulegen", nehmen: "Verbrauchen", oeffnen: "Öffnen", zaehlen: "So viel ist da", umlagern: "Umlagern", wegwerfen: "Wegwerfen", einkaufen: "Auf die Einkaufsliste" }[art])));
    }
    malen();
    return wurzel;
  }

  // ----- Packungen und letzte Buchungen eines Produkts
  const WAS = { purchase: "Dazugelegt", consume: "Verbraucht", "inventory-correction": "Gezählt", "product-opened": "Geöffnet", transfer_from: "Weggenommen", transfer_to: "Umgelagert", "stock-edit-new": "Berichtigt", "stock-edit-old": "Vorher", "self-production": "Selbst gemacht" };
  const wann = (s) => new Date(s.replace(" ", "T")).toLocaleString("de-DE", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  const tag = (s) => new Date(s + "T00:00").toLocaleDateString("de-DE", { day: "numeric", month: "short", year: "numeric" });
  function verlaufListe(k, liste, mitName, neu) {
    const p = new Map(k.daten().produkte.map((x) => [x.id, x]));
    return el("ul", {}, ...liste.filter((z) => z.art !== "stock-edit-old").map((z) => el("li", { className: "zeile" + (z.weg ? " weg" : "") },
      el("span", {}, el("b", { textContent: mitName ? p.get(z.produkt)?.name || "Gelöschtes Produkt" : z.schlecht ? "Weggeworfen" : WAS[z.art] || z.art }),
        el("small", { textContent: [mitName ? (z.schlecht ? "Weggeworfen" : WAS[z.art] || z.art) : "", k.mit(Math.abs(z.menge), p.get(z.produkt)?.einheit || ["", ""]), wann(z.zeit)].filter(Boolean).join(" · ") })),
      z.weg ? el("small", { textContent: "Zurückgenommen" }) : /^(stock-edit|transfer)/.test(z.art) ? null : sicher("Rückgängig", "Wirklich?", async () => { if (await k.los({ aktion: "stornieren", id: z.id }, "Rückgängig gemacht")) neu(); }))));
  }
  function details(k, p) {
    const feld = el("div", { className: "details" }), d = k.daten();
    async function holen() {
      const r = await k.holen({ aktion: "details", id: p.id });
      if (!r || !feld.isConnected) return;
      const teile = r.teile.map((t) => {
        const li = el("li", {}, el("button", { type: "button", className: "wer", onclick: () => {
          const da = li.querySelector("form");
          if (da) return da.remove();
          const menge = el("input", { type: "number", inputMode: "decimal", min: 0, step: "any", value: t.menge }), bis = el("input", { type: "date", value: t.bis || "" });
          const ort = auswahl(d.orte, t.ort), offen = el("input", { type: "checkbox", checked: t.offen });
          li.append(el("form", { className: "buchform innen", onsubmit: (e) => {
            e.preventDefault();
            k.los({ aktion: "teil", id: t.id, menge: Number(menge.value), bis: bis.value || undefined, ort: Number(ort.value), offen: offen.checked }, "Packung berichtigt");
          } }, el("div", { className: "zwei" }, el("label", {}, "Menge", menge), el("label", {}, "Haltbar bis", bis), el("label", {}, "Ort", ort), el("label", { className: "ja" }, offen, "Geöffnet")),
          el("div", { className: "knoepfe" }, haupt("Speichern"), leicht("Ganz verbrauchen", () => k.los({ aktion: "nehmen", id: p.id, menge: t.menge, teil: t.stock }, `${p.name}: ${k.mit(t.menge, p.einheit)} verbraucht`)))));
        } }, el("b", { textContent: k.mit(t.menge, p.einheit) + (t.offen ? ", offen" : "") }),
        el("small", { textContent: [t.bis ? "bis " + tag(t.bis) : "", d.orte.find((o) => o.id === t.ort)?.name, t.gekauft ? "gekauft " + tag(t.gekauft) : "", t.preis ? k.geld(t.preis) : ""].filter(Boolean).join(" · ") })));
        return li;
      });
      feld.replaceChildren(...[teile.length ? el("h3", { textContent: "Packungen" }) : null, teile.length ? el("ul", {}, ...teile) : null, r.verlauf.length ? el("h3", { textContent: "Letzte Buchungen" }) : null, r.verlauf.length ? verlaufListe(k, r.verlauf.slice(0, 6), false, holen) : null].filter(Boolean));
    }
    setTimeout(holen);
    return feld;
  }

  // ----- Rückmeldung beim Scannen: ein Ton zum Hören, dazu Vibration
  let tonwerk = null;
  /** Browser lassen Töne erst nach einem Tippen zu, darum schon beim Öffnen vorbereiten. */
  function tonBereit() {
    try {
      tonwerk ||= new AudioContext();
      if (tonwerk.state !== "running") tonwerk.resume().catch(() => {});
    } catch { /* dann eben ohne Ton */ }
  }
  function ton(gut) {
    tonBereit();
    if (!tonwerk) return;
    for (const [hz, ab, dauer] of gut ? [[1760, 0, 0.12]] : [[330, 0, 0.16], [247, 0.2, 0.26]]) { // gelesen: ein heller Piep, Problem: zwei tiefe
      const o = tonwerk.createOscillator(), g = tonwerk.createGain(), t = tonwerk.currentTime + ab;
      o.type = gut ? "sine" : "square";
      o.frequency.value = hz;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(gut ? 0.5 : 0.2, t + 0.01);
      g.gain.setValueAtTime(gut ? 0.5 : 0.2, t + dauer - 0.03);
      g.gain.exponentialRampToValueAtTime(0.0001, t + dauer);
      o.connect(g).connect(tonwerk.destination);
      o.start(t);
      o.stop(t + dauer);
    }
  }

  // ----- Scannen
  // Nach Zweck sortiert: [Überschrift, Farbe, [Modus, Titel, wofür, Zeichen]]
  const ZWECKE = [
    ["Kommt dazu", "rein", ["dazu", "Einkauf einräumen", "Neu Gekauftes in den Bestand legen", "M3 4h2l2.4 11h10l2.1-8H5.7M9 20h.01M16 20h.01"]],
    ["Kommt weg", "raus", ["nehmen", "Verbrauchen", "Aufgegessen oder leer, aus dem Bestand nehmen", "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18M8 12h8"], ["oeffnen", "Packung anbrechen", "Bleibt im Bestand, gilt aber als geöffnet", "M4 10v10h16V10zM4 10L2 5M20 10l2-5"]],
    ["Nachschauen und zählen", "schau", ["frei", "Produkt nachsehen", "Wie viel ist da, wo liegt es, wie lange hält es", "M11 4a7 7 0 1 0 0 14a7 7 0 0 0 0-14M16 16l5 5"], ["inventur", "Inventur", "Alles zählen und den Bestand berichtigen", "M6 5h12v16H6zM9 3h6v4H9zM9 14l2 2l4-4"]],
    ["Sonstiges", "rest", ["umlagern", "Umlagern", "An einen anderen Ort legen, etwa ins Gefrierfach", "M4 8h15l-4-4M20 16H5l4 4"], ["einkaufen", "Auf die Einkaufsliste", "Fast leer? Zum Nachkaufen aufschreiben", "M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"]],
  ];
  const MODI = Object.fromEntries(ZWECKE.flatMap(([, farbe, ...m]) => m.map(([id, titel, , bild]) => [id, { titel, farbe, bild }])));
  // Was ein Scan bewirkt: wenn er sofort bucht, und wenn vorher gefragt wird
  const ERKLAERT = {
    frei: ["", "Scanne ein Produkt. Du siehst, was davon da ist, und kannst es dann buchen. Durch das Scannen allein ändert sich nichts."],
    dazu: ["Jeder Scan legt 1 Packung in den Bestand. Drei gleiche also dreimal scannen.", "Nach jedem Scan gibst du Menge, Haltbarkeit und Preis an. Erst dann kommt es in den Bestand."],
    nehmen: ["Jeder Scan nimmt 1 aus dem Bestand.", "Nach jedem Scan gibst du an, wie viel verbraucht ist."],
    oeffnen: ["Jeder Scan markiert 1 Packung als geöffnet.", "Nach jedem Scan gibst du an, wie viel geöffnet ist."],
    einkaufen: ["Jeder Scan schreibt das Produkt auf die Einkaufsliste.", "Nach jedem Scan gibst du an, wie viel auf die Einkaufsliste soll."],
    umlagern: ["", "Nach jedem Scan gibst du an, wie viel wohin kommt."],
    inventur: ["", "Scanne alles, was da ist, drei gleiche also dreimal. Der Bestand ändert sich erst, wenn du unten die Inventur abschließt."],
  };
  function zeichen(bild, farbe) {
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("aria-hidden", "true");
    s.setAttribute("class", "zeichen " + farbe);
    p.setAttribute("d", bild);
    s.append(p);
    return s;
  }
  const merken = { lesen: (n, sonst) => { try { return localStorage.getItem("kira-scan-" + n) ?? sonst; } catch { return sonst; } }, setzen: (n, w) => { try { localStorage.setItem("kira-scan-" + n, w); } catch { /* dann eben nicht */ } } };
  const rund = (n) => Math.round(n * 1000) / 1000;
  /** Die laufende Inventur bleibt gespeichert, falls die Seite zwischendurch zugeht. */
  function zaehlungLesen() {
    try {
      const z = JSON.parse(merken.lesen("inventur", "null"));
      if (z && Date.now() - z.seit < 7 * 864e5 && Array.isArray(z.posten) && Array.isArray(z.offen)) return z;
    } catch { /* dann von vorn */ }
    return { seit: Date.now(), ort: 0, posten: [], offen: [] };
  }
  function scannen(k, erster) {
    let modus = "frei", waehlen = !erster, sofort = merken.lesen("sofort", "1") === "1", laeuft = null, schlange = Promise.resolve(), abschluss = false;
    let zaehlung = zaehlungLesen();
    const kauf = [], offen = []; // was in diesem Einkauf schon gebucht ist, und Strichcodes, die niemand kennt
    const video = el("video", { muted: true, playsInline: true }), hinweis = el("p", { className: "fehler", role: "alert", hidden: true });
    const code = el("input", { "data-code": "", placeholder: "Scannen oder Nummer eintippen", "aria-label": "Strichcode", autocomplete: "off", inputMode: "numeric", maxLength: 80 });
    const oben = el("div"), erklaerung = el("p", { className: "bewirkt" }), ergebnis = el("div", { className: "ergebnis" }), zuletzt = el("ul", { className: "zuletzt" }), reihe = el("div", { className: "ergebnis" });
    const jetzt = el("input", { type: "checkbox", checked: sofort, onchange: () => { sofort = jetzt.checked; merken.setzen("sofort", sofort ? "1" : "0"); modi(); } }), schalter = el("label", { className: "ja" }, jetzt, "Sofort buchen, ohne Nachfrage");
    const laut = el("input", { type: "checkbox", checked: merken.lesen("ton", "1") === "1", onchange: () => { merken.setzen("ton", laut.checked ? "1" : "0"); if (laut.checked) ton(true); } }), lautFeld = el("label", { className: "ja" }, laut, "Ton beim Scannen");
    // Das Kamerabild mit Suchrahmen. Die Meldung liegt darüber, ohne Kamera mitten im Fenster
    const meldung = el("div", { className: "meldung", "aria-hidden": "true", hidden: true }), sucher = el("div", { className: "sucher", hidden: true }, video, el("i", { className: "rahmen" }));
    let meldeUhr = 0, fund = null; // fund: was der letzte Scan bewirkt hat, [Name, Zusatz]
    const bis = el("input", { type: "date" }), bisFeld = el("label", {}, "Haltbar bis, nur für den nächsten Scan (freiwillig)", bis);
    const knopf = haupt("Kamera", () => kameraAn());
    const titel = el("h2"), eingabe = el("form", { className: "zettel", onsubmit: (e) => { e.preventDefault(); const c = code.value.trim(); code.value = ""; if (c) gelesen(c); } }, code, knopf);
    const blatt = el("dialog", { className: "blatt", "aria-label": "Scannen" }, el("div", { className: "kopf" }, titel, leicht("Schließen", () => blatt.close())),
      oben, erklaerung, eingabe, schalter, lautFeld, bisFeld, sucher, meldung, hinweis, ergebnis, reihe, zuletzt);
    blatt.addEventListener("close", () => { laeuft?.stopp(); blatt.remove(); k.blatt = null; });
    const warnen = (t) => { hinweis.textContent = t || ""; hinweis.hidden = !t; };
    function melden(art, text, klein) {
      sucher.dataset.art = art;
      meldung.className = "meldung " + art + (sucher.hidden ? " frei" : "");
      meldung.replaceChildren(zeichen(art === "schlecht" ? "M12 6v8M12 18h.01" : "M5 13l5 5L20 7", ""), el("span", {}, el("b", { textContent: text }), klein ? el("small", { textContent: klein }) : null));
      (sucher.hidden ? blatt : sucher).append(meldung);
      meldung.hidden = false;
      clearTimeout(meldeUhr);
      meldeUhr = setTimeout(() => { meldung.hidden = true; delete sucher.dataset.art; }, art === "schlecht" ? 2600 : 1600);
    }
    const bucht = () => sofort && ["nehmen", "dazu", "oeffnen", "einkaufen"].includes(modus);
    /** Dann geht es nach jedem Scan gleich mit dem nächsten weiter. */
    const amStueck = () => bucht() || modus === "inventur";
    const tippen = () => { if (matchMedia("(pointer: fine)").matches) code.focus(); }; // am Handy ginge sonst die Tastatur auf
    function nehmenWir(m) { modus = m; waehlen = false; modi(); tippen(); }
    /** Erst die Frage, was passieren soll, dann das Scannen. */
    function modi() {
      const m = MODI[modus], fragt = ["nehmen", "dazu", "oeffnen", "einkaufen"].includes(modus);
      titel.replaceChildren(...(waehlen ? ["Was möchtest du tun?"] : [zeichen(m.bild, m.farbe), m.titel]));
      oben.replaceChildren(...(waehlen ? [...ZWECKE.map(([zweck, farbe, ...liste]) => el("section", { className: "zweck" }, el("h3", { textContent: zweck }), el("div", { className: "karten" }, ...liste.map(([id, name, wofuer, bild]) =>
        el("button", { type: "button", className: "karte", onclick: () => nehmenWir(id) }, zeichen(bild, farbe), el("span", {}, el("b", { textContent: name }), el("small", { textContent: id === "inventur" && zaehlung.posten.length ? `Läuft noch: ${zaehlung.posten.length} gezählt, weitermachen` : wofuer }))))))),
      el("p", { className: "leise", textContent: "Mit einem Handscanner kannst du auch gleich scannen, dann siehst du das Produkt." })]
        : [leicht("‹ Etwas anderes tun", () => { laeuft?.stopp(); waehlen = true; abschluss = false; ergebnis.replaceChildren(); zuletzt.replaceChildren(); warnen(""); modi(); })]));
      schalter.hidden = waehlen || !fragt;
      lautFeld.hidden = waehlen;
      eingabe.hidden = erklaerung.hidden = waehlen;
      bisFeld.hidden = waehlen || modus !== "dazu" || !sofort;
      erklaerung.textContent = ERKLAERT[modus][fragt && sofort ? 0 : 1];
      if (waehlen) reihe.replaceChildren(); else reiheMalen();
    }
    async function kameraAn() {
      warnen("");
      if (laeuft) return laeuft.stopp();
      if (appScanner(k.wirt.hass, async (c) => {
        await gelesen(c);
        // Der Scanner der App liest einen Code und geht zu. Kurz das Ergebnis zeigen, dann geht er wieder auf
        if (amStueck() && hinweis.hidden) setTimeout(() => { if (blatt.isConnected && amStueck() && !abschluss) kameraAn(); }, 1200);
      }, () => code.focus())) return;
      try {
        sucher.hidden = false;
        knopf.textContent = "Kamera aus";
        laeuft = await kamera(k.wirt, video, async (c) => {
          const fertig = gelesen(c);
          if (amStueck()) return true;
          video.pause(); // das Bild kurz stehen lassen, damit man den Haken sieht
          await Promise.all([fertig, new Promise((w) => setTimeout(w, 900))]);
          return false;
        });
        if (!blatt.isConnected) laeuft.stopp();
        await laeuft.ende;
      } catch (e) { warnen(e.message); } finally { laeuft = null; sucher.hidden = true; knopf.textContent = "Kamera"; }
    }
    function notieren(text) { zuletzt.prepend(el("li", { textContent: text })); while (zuletzt.children.length > 6) zuletzt.lastChild.remove(); }
    const fremd = () => modus === "inventur" ? zaehlung.offen : offen;
    const sichern = () => merken.setzen("inventur", JSON.stringify(zaehlung));
    const produkt = (id) => k.daten().alle.find((p) => p.id === id);
    function zaehlen(p, n, dazu) {
      let z = zaehlung.posten.find((x) => x.id === p.id);
      if (!z) zaehlung.posten.unshift(z = { id: p.id, n: 0 });
      z.n = Math.max(0, rund(dazu ? z.n + n : n));
      if (dazu) zaehlung.posten = [z, ...zaehlung.posten.filter((x) => x !== z)];
      sichern();
    }
    async function dazulegen(p, n, haltbar) {
      const r = await k.los({ aktion: "dazu", id: p.id, menge: n, ...(haltbar ? { bis: haltbar } : {}) }, `${p.name}: ${k.mit(n, p.einheit)} dazugelegt`);
      if (!r) return warnen(k.fehler());
      let z = kauf.find((x) => x.id === p.id);
      if (z) kauf.splice(kauf.indexOf(z), 1);
      kauf.unshift(z ||= { id: p.id, teile: [] });
      z.teile.push({ n, nr: r.buchung });
      fund = [p.name, `${k.mit(n, p.einheit)} dazugelegt`];
      reiheMalen();
    }
    async function zuruecknehmen(z) {
      const t = z.teile.at(-1);
      if (!t?.nr) return warnen("Diese Buchung lässt sich nur im Verlauf zurücknehmen.");
      if (!await k.los({ aktion: "zurueck", buchung: t.nr }, "Rückgängig gemacht")) return warnen(k.fehler());
      z.teile.splice(z.teile.indexOf(t), 1);
      if (!z.teile.length) kauf.splice(kauf.indexOf(z), 1);
      reiheMalen();
    }
    /** Ein Knopf für eine Buchung. Er sperrt sich, bis sie durch ist. */
    const einmal = (text, titel, tun) => { const b = el("button", { type: "button", className: "leicht", textContent: text, "aria-label": titel, onclick: async () => { b.disabled = true; warnen(""); await tun(); b.disabled = false; } }); return b; };
    const zeile = (titel, klein, ...rest) => el("li", { className: "zeile" }, el("span", {}, el("b", { textContent: titel }), klein ? el("small", { textContent: klein }) : null), ...rest);
    function reiheMalen() {
      if (!k.daten().produkte) return;
      const codes = fremd(), ohne = codes.length && ["dazu", "inventur"].includes(modus) ? [el("h3", { textContent: "Noch kein Produkt dazu" }), el("ul", {}, ...codes.map((c) => zeile(c, "Unbekannter Strichcode",
        ...(k.daten().darf ? [leicht("Zuordnen", () => { unbekannt(c); ergebnis.scrollIntoView({ block: "center" }); })] : []), leicht("Weg", () => { vergessen(c); reiheMalen(); }))))] : [];
      if (modus === "dazu") {
        const summe = kauf.reduce((s, z) => s + z.teile.length, 0);
        return reihe.replaceChildren(...ohne, ...(kauf.length ? [el("h3", { textContent: `Dieser Einkauf: ${kauf.length} ${kauf.length === 1 ? "Produkt" : "Produkte"}, ${summe}-mal gescannt` }), el("ul", {}, ...kauf.map((z) => {
          const p = produkt(z.id);
          return p ? zeile(p.name, `${k.mit(rund(z.teile.reduce((s, t) => s + t.n, 0)), p.einheit)} dazugelegt, jetzt ${k.mit(p.menge, p.einheit)} da`,
            einmal("−", `${p.name}: letzten Scan zurücknehmen`, () => zuruecknehmen(z)), einmal("+", `${p.name}: noch eine dazu`, () => dazulegen(p, z.teile.at(-1).n))) : "";
        }))] : []));
      }
      if (modus !== "inventur") return reihe.replaceChildren();
      if (abschluss) return reihe.replaceChildren(...abschliessen());
      const posten = zaehlung.posten.filter((z) => produkt(z.id));
      reihe.replaceChildren(...ohne, ...(posten.length ? [el("h3", { textContent: `Gezählt: ${posten.length} ${posten.length === 1 ? "Produkt" : "Produkte"}` }), el("ul", {}, ...posten.map((z) => {
        const p = produkt(z.id);
        const feld = el("input", { type: "number", className: "kurz", inputMode: "decimal", min: 0, step: "any", value: z.n, "aria-label": `${p.name}: gezählte Menge`, onchange: () => { zaehlen(p, Number(feld.value) || 0); feld.value = z.n; } });
        return zeile(p.name, `bisher ${k.mit(p.menge, p.einheit)}${p.orte.length > 1 ? ", liegt an mehreren Orten: bitte alles zusammen zählen" : ""}`, feld, leicht("Weg", () => { zaehlung.posten = zaehlung.posten.filter((x) => x !== z); sichern(); reiheMalen(); }));
      })), haupt("Inventur abschließen", () => { laeuft?.stopp(); abschluss = true; ergebnis.replaceChildren(); reiheMalen(); reihe.scrollIntoView({ block: "start" }); }),
      sicher("Inventur verwerfen", "Alles Gezählte verwerfen?", () => { neueZaehlung(); reiheMalen(); })] : []));
    }
    function neueZaehlung() { zaehlung = { seit: Date.now(), ort: 0, posten: [], offen: [] }; sichern(); }
    // ----- Letzter Schritt der Inventur: zeigen, was sich ändert, und erst dann buchen
    function abschliessen() {
      const d = k.daten(), posten = zaehlung.posten.map((z) => [produkt(z.id), z.n]).filter(([p]) => p), anders = posten.filter(([p, n]) => rund(p.menge) !== n);
      const da = new Set(posten.map(([p]) => p.id)), leeren = new Set();
      const ort = auswahl(d.orte, zaehlung.ort, "Ganze Wohnung"), fehlt = el("div", { className: "ergebnis" }), buchenKnopf = haupt("", () => uebernehmen());
      const beschriften = () => { buchenKnopf.textContent = `${anders.length + leeren.size} ${anders.length + leeren.size === 1 ? "Änderung" : "Änderungen"} übernehmen`; buchenKnopf.disabled = false; };
      function fehlende() {
        leeren.clear();
        const o = Number(ort.value) || 0;
        const rest = d.alle.filter((p) => p.menge > 0 && !p.nurlesen && !da.has(p.id) && (!o || (p.orte.length === 1 && p.orte[0] === o)));
        const haken = rest.map((p) => { const h = el("input", { type: "checkbox", onchange: () => { h.checked ? leeren.add(p.id) : leeren.delete(p.id); beschriften(); } }); return [p, h]; });
        fehlt.replaceChildren(...(rest.length ? [el("h3", { textContent: `Nicht gezählt: ${rest.length}` }), el("p", { className: "leise", textContent: "Das steht im Bestand, wurde aber nicht gescannt. Hake an, was wirklich nicht mehr da ist, der Rest bleibt unverändert." }),
          leicht("Alle anhaken", () => { haken.forEach(([p, h]) => { h.checked = true; leeren.add(p.id); }); beschriften(); }),
          el("ul", {}, ...haken.map(([p, h]) => el("li", {}, el("label", { className: "ja zeile" }, h, el("span", {}, el("b", { textContent: p.name }), el("small", { textContent: `${k.mit(p.menge, p.einheit)} laut Bestand` }))))))] : []));
        beschriften();
      }
      ort.addEventListener("change", () => { zaehlung.ort = Number(ort.value) || 0; sichern(); fehlende(); });
      async function uebernehmen() {
        const alles = [...anders.map(([p, n]) => ({ id: p.id, menge: n })), ...[...leeren].map((id) => ({ id, menge: 0 }))], fehler = [];
        buchenKnopf.disabled = true;
        warnen("");
        let n = 0;
        for (let i = 0; i < alles.length; i += 20) { // in Päckchen, damit man sieht, wie weit es ist
          buchenKnopf.textContent = `Übernehme ${i} von ${alles.length} …`;
          const teil = alles.slice(i, i + 20), r = await k.los({ aktion: "inventur_viele", posten: teil });
          if (!r) { warnen(k.fehler() + " Das Gezählte ist noch da, du kannst es nochmal versuchen."); return beschriften(); }
          n += r.inventur.gebucht;
          fehler.push(...r.inventur.fehler);
        }
        const schlecht = new Set(fehler.map((f) => f.id)), rest = zaehlung.posten.filter((z) => schlecht.has(z.id)), unbekannte = zaehlung.offen;
        neueZaehlung();
        zaehlung.posten = rest;
        zaehlung.offen = unbekannte;
        sichern();
        abschluss = false;
        if (fehler.length) warnen("Nicht übernommen: " + fehler.map((f) => `${produkt(f.id)?.name || "Produkt"} (${f.grund})`).join(", "));
        notieren(`Inventur übernommen: ${n} ${n === 1 ? "Änderung" : "Änderungen"}, ${posten.length - anders.length} stimmten schon`);
        reiheMalen();
      }
      fehlende();
      return [el("h3", { textContent: "Inventur abschließen" }), anders.length ? el("ul", {}, ...anders.map(([p, n]) => zeile(p.name, `${k.mit(p.menge, p.einheit)} → ${k.mit(n, p.einheit)}`))) : leer("Alles Gezählte stimmt schon mit dem Bestand überein."),
        ...(zaehlung.offen.length ? [el("p", { className: "leise", textContent: `Unbekannte Strichcodes sind nicht dabei: ${zaehlung.offen.length}` })] : []),
        el("label", {}, "Was wurde gezählt?", ort), fehlt, el("div", { className: "knoepfe" }, buchenKnopf, leicht("Weiter zählen", () => { abschluss = false; reiheMalen(); }))];
    }
    /** Ein Scan nach dem anderen, auch wenn der Handscanner schneller ist als Grocy. */
    function gelesen(c, gesucht = false) {
      navigator.vibrate?.(60);
      if (laut.checked) ton(true);
      melden("gut", "Gelesen", c);
      code.value = ""; // jetzt gleich, denn später steht dort schon der nächste
      schlange = schlange.then(async () => {
        fund = null;
        await auswerten(c, gesucht);
      }).catch((e) => warnen(e.message)).then(() => {
        if (!blatt.isConnected) return;
        if (hinweis.hidden && fund) return melden("gut", ...fund);
        navigator.vibrate?.([120, 80, 120]);
        if (laut.checked) ton(false);
        melden("schlecht", ...(hinweis.hidden ? ["Unbekannter Strichcode", c] : [hinweis.textContent]));
      });
      return schlange;
    }
    function vergessen(c) {
      const l = fremd(), i = l.indexOf(c);
      if (i >= 0) l.splice(i, 1);
      sichern();
    }
    async function auswerten(c, gesucht) {
      if (!blatt.isConnected) return;
      if (waehlen) nehmenWir("frei");
      warnen("");
      const [p, menge] = finden(k.daten().alle, c);
      if (!p) return !gesucht && k.daten().darf && /^\d{8,14}$/.test(c) ? nachschlagen(c) : fehlt(c);
      vergessen(c);
      if (p.nurlesen) return warnen(`„${p.name}“ wird mit Behälter gewogen. Das geht nur in Grocy selbst.`);
      if (modus === "inventur") {
        abschluss = false;
        ergebnis.replaceChildren();
        zaehlen(p, menge || 1, true);
        fund = [p.name, `${k.mit(zaehlung.posten[0].n, p.einheit)} gezählt`];
        return reiheMalen();
      }
      if (bucht()) {
        const n = modus === "dazu" || modus === "einkaufen" ? menge || 1 : Math.min(p.schritt, p.menge);
        if (!n) return warnen(`„${p.name}“ ist laut Bestandsliste nicht da.`);
        ergebnis.replaceChildren();
        if (modus === "dazu") {
          const haltbar = bis.value;
          bis.value = "";
          return dazulegen(p, n, haltbar);
        }
        const was = `${k.mit(n, p.einheit)} ${{ nehmen: "verbraucht", oeffnen: "geöffnet", einkaufen: "auf der Einkaufsliste" }[modus]}`, text = `${p.name}: ${was}`;
        if (!await k.los({ aktion: modus, id: p.id, menge: n }, text)) return warnen(k.fehler());
        notieren(text);
        fund = [p.name, was];
        return;
      }
      const f = { frei: "dazu" }[modus] || modus;
      fund = [p.name, p.menge ? k.mit(p.menge, p.einheit) + " da" : "Nicht da"];
      ergebnis.replaceChildren(el("div", { className: "treffer" }, el("h3", { textContent: p.name }), el("small", { textContent: p.menge ? k.mit(p.menge, p.einheit) + " da" : "Nicht da" }),
        buchen(k, p, modus === "frei" && p.menge ? "nehmen" : f, ["dazu", "einkaufen"].includes(modus) ? menge : 0, (t) => { ergebnis.replaceChildren(); notieren(t); code.focus(); }), modus === "frei" ? details(k, p) : null));
    }
    /** Beim Einkauf und bei der Inventur hält ein unbekannter Strichcode nicht auf, er kommt auf einen Merkzettel. */
    function fehlt(c) {
      if (!amStueck() || !["dazu", "inventur"].includes(modus)) return unbekannt(c);
      const l = fremd();
      if (!l.includes(c)) l.unshift(c);
      sichern();
      ergebnis.replaceChildren();
      reiheMalen();
    }
    // Steht das Produkt in der Produktdatenbank, wird es gleich eingetragen. Danach geht es weiter wie bei jedem anderen
    async function nachschlagen(c) {
      ergebnis.replaceChildren(el("div", { className: "treffer" }, el("h3", { textContent: "Neues Produkt" }), el("p", { textContent: "Schaue in der Produktdatenbank nach …" })));
      const r = await k.los({ aktion: "scan_anlegen", code: c });
      if (!blatt.isConnected) return;
      ergebnis.replaceChildren();
      if (!r) warnen(k.fehler());
      else if (r.angelegt) notieren(`${r.angelegt.name}: ${r.angelegt.neu ? "neu eingetragen" : "Strichcode gemerkt"}`);
      if (r?.angelegt) return auswerten(c, true);
      fehlt(c);
    }
    function unbekannt(c) {
      const d = k.daten();
      if (!d.darf) return ergebnis.replaceChildren(el("div", { className: "treffer" }, el("h3", { textContent: "Unbekannter Strichcode" }), el("p", { textContent: `${c} gehört noch zu keinem Produkt. Ein Verwalter kann ihn zuordnen.` })));
      const wahl = auswahl(d.alle.map((p) => ({ id: p.id, name: p.name })), null, "Bitte wählen"), menge = el("input", { type: "number", min: 0, step: "any", value: 1 });
      const neu = leicht("Neues Produkt anlegen", async () => {
        neu.disabled = true;
        neu.textContent = "Schaue im Internet nach …";
        const r = await k.holen({ aktion: "nachsehen", code: c });
        neu.disabled = false;
        neu.textContent = "Neues Produkt anlegen";
        const s = await k.holen({ aktion: "stamm" });
        if (!s) return warnen(k.fehler());
        bearbeiten(k, s, "products", { name: r?.name || "", active: 1 }, async (nr) => { if (await zuordnen(nr, 1)) gelesen(c); });
      });
      const zuordnen = async (nr, n) => {
        const p = k.daten().alle.find((x) => x.id === nr);
        const ok = await k.los({ aktion: "stamm_speichern", tabelle: "product_barcodes", werte: { barcode: c, product_id: nr, amount: n, qu_id: p?.kaufeh || null } }, "Strichcode gemerkt");
        if (!ok) warnen(k.fehler());
        return ok;
      };
      ergebnis.replaceChildren(el("div", { className: "treffer" }, el("h3", { textContent: "Unbekannter Strichcode" }), el("small", { textContent: c }),
        el("form", { className: "buchform", onsubmit: async (e) => { e.preventDefault(); if (wahl.value && await zuordnen(Number(wahl.value), Number(menge.value) || 1)) gelesen(c); } },
          el("div", { className: "zwei" }, el("label", {}, "Gehört zu", wahl), el("label", {}, "So viele sind drin", menge)), el("div", { className: "knoepfe" }, haupt("Zuordnen"), neu))));
    }
    modi();
    k.wurzel.append(blatt);
    k.blatt = { gelesen };
    blatt.showModal();
    tonBereit();
    tippen();
    if (erster) gelesen(erster);
  }

  // ----- Formular aus einer Feldliste
  function formular(felder, werte, listen, speichern, text = "Speichern") {
    const lesen = {}, bauen = ([name, [titel, art, x, y]]) => {
      const a = art.replace("!", ""), wert = werte[name];
      let e;
      if (a === "haken") { e = el("input", { type: "checkbox", checked: !!Number(wert ?? 0) }); lesen[name] = () => e.checked; return el("label", { className: "ja" }, e, titel); }
      if (a === "lang") { e = el("textarea", { rows: 5, value: wert || "" }); lesen[name] = () => e.value; }
      else if (a === "zahl" || a === "ganz") { e = el("input", { type: "number", inputMode: "decimal", step: a === "ganz" ? 1 : "any", value: wert ?? "" }); lesen[name] = () => e.value === "" ? null : Number(e.value); }
      else if (a === "text") { e = el("input", { value: wert || "", maxLength: 200 }); lesen[name] = () => e.value; }
      else {
        const l = a === "fest" ? (Array.isArray(x) ? x : y).map(([id, n]) => ({ id, name: n })) : listen(a.slice(5));
        e = auswahl(l, wert, a === "fest" ? null : x === "mehr" ? "Wie üblich" : art.endsWith("!") ? "Bitte wählen" : "Keine Angabe");
        lesen[name] = () => e.value ? Number(e.value) : null;
      }
      e.required = art.endsWith("!") && x !== "mehr"; // Zugeklapptes ergänzt der Server
      return el("label", { className: a === "lang" ? "breit" : "" }, titel, e);
    };
    const alle = Object.entries(felder), mehr = alle.filter(([, f]) => f.includes("mehr"));
    return el("form", { className: "buchform", onsubmit: (e) => {
      e.preventDefault();
      speichern(Object.fromEntries(Object.entries(lesen).map(([n, f]) => [n, f()]).filter(([n, w]) => {
        const alt = werte[n], art = felder[n][1];
        return art.startsWith("haken") ? w !== !!Number(alt ?? 0) || !werte.id : (w ?? "") !== (alt ?? "") || (!werte.id && w != null && w !== "");
      })));
    } }, el("div", { className: "zwei" }, ...alle.filter(([, f]) => !f.includes("mehr")).map(bauen)), mehr.length ? el("details", {}, el("summary", { textContent: "Mehr Angaben" }), el("div", { className: "zwei" }, ...mehr.map(bauen))) : null, haupt(text));
  }
  function fenster(k, titel, ...inhalt) {
    const f = el("dialog", { className: "blatt", "aria-label": titel }, el("div", { className: "kopf" }, el("h2", { textContent: titel }), leicht("Schließen", () => f.close())), el("p", { className: "fehler", hidden: true }), ...inhalt);
    f.addEventListener("close", () => f.remove());
    f.sagen = (t) => { const m = f.querySelector(".fehler"); m.textContent = t || ""; m.hidden = !t; if (t) m.scrollIntoView({ block: "center" }); };
    k.wurzel.append(f);
    f.showModal();
    return f;
  }

  // ----- Stammdaten
  const benennen = (s, t, z) => {
    const n = (tab, i) => s.tabellen.find((x) => x.id === tab).daten.find((x) => x.id === i)?.name || "?";
    if (t === "product_barcodes") return [n("products", z.product_id), z.barcode + (z.amount ? ` · ${z.amount} ${z.qu_id ? n("quantity_units", z.qu_id) : ""}` : "")];
    if (t === "quantity_unit_conversions") return [`1 ${n("quantity_units", z.from_qu_id)} = ${Number(z.factor).toLocaleString("de-DE", { maximumFractionDigits: 6 })} ${n("quantity_units", z.to_qu_id)}`, z.product_id ? n("products", z.product_id) : "Für alle Produkte"];
    if (t === "products") return [z.name, [z.product_group_id && n("product_groups", z.product_group_id), n("locations", z.location_id)].filter(Boolean).join(" · ")];
    return [z.name, ""];
  };
  function bearbeiten(k, s, t, z, danach) {
    const tab = s.tabellen.find((x) => x.id === t);
    const liste = (n) => s.tabellen.find((x) => x.id === n).daten.filter((x) => x.active == null || Number(x.active)).map((x) => ({ id: x.id, name: x.name })).sort((a, b) => a.name.localeCompare(b.name, "de"));
    const tun = async (befehl, text, nr) => {
      if (!await k.los(befehl, text)) return f.sagen(k.fehler());
      f.close();
      danach?.(k.daten().neu || nr);
    };
    const vorgabe = z.id ? z : { active: 1, due_type: 1, ...z };
    const f = fenster(k, z.id ? `${tab.titel[0]} bearbeiten` : `${tab.titel[0]} anlegen`,
      formular(tab.felder, vorgabe, liste, (werte) => tun({ aktion: "stamm_speichern", tabelle: t, id: z.id, werte }, "Gespeichert", z.id), z.id ? "Speichern" : "Anlegen"));
    if (!z.id) return;
    const unten = el("div", { className: "knoepfe" });
    if (t === "products") {
      const codes = s.tabellen.find((x) => x.id === "product_barcodes").daten.filter((x) => x.product_id === z.id);
      f.append(el("h3", { textContent: "Strichcodes" }), el("ul", { hidden: !codes.length }, ...codes.map((c) => el("li", { className: "zeile" }, el("span", { textContent: benennen(s, "product_barcodes", c)[1] }), leicht("Ändern", () => { f.close(); bearbeiten(k, s, "product_barcodes", c, danach); })))),
        leicht("Strichcode dazu", () => { f.close(); bearbeiten(k, s, "product_barcodes", { product_id: z.id, amount: 1, qu_id: z.qu_id_purchase }, danach); }));
      const mit = auswahl(liste("products").filter((p) => p.id !== z.id), null, "Mit anderem Produkt zusammenlegen");
      unten.append(leicht("Kopieren", () => tun({ aktion: "produkt_kopieren", id: z.id }, "Kopiert")), mit,
        sicher("Zusammenlegen", "Das andere wird gelöscht. Wirklich?", () => mit.value ? tun({ aktion: "produkt_zusammen", bleibt: z.id, weg: Number(mit.value) }, "Zusammengelegt") : f.sagen("Bitte erst das andere Produkt wählen.")));
    }
    unten.append(sicher("Löschen", "Endgültig löschen?", () => tun({ aktion: "stamm_loeschen", tabelle: t, id: z.id }, "Gelöscht")));
    f.append(unten);
  }
  function stamm(k, feld) {
    let s = null, t = "products", wort = "";
    const suche = el("input", { type: "search", placeholder: "Suchen", "aria-label": "Stammdaten durchsuchen", oninput: () => { wort = suche.value.trim().toLowerCase(); liste(); } }), oben = el("div"), unten = el("div");
    async function holen() {
      s = await k.holen({ aktion: "stamm" });
      if (!s) return feld.replaceChildren(leer(k.fehler()));
      malen();
    }
    function malen() {
      oben.replaceChildren(chips(s.tabellen.map((x) => [x.id, x.titel[1]]), t, (n) => { t = n; malen(); }));
      liste();
    }
    function liste() {
      const tab = s.tabellen.find((x) => x.id === t);
      const zeilen = tab.daten.map((z) => [z, ...benennen(s, t, z)]).filter(([, a, b]) => !wort || `${a} ${b}`.toLowerCase().includes(wort)).sort((a, b) => a[1].localeCompare(b[1], "de"));
      unten.replaceChildren(haupt(`${tab.titel[0]} anlegen`, () => bearbeiten(k, s, t, {}, holen)), zeilen.length ? el("ul", {}, ...zeilen.map(([z, a, b]) => el("li", {}, el("button", { type: "button", className: "wer", onclick: () => bearbeiten(k, s, t, z, holen) }, el("b", { textContent: a }), b || z.active === 0 ? el("small", { textContent: [b, z.active === 0 ? "wird nicht benutzt" : ""].filter(Boolean).join(" · ") }) : null)))) : leer("Nichts gefunden."));
    }
    feld.replaceChildren(oben, suche, unten);
    holen();
  }
  function verlauf(k, feld) {
    (async function holen() {
      const r = await k.holen({ aktion: "verlauf" });
      feld.replaceChildren(r ? r.verlauf.length ? verlaufListe(k, r.verlauf, true, holen) : leer("Es wurde noch nichts gebucht.") : leer(k.fehler()));
    })();
  }

  // ----- Rezepte und Speiseplan
  const REZEPT = { name: ["Name", "text!"], base_servings: ["Portionen", "zahl!"], product_id: ["Ergibt Produkt", "wahl:products"], not_check_shoppinglist: ["Zutaten auf der Einkaufsliste nicht mitzählen", "haken"], description: ["Zubereitung", "lang"] };
  const ZUTAT = { product_id: ["Produkt", "wahl:products!"], amount: ["Menge", "zahl"], qu_id: ["Einheit", "wahl:quantity_units!"], variable_amount: ["Ungefähr, zum Beispiel eine Prise", "text"], note: ["Notiz", "text"], ingredient_group: ["Abschnitt, zum Beispiel Teig", "text"], not_check_stock_fulfillment: ["Vorrat nicht prüfen", "haken"], only_check_single_unit_in_stock: ["Es reicht, wenn etwas da ist", "haken"] };
  function rezepte(k, feld, wo) {
    let r = null, offen = 0;
    const holen = async () => {
      r = await k.holen({ aktion: "rezepte" });
      if (feld.isConnected) r ? malen() : feld.replaceChildren(leer(k.fehler()));
    };
    const los = async (befehl, text) => { const ok = await k.los(befehl, text); if (ok) await holen(); return ok; };
    const listen = (n) => n === "products" ? r.waren : r.einheiten;
    const eintragen = (titel, felder, werte, befehl) => {
      const f = fenster(k, titel, formular(felder, werte, listen, async (w) => {
        const voll = befehl.aktion === "rezept_zutat" ? { ...Object.fromEntries(Object.keys(felder).filter((n) => werte[n] != null).map((n) => [n, felder[n][1] === "haken" ? !!werte[n] : werte[n]])), ...w } : w;
        if (await k.los({ ...befehl, werte: voll }, "Gespeichert")) { const neu = k.daten().neu; if (neu) offen = neu; f.close(); holen(); } else f.sagen(k.fehler());
      }));
      return f;
    };
    const planen = (z) => {
      const tagfeld = el("input", { type: "date", value: k.daten().heute });
      const f = fenster(k, `${z.name} planen`, el("form", { className: "buchform", onsubmit: async (e) => { e.preventDefault(); if (await k.los({ aktion: "rezept_planen", tag: tagfeld.value, rezept: z.id, portionen: z.portionen }, "Steht im Speiseplan")) f.close(); else f.sagen(k.fehler()); } }, el("label", {}, "Tag", tagfeld), haupt("Eintragen")));
    };
    function rezept(z) {
      const auf = offen === z.id, darf = k.daten().darf;
      const li = el("li", {}, el("button", { type: "button", className: "wer", "aria-expanded": auf, onclick: () => { offen = auf ? 0 : z.id; malen(); } }, el("b", { textContent: z.name }), el("span", { className: "marken" },
        !z.zutaten.length && !z.drin.length ? el("span", { className: "marke", textContent: "Noch ohne Zutaten" }) : el("span", { className: "marke " + (z.geht ? "gut" : "warn"), textContent: z.geht ? "Alles da" : z.gehtmitliste ? "Rest steht auf der Einkaufsliste" : z.fehlen === 1 ? "1 Zutat fehlt" : `${z.fehlen} Zutaten fehlen` }),
        z.kosten ? el("span", { className: "marke", textContent: k.geld(z.kosten) }) : null, z.kalorien ? el("span", { className: "marke", textContent: Math.round(z.kalorien) + " kcal" }) : null)));
      if (!auf) return li;
      const abschnitte = [...new Set(z.zutaten.map((x) => x.abschnitt))];
      const portion = (n) => los({ aktion: "rezept_portionen", id: z.id, menge: n });
      const zutat = (x) => el("li", { className: "zeile" }, el("span", {}, el("b", { textContent: `${x.ungefaehr || (x.menge ? k.mit(x.menge * z.portionen / z.basis, x.einheit) : "")} ${x.name}`.trim() }), x.notiz || x.fehlt ? el("small", { textContent: [x.notiz, x.fehlt ? `${k.mit(x.fehlt, x.einheit)} fehlt` : ""].filter(Boolean).join(" · ") }) : null),
        el("i", { className: "punkt " + (x.fehlt ? "warn" : "gut"), title: x.fehlt ? "Fehlt" : "Da" }), darf ? leicht("Ändern", () => {
          const f = eintragen(x.name, ZUTAT, { id: x.id, product_id: x.produkt, amount: x.menge, qu_id: x.eh, variable_amount: x.ungefaehr, note: x.notiz, ingredient_group: x.abschnitt, not_check_stock_fulfillment: x.egal, only_check_single_unit_in_stock: x.etwas }, { aktion: "rezept_zutat", id: x.id, rezept: z.id });
          f.append(sicher("Zutat entfernen", "Wirklich entfernen?", async () => { if (await los({ aktion: "rezept_zutat_weg", id: x.id }, "Entfernt")) f.close(); }));
        }) : null);
      const auch = auswahl(r.rezepte.filter((y) => y.id !== z.id && !z.drin.some((q) => q.rezept === y.id)), null, "Anderes Rezept einbauen");
      auch.onchange = () => auch.value && los({ aktion: "rezept_dazu", rezept: z.id, drin: Number(auch.value) }, "Eingebaut");
      li.append(el("div", { className: "mehr" },
        el("div", { className: "stufen mitte" }, el("button", { type: "button", textContent: "−", "aria-label": "Eine Portion weniger", disabled: z.portionen <= 1, onclick: () => portion(z.portionen - 1) }), el("b", { textContent: `${z.portionen.toLocaleString("de-DE")} ${z.portionen === 1 ? "Portion" : "Portionen"}` }), el("button", { type: "button", textContent: "+", "aria-label": "Eine Portion mehr", onclick: () => portion(z.portionen + 1) })),
        ...abschnitte.flatMap((a) => [a ? el("h3", { textContent: a }) : null, el("ul", {}, ...z.zutaten.filter((x) => x.abschnitt === a).map(zutat))]).filter(Boolean),
        z.drin.length ? el("ul", {}, ...z.drin.map((n) => el("li", { className: "zeile" }, el("span", {}, el("b", { textContent: r.rezepte.find((y) => y.id === n.rezept)?.name || "?" }), el("small", { textContent: "Rezept im Rezept" })), darf ? sicher("Entfernen", "Wirklich?", () => los({ aktion: "rezept_raus", id: n.id }, "Entfernt")) : null))) : null,
        z.text ? el("p", { className: "text", textContent: z.text }) : null,
        el("div", { className: "knoepfe" }, z.zutaten.length || z.drin.length ? sicher("Kochen", "Zutaten jetzt abbuchen?", () => los({ aktion: "rezept_kochen", id: z.id }, "Zutaten abgebucht")) : null, z.fehlen ? leicht("Fehlendes auf die Einkaufsliste", () => los({ aktion: "rezept_fehlendes", id: z.id }, "Steht auf der Einkaufsliste")) : null, leicht("Einplanen", () => planen(z))),
        darf ? el("div", { className: "knoepfe" }, leicht("Zutat dazu", () => eintragen("Zutat", ZUTAT, {}, { aktion: "rezept_zutat", rezept: z.id })), leicht("Bearbeiten", () => eintragen("Rezept bearbeiten", REZEPT, { id: z.id, name: z.name, base_servings: z.basis, product_id: z.ergibt, not_check_shoppinglist: z.ohneliste, description: z.text }, { aktion: "rezept_speichern", id: z.id })),
          leicht("Kopieren", () => los({ aktion: "rezept_kopieren", id: z.id }, "Kopiert")), sicher("Löschen", "Endgültig löschen?", () => los({ aktion: "rezept_loeschen", id: z.id }, "Gelöscht")), r.rezepte.length > 1 ? auch : null) : null));
      return li;
    }
    function malen() {
      if (wo === "plan") return plan(k, feld, r);
      feld.replaceChildren(...[k.daten().darf ? haupt("Rezept anlegen", () => eintragen("Rezept anlegen", REZEPT, { base_servings: 1 }, { aktion: "rezept_speichern" })) : null, r.rezepte.length ? el("ul", {}, ...r.rezepte.map(rezept)) : leer("Es gibt noch keine Rezepte.")].filter(Boolean));
    }
    holen();
  }
  function plan(k, feld, r) {
    let anker = k.daten().heute;
    const schieben = (n) => { const t = new Date(anker + "T12:00"); t.setDate(t.getDate() + n); anker = t.toISOString().slice(0, 10); holen(); };
    const los = async (befehl, text) => { if (await k.los(befehl, text)) holen(); };
    async function holen() {
      const w = await k.holen({ aktion: "woche", tag: anker });
      if (!feld.isConnected) return;
      if (!w) return feld.replaceChildren(leer(k.fehler()));
      const kurz = (s) => new Date(s + "T00:00").toLocaleDateString("de-DE", { day: "numeric", month: "short" });
      const namen = new Map(r.rezepte.map((x) => [x.id, x.name])), waren = new Map(k.daten().alle.map((x) => [x.id, x]));
      const eintrag = (e) => el("li", { className: "zeile" + (e.fertig ? " weg" : "") }, el("button", { type: "button", className: "haken", role: "checkbox", "aria-checked": e.fertig, onclick: () => los({ aktion: "rezept_geplant", id: e.id, fertig: !e.fertig }) }, el("i", { "aria-hidden": "true" }),
        el("span", {}, e.art === "recipe" ? namen.get(e.rezept) || "Gelöschtes Rezept" : e.art === "product" ? `${waren.get(e.produkt)?.name || "?"}: ${k.mit(e.menge, waren.get(e.produkt)?.einheit || ["", ""])}` : e.notiz, e.art === "recipe" ? el("small", { textContent: `${e.portionen} ${e.portionen === 1 ? "Portion" : "Portionen"}` }) : null)), leicht("Entfernen", () => los({ aktion: "rezept_ausplanen", id: e.id }, "Entfernt")));
      const dazu = (t) => {
        const rezept = auswahl(r.rezepte, null, "Rezept wählen"), portionen = el("input", { type: "number", min: 1, value: 1 }), text = el("input", { maxLength: 300, placeholder: "oder etwas aufschreiben" });
        rezept.onchange = () => { portionen.value = r.rezepte.find((x) => String(x.id) === rezept.value)?.portionen || 1; };
        const f = fenster(k, new Date(t + "T00:00").toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" }), el("form", { className: "buchform", onsubmit: async (e) => {
          e.preventDefault();
          if (await k.los({ aktion: "rezept_planen", tag: t, ...(rezept.value ? { rezept: Number(rezept.value), portionen: Number(portionen.value) } : { text: text.value }) }, "Eingetragen")) { f.close(); holen(); } else f.sagen(k.fehler());
        } }, el("div", { className: "zwei" }, el("label", {}, "Rezept", rezept), el("label", {}, "Portionen", portionen)), el("label", {}, "Notiz", text), haupt("Eintragen")));
      };
      feld.replaceChildren(el("div", { className: "woche" }, leicht("‹", () => schieben(-7)), el("b", { textContent: `${kurz(w.tage[0])} bis ${kurz(w.tage[6])}` }), leicht("›", () => schieben(7))),
        ...w.tage.map((t) => { const da = w.plan.filter((e) => e.tag === t); return el("section", {}, el("div", { className: "kopf" }, el("h2", { textContent: (t === k.daten().heute ? "Heute, " : "") + new Date(t + "T00:00").toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "short" }) }), leicht("Dazu", () => dazu(t))), da.length ? el("ul", {}, ...da.map(eintrag)) : null); }));
    }
    holen();
  }

  const STIL = `
.oben { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 8px; }
select, textarea { font: inherit; width: 100%; min-width: 0; min-height: 48px; padding: 0 10px; color: var(--text); background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } textarea { padding: 10px 14px; resize: vertical; }
input[type=checkbox] { flex: none; width: 24px; height: 24px; min-height: 0; accent-color: var(--tuerkis); }
.ja { display: flex; align-items: center; gap: 10px; min-height: 44px; color: var(--text); } .breit { grid-column: 1 / -1; }
h3 { margin: 4px 0 0; font-size: .95rem; } .buchen, .buchform, .details, .ergebnis, .treffer { display: grid; gap: 12px; grid-template-columns: minmax(0, 1fr); }
.innen { padding: 4px 16px 16px; } .mehr .chips, .blatt .chips { flex-wrap: wrap; margin: 0; padding: 2px 0; } .mehr .chips button { background: var(--tief); } .chips button[aria-pressed=true], .mehr .chips button[aria-pressed=true] { background: var(--blau); }
.details ul, .mehr ul, .blatt ul, .liste ul { margin: 0; background: var(--panel); border: 1px solid var(--rand); border-radius: 12px; overflow: hidden; } .mehr ul { background: var(--tief); } .details li + li, .mehr li + li, .blatt li + li { border-top: 1px solid #222a36; }
.details .wer, .liste .wer { width: 100%; color: var(--text); }
.zeile { display: flex; align-items: center; gap: 10px; padding: 8px 12px 8px 16px; } .zeile > span { flex: 1; min-width: 0; overflow-wrap: anywhere; } .zeile > span b { display: block; font-weight: 600; color: var(--text); } .zeile small { color: var(--leise); } .zeile .haken { padding: 0; } .weg b, .weg .haken span { text-decoration: line-through; opacity: .7; }
.punkt { flex: none; width: 10px; height: 10px; border-radius: 50%; background: var(--tuerkis); } .punkt.warn { background: #fbbf24; }
.gefahr { color: #fecaca; border-color: var(--rot) !important; background: #3b1d1d !important; }
.text { white-space: pre-line; color: var(--text); } .mitte { justify-content: center; align-items: center; gap: 16px; padding: 0; color: var(--text); }
.liste { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); } .liste h2 { font-size: 1.05rem; } .liste > div, .liste > div > div:not([class]) { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); } .kopf { display: flex; align-items: center; justify-content: space-between; gap: 12px; } .woche { display: flex; align-items: center; justify-content: space-between; } .liste section { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; }
.knoepfe select { flex: 1 1 220px; width: auto; }
summary { min-height: 44px; display: flex; align-items: center; cursor: pointer; color: var(--tuerkis); } details[open] summary { margin-bottom: 8px; }
.blatt { width: min(620px, calc(100vw - 20px)); max-height: calc(100dvh - 20px); padding: 16px; color: var(--text); background: #0e141d; border: 1px solid var(--rand); border-radius: 16px; overflow-y: auto; } .blatt[open] { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); align-content: start; } .blatt::backdrop { background: rgba(0, 0, 0, .65); }
.blatt h2 { font-size: 1.15rem; } .sucher { position: relative; overflow: hidden; border-radius: 12px; background: #000; } .sucher video { display: block; width: 100%; max-height: 45dvh; object-fit: cover; }
.rahmen { position: absolute; inset: 22% 12%; border: 3px solid rgba(255, 255, 255, .85); border-radius: 14px; box-shadow: 0 0 0 100vmax rgba(0, 0, 0, .35); transition: border-color .12s, transform .12s; } .rahmen::after { content: ""; position: absolute; inset: calc(50% - 1px) 6% auto; height: 2px; background: #f87171; animation: suchen 1.6s ease-in-out infinite alternate; } @keyframes suchen { from { transform: translateY(-34px); } to { transform: translateY(34px); } }
.sucher[data-art] .rahmen { transform: scale(1.04); border-width: 5px; } .sucher[data-art] .rahmen::after { opacity: 0; } .sucher[data-art=gut] .rahmen { border-color: #22c55e; } .sucher[data-art=schlecht] .rahmen { border-color: #ef4444; }
.meldung { position: absolute; inset: auto 10px 10px; z-index: 2; display: flex; align-items: center; gap: 12px; padding: 10px 14px; color: #fff; background: #15803d; border-radius: 12px; pointer-events: none; animation: melden .16s ease-out; } .meldung.schlecht { background: #b91c1c; } .meldung.frei { position: fixed; inset: 38% auto auto 50%; translate: -50% 0; width: max-content; max-width: min(520px, calc(100vw - 48px)); padding: 16px 20px; box-shadow: 0 12px 40px rgba(0, 0, 0, .6); } .meldung .zeichen { width: 36px; height: 36px; stroke-width: 3; } .meldung span { min-width: 0; overflow-wrap: anywhere; } .meldung b, .meldung small { display: block; } @keyframes melden { from { transform: scale(.85); opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .rahmen::after, .meldung { animation: none; } }
.sucher[hidden], .meldung[hidden] { display: none; }
.treffer { padding: 14px; background: var(--panel); border: 1px solid var(--rand); border-radius: 14px; } .treffer > h3 { font-size: 1.1rem; margin: 0; } .treffer > small { margin-top: -8px; color: var(--leise); } .zuletzt:empty { display: none; } .zuletzt li { padding: 10px 16px; color: var(--leise); } .zuletzt li:first-child { color: var(--tuerkis); }
.leise { color: var(--leise); margin: 0; } .blatt h2 { display: flex; align-items: center; gap: 10px; }
.zeichen { flex: none; width: 28px; height: 28px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; } .zeichen.rein { color: var(--tuerkis); } .zeichen.raus { color: #fbbf24; } .zeichen.schau { color: #7ab0ff; } .zeichen.rest { color: #c4b5fd; }
.zweck { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; } .zweck + .zweck { margin-top: 16px; } .zweck h3 { color: var(--leise); } .zweck ~ .leise { margin-top: 16px; font-size: .9rem; }
.karten { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 8px; } .karte { display: flex; align-items: center; gap: 14px; min-height: 64px; padding: 10px 14px; text-align: left; white-space: normal; background: var(--panel); border: 1px solid var(--rand); border-radius: 12px; } .karte:hover { border-color: var(--blau); } .karte span { min-width: 0; } .karte b, .karte small { display: block; } .karte small { color: var(--leise); }
.bewirkt { padding: 12px 14px; background: var(--panel); border-left: 3px solid var(--tuerkis); border-radius: 0 10px 10px 0; } input.kurz { flex: none; width: 84px; min-width: 0; padding: 0 10px; } .blatt .zeile .leicht { flex: none; min-width: 44px; }
`;
  window.kiraBestandMehr = { STIL, tastatur, buchen, details, scannen, stamm, verlauf, rezepte, chips, sicher };
})();
