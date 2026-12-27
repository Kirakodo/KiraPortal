// Reiter und Bereiche einer Seite. Jeder kann sie für sich umstellen: verschieben, ausblenden, breiter machen, auf andere Reiter legen.
// Gespeichert wird je Benutzer und Seite: { reiter: [{ id, titel, bereiche: [id] }], weg: [id], breite: { id: "halb" | "ganz" } }
(() => {
  if (window.kiraAnordnung) return;
  const el = (tag, w = {}, ...k) => {
    const e = document.createElement(tag);
    for (const [n, v] of Object.entries(w)) n.startsWith("on") ? e.addEventListener(n.slice(2), v) : n in e && n !== "list" ? e[n] = v : e.setAttribute(n, v);
    e.append(...k.flat().filter((x) => x != null));
    return e;
  };

  /** Wo jeder Bereich steht. Was neu dazukam, landet bei seinen Geschwistern, was gerade fehlt, behält seinen Platz. */
  function platz(bereiche, standard, gespeichert) {
    const reiter = (gespeichert?.reiter?.length ? gespeichert.reiter : standard).map((r) => ({ id: r.id, titel: r.titel, bereiche: [...(r.bereiche || [])] }));
    if (!reiter.length) reiter.push({ id: "alles", titel: "Übersicht", bereiche: [] });
    const wo = (id) => reiter.find((r) => r.bereiche.includes(id));
    const von = (b) => standard.some((s) => s.id === b.reiter) ? b.reiter : standard[0]?.id || reiter[0].id;
    for (const [i, b] of bereiche.entries()) {
      if (wo(b.id)) continue;
      const davor = bereiche.slice(0, i).reverse().find((x) => von(x) === von(b) && wo(x.id));
      let r = davor ? wo(davor.id) : reiter.find((x) => x.id === von(b));
      if (davor) { r.bereiche.splice(r.bereiche.indexOf(davor.id) + 1, 0, b.id); continue; }
      if (!r) {
        const danach = bereiche.slice(i + 1).find((x) => von(x) === von(b) && wo(x.id));
        if (danach) r = wo(danach.id);
        else { // ein neuer Reiter kommt hinter den, der auch sonst vor ihm steht
          const vor = standard.slice(0, standard.findIndex((s) => s.id === von(b))).reverse().map((s) => reiter.findIndex((x) => x.id === s.id)).find((n) => n >= 0) ?? reiter.length - 1;
          reiter.splice(vor + 1, 0, r = { id: von(b), titel: standard.find((s) => s.id === von(b))?.titel || "Weitere", bereiche: [] });
        }
      }
      r.bereiche.push(b.id);
    }
    return { reiter, weg: new Set(gespeichert?.weg || []), breite: { ...(gespeichert?.breite || {}) } };
  }

  const STIL = `
.ao { display: block; width: 100%; max-width: var(--ao-breite, 1100px); margin: 0 auto; padding: 20px 16px; box-sizing: border-box; } .ao *, .ao { box-sizing: border-box; }
.ao [hidden] { display: none !important; }
.ao-reiter { display: flex; gap: 6px; margin: 0 -16px 16px; padding: 2px 16px; overflow-x: auto; scrollbar-width: none; }
.ao-reiter button { flex: 0 0 auto; min-height: 44px; padding: 0 16px; font: inherit; white-space: nowrap; color: #a9b6c6; background: #131a24; border: 1px solid #2b3646; border-radius: 22px; cursor: pointer; } .ao-reiter button:hover { border-color: #3b82f6; } .ao-reiter button[aria-selected=true] { color: #0e1116; font-weight: 600; background: #2dd4bf; border-color: #2dd4bf; }
.ao-feld { display: grid; grid-template-columns: repeat(var(--ao-art, auto-fit), minmax(min(100%, var(--ao-min, 420px)), 1fr)); column-gap: 16px; grid-auto-rows: 4px; } .ao-feld > * { min-width: 0; align-self: start; } .ao-feld.gleich { grid-auto-rows: auto; row-gap: 16px; } .ao-feld.gleich > * { align-self: stretch; } .ao-feld > .ganz { grid-column: 1 / -1; }
.ao-kopf { margin: 0 0 10px; font-size: 1.1rem; line-height: 1.4; }
.ao-leer { padding: 32px 16px; margin: 0; text-align: center; color: #a9b6c6; }
.ao-tun { display: flex; flex-wrap: wrap; gap: 8px; } .ao button.ao-k { min-height: 44px; min-width: 44px; padding: 0 14px; font: inherit; white-space: nowrap; color: #e6edf6; background: #0a0d12; border: 1px solid #2b3646; border-radius: 10px; cursor: pointer; } .ao button.ao-k:hover:enabled { border-color: #3b82f6; } .ao button.ao-k:disabled { opacity: .4; cursor: default; } .ao button.ao-k.haupt { background: #2563eb; border-color: #2563eb; color: #fff; font-weight: 600; } .ao button.ao-k.sicher { background: #b91c1c; border-color: #ef4444; color: #fff; }
.ao-bau { display: grid; grid-template-columns: minmax(0, 1fr); gap: 14px; width: 100%; max-width: 720px; margin: 0 auto; } .ao-bau h2, .ao-bau p { margin: 0; } .ao-bau h2 { font-size: 1.2rem; } .ao-bau p { color: #a9b6c6; font-size: .9rem; } .ao-bau p.fehler { color: #f87171; }
.ao-gruppe { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; padding: 14px; background: #131a24; border: 1px solid #2b3646; border-radius: 14px; } .ao-titel { display: flex; gap: 8px; } .ao-titel input { flex: 1; min-width: 0; min-height: 44px; padding: 0 12px; font: inherit; font-size: 1rem; font-weight: 600; color: #e6edf6; background: #0a0d12; border: 1px solid #2b3646; border-radius: 10px; }
.ao-liste { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; min-height: 48px; margin: 0; padding: 0; list-style: none; } .ao-liste:empty::after { content: "Noch leer. Zieh einen Bereich hierher."; display: grid; place-items: center; min-height: 48px; color: #a9b6c6; font-size: .9rem; border: 1px dashed #2b3646; border-radius: 10px; }
.ao-zeile { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 6px; background: #0e1116; border: 1px solid #2b3646; border-radius: 12px; } .ao-zeile b { flex: 1 1 130px; min-width: 0; font-weight: 600; overflow-wrap: anywhere; } .ao-zeile.weg b { color: #a9b6c6; text-decoration: line-through; } .ao-zeile.zieht { border-color: #2dd4bf; box-shadow: 0 8px 24px rgba(0,0,0,.5); opacity: .9; }
@media (max-width: 860px) { .ao button.breit { display: none; } }
.ao-griff { flex: none; display: grid; place-items: center; width: 40px; height: 44px; color: #a9b6c6; font-size: 1.3rem; line-height: 1; cursor: grab; touch-action: none; user-select: none; -webkit-user-select: none; }
.ao-leiste { position: sticky; bottom: calc(76px + env(safe-area-inset-bottom)); z-index: 1; padding: 10px; background: rgba(19,26,36,.97); border: 1px solid #2dd4bf; border-radius: 14px; } .ao :focus-visible { outline: 2px solid #2dd4bf; outline-offset: 2px; }
`;

  /**
   * wahl: { reiter: [{id, titel}], gespeichert, speichern(anordnung | null), min, breite, voll (gleich hohe Kacheln), nurListe, gewechselt(id), leer }
   * nurListe: Die Seite zeigt sich selbst und bekommt über anwenden([id]) nur Reihenfolge und Sichtbarkeit.
   */
  window.kiraAnordnung = (wahl) => {
    const standard = wahl.reiter || [{ id: "alles", titel: "Übersicht" }];
    const leiste = el("div", { className: "ao-reiter", role: "tablist", hidden: true }), inhalt = el("div"), bau = el("div", { className: "ao-bau", hidden: true });
    const wurzel = el("div", { className: "ao" }, el("style", { textContent: STIL }), leiste, inhalt, bau);
    if (wahl.breite) wurzel.style.setProperty("--ao-breite", wahl.breite + "px");
    if (wahl.min) wurzel.style.setProperty("--ao-min", wahl.min + "px");
    wurzel.hidden = !!wahl.nurListe;
    if (wahl.voll) wurzel.style.setProperty("--ao-art", "auto-fill");
    const felder = new Map(), gebaut = new Map(); // Reiter -> Feld, Bereich -> Element
    let bereiche = [], gespeichert = wahl.gespeichert || null, da = "", will = null, leerText = "", offen = false;

    // Jeder Bereich belegt so viele schmale Zeilen, wie er hoch ist. So rücken ungleich hohe Bereiche ohne Lücken auf
    const messen = (e) => { if (!wahl.voll && e.offsetHeight) e.style.gridRowEnd = "span " + Math.ceil((e.offsetHeight + 16) / 4); };
    const hoehe = new ResizeObserver((liste) => { for (const { target } of liste) if (target.isConnected) messen(target); });

    function element(b) {
      if (typeof b.e !== "function") return b.e;
      if (!gebaut.has(b.id)) { // Schweres erst bauen, wenn der Reiter das erste Mal aufgeht
        const e = b.e();
        gebaut.set(b.id, b.kopf ? el("section", {}, el("h2", { className: "ao-kopf", textContent: b.titel }), e) : e);
      }
      return gebaut.get(b.id);
    }
    const ganz = (b, breite) => (breite[b.id] || (b.breit ? "ganz" : "halb")) === "ganz";

    function malen() {
      const stand = platz(bereiche, standard, gespeichert), kennt = new Map(bereiche.map((b) => [b.id, b]));
      if (wahl.nurListe) return wahl.anwenden(stand.reiter.flatMap((r) => r.bereiche).filter((i) => kennt.has(i) && !stand.weg.has(i)));
      const reiter = stand.reiter.map((r) => ({ ...r, bereiche: r.bereiche.filter((i) => kennt.has(i) && !stand.weg.has(i)).map((i) => kennt.get(i)) })).filter((r) => r.bereiche.length);
      // Ein gewünschter Reiter kann erst mit den nächsten Daten auftauchen
      const ziel = will && reiter.find((r) => r.id === will.reiter || r.bereiche.some((b) => b.id === will.bereich));
      if (ziel) { da = ziel.id; will = null; }
      if (!reiter.some((r) => r.id === da)) da = reiter[0]?.id || "";
      leiste.hidden = reiter.length < 2;
      const knoepfe = JSON.stringify([reiter.map((r) => [r.id, r.titel]), da]);
      if (leiste.dataset.stand !== knoepfe) {
        const fokus = leiste.contains(wurzel.getRootNode().activeElement), weg = leiste.scrollLeft;
        leiste.dataset.stand = knoepfe;
        leiste.replaceChildren(...reiter.map((r) => el("button", { type: "button", role: "tab", "aria-selected": String(r.id === da), tabIndex: r.id === da ? 0 : -1, textContent: r.titel, onclick: () => oeffnen(r.id) })));
        leiste.scrollLeft = weg;
        const an = leiste.querySelector("[aria-selected=true]");
        if (fokus) an?.focus({ preventScroll: true });
        if (an && leiste.isConnected) leiste.scrollLeft = Math.min(Math.max(leiste.scrollLeft, an.offsetLeft + an.offsetWidth + 24 - leiste.clientWidth), an.offsetLeft - 24);
      }
      for (const [id, f] of felder) if (!reiter.some((r) => r.id === id)) { f.remove(); felder.delete(id); }
      for (const r of reiter) {
        let f = felder.get(r.id);
        if (!f) { if (r.id !== da) continue; felder.set(r.id, f = el("div", { className: "ao-feld" + (wahl.voll ? " gleich" : "") })); inhalt.append(f); }
        f.hidden = r.id !== da;
        const teile = r.bereiche.map((b) => [b, element(b)]);
        if (teile.length !== f.children.length || teile.some(([, e], i) => f.children[i] !== e)) {
          // Nur anfassen, was nicht stimmt: Ein Element neu einzuhängen kostet Eingaben und Rollstände
          for (const e of [...f.children]) if (!teile.some(([, x]) => x === e)) { hoehe.unobserve(e); e.remove(); }
          teile.forEach(([, e], i) => { if (f.children[i] !== e) f.insertBefore(e, f.children[i] || null); hoehe.observe(e); });
        }
        for (const [b, e] of teile) {
          e.classList.toggle("ganz", ganz(b, stand.breite));
          if (b.kopf) e.querySelector(".ao-kopf").hidden = teile.length < 2;
          messen(e);
        }
      }
      inhalt.querySelector(".ao-leer")?.remove();
      if (!reiter.length && (leerText || bereiche.length)) inhalt.append(el("p", { className: "ao-leer", textContent: bereiche.length ? "Du hast hier alles ausgeblendet. Mit dem Stift oben holst du es zurück." : leerText }));
    }
    function oeffnen(id) {
      will = null;
      da = id;
      malen();
      wahl.gewechselt?.(id);
    }

    // ----- Umstellen
    function bearbeiten() {
      if (offen) return schliessen();
      offen = true;
      const stand = platz(bereiche, standard, gespeichert), kennt = new Map(bereiche.map((b) => [b.id, b]));
      const fehler = el("p", { className: "fehler", role: "alert", hidden: true }), gruppen = el("div", { className: "ao-bau" });
      const reiterDa = !wahl.nurListe;
      const k = (text, name, tun, klasse = "") => el("button", { type: "button", className: "ao-k " + klasse, textContent: text, "aria-label": name, title: name, onclick: tun });
      const wer = (id) => stand.reiter.find((r) => r.bereiche.includes(id));
      const sichtbar = (r) => r.bereiche.filter((i) => kennt.has(i));
      function rueck(id, um) { // einen Platz weiter, über die Grenze zum nächsten Reiter
        const r = wer(id), liste = sichtbar(r), i = liste.indexOf(id), n = stand.reiter.indexOf(r);
        const ziel = liste[i + um], neu = stand.reiter[n + um];
        if (!ziel && !neu) return;
        r.bereiche.splice(r.bereiche.indexOf(id), 1);
        if (ziel) r.bereiche.splice(r.bereiche.indexOf(ziel) + (um > 0 ? 1 : 0), 0, id);
        else um > 0 ? neu.bereiche.unshift(id) : neu.bereiche.push(id);
        zeichnen(id, um > 0 ? "runter" : "hoch");
      }
      function ziehen(ev, zeile) {
        if (ev.button) return;
        ev.preventDefault();
        // Festhalten an der Liste, nicht am Griff: Der wandert beim Ziehen im Baum und verlöre den Zeiger
        const dach = wurzel.getRootNode();
        gruppen.setPointerCapture(ev.pointerId);
        zeile.classList.add("zieht");
        let y = ev.clientY, bild = 0;
        const lauf = () => { // am Rand weiterrollen
          const tempo = y < 90 ? -10 : y > innerHeight - 170 ? 10 : 0;
          if (tempo) { scrollBy(0, tempo); legen(); }
          bild = requestAnimationFrame(lauf);
        };
        const legen = () => {
          const mitte = zeile.getBoundingClientRect(), unter = dach.elementsFromPoint(mitte.left + mitte.width / 2, y).find((e) => e !== zeile && !zeile.contains(e) && (e.matches(".ao-zeile") || e.matches(".ao-gruppe")) && gruppen.contains(e));
          if (!unter) return;
          if (unter.matches(".ao-zeile")) {
            const r = unter.getBoundingClientRect(), vor = y < r.top + r.height / 2;
            if ((vor ? unter.previousElementSibling : unter.nextElementSibling) !== zeile) unter[vor ? "before" : "after"](zeile);
          } else if (!unter.contains(zeile)) {
            const l = unter.querySelector(".ao-liste"), r = l.getBoundingClientRect();
            y < r.top + r.height / 2 ? l.prepend(zeile) : l.append(zeile);
          }
        };
        const zug = (e) => { y = e.clientY; legen(); };
        const ende = () => {
          cancelAnimationFrame(bild);
          gruppen.removeEventListener("pointermove", zug);
          for (const n of ["pointerup", "pointercancel"]) gruppen.removeEventListener(n, ende);
          // Reihenfolge aus dem Bild übernehmen. Bereiche, die es gerade nicht gibt, bleiben am Ende ihres Reiters stehen
          const listen = [...gruppen.querySelectorAll(".ao-liste")].map((l) => [...l.children].map((z) => z.dataset.id));
          stand.reiter.forEach((r, i) => { r.bereiche = [...listen[i], ...r.bereiche.filter((x) => !kennt.has(x))]; });
          zeichnen(zeile.dataset.id);
        };
        gruppen.addEventListener("pointermove", zug);
        for (const n of ["pointerup", "pointercancel"]) gruppen.addEventListener(n, ende);
        bild = requestAnimationFrame(lauf);
      }
      function zeichnen(fokus = "", knopf = "") {
        const letzter = stand.reiter.length - 1;
        gruppen.replaceChildren(...stand.reiter.map((r, n) => {
          const name = el("input", { value: r.titel, maxLength: 30, "aria-label": "Name des Reiters", oninput: () => { r.titel = name.value; } });
          const liste = sichtbar(r);
          return el("section", { className: "ao-gruppe" },
            reiterDa ? el("div", { className: "ao-titel" }, name, k("↑", `Reiter ${r.titel} nach vorn`, () => { stand.reiter.splice(n - 1, 0, ...stand.reiter.splice(n, 1)); zeichnen(); }), k("↓", `Reiter ${r.titel} nach hinten`, () => { stand.reiter.splice(n + 1, 0, ...stand.reiter.splice(n, 1)); zeichnen(); }),
              letzter ? k("✕", `Reiter ${r.titel} auflösen`, () => { stand.reiter[n ? n - 1 : 1].bereiche.push(...r.bereiche); stand.reiter.splice(n, 1); zeichnen(); }) : null) : null,
            el("ul", { className: "ao-liste" }, ...liste.map((id, i) => {
              const b = kennt.get(id), weg = stand.weg.has(id), breit = ganz(b, stand.breite);
              const zeile = el("li", { className: "ao-zeile" + (weg ? " weg" : ""), "data-id": id });
              const hoch = k("↑", `${b.titel} nach oben`, () => rueck(id, -1), "hoch"), runter = k("↓", `${b.titel} nach unten`, () => rueck(id, 1), "runter");
              hoch.disabled = !i && !n;
              runter.disabled = i === liste.length - 1 && n === letzter;
              zeile.append(el("span", { className: "ao-griff", "aria-hidden": "true", title: "Ziehen", textContent: "⠿", onpointerdown: (ev) => ziehen(ev, zeile) }), el("b", { textContent: b.titel }), hoch, runter,
                ...(reiterDa && wahl.min ? [k(breit ? "Breite: ganz" : "Breite: halb", `${b.titel}: am PC ${breit ? "über die ganze Breite" : "nebeneinander"}`, () => { stand.breite[id] = breit ? "halb" : "ganz"; zeichnen(id, "breit"); }, "breit")] : []),
                k(weg ? "Zeigen" : "Ausblenden", `${b.titel} ${weg ? "zeigen" : "ausblenden"}`, () => { weg ? stand.weg.delete(id) : stand.weg.add(id); zeichnen(id, "sicht"); }, "sicht"));
              return zeile;
            })));
        }));
        gruppen.querySelectorAll(".ao-titel").forEach((t, n) => { const [auf, ab] = t.querySelectorAll("button"); auf.disabled = !n; ab.disabled = n === letzter; });
        neu.hidden = !reiterDa || stand.reiter.length >= 12;
        if (fokus && knopf) {
          const z = [...gruppen.querySelectorAll(".ao-zeile")].find((x) => x.dataset.id === fokus), b = z?.querySelector("." + knopf);
          (b?.disabled ? z.querySelector("button:enabled") : b)?.focus({ preventScroll: true });
          z?.scrollIntoView({ block: "nearest" });
        }
      }
      const neu = k("+ Reiter", "Neuer Reiter", () => {
        stand.reiter.push({ id: "r-" + Math.random().toString(36).slice(2, 8), titel: "Neuer Reiter", bereiche: [] });
        zeichnen();
        const e = [...gruppen.querySelectorAll(".ao-titel input")].at(-1);
        e.focus();
        e.select();
      });
      async function sichern(was, knopf) {
        knopf.disabled = true;
        try {
          await wahl.speichern(was);
          gespeichert = was;
          schliessen();
        } catch (e) {
          fehler.textContent = e instanceof TypeError ? "Keine Verbindung. Bitte nochmal versuchen." : e?.message || "Das hat nicht geklappt.";
          fehler.hidden = false;
          knopf.disabled = false;
        }
      }
      const fertig = k("Speichern", "Speichern", () => sichern({
        reiter: stand.reiter.filter((r) => r.bereiche.length).map((r) => ({ id: r.id, titel: r.titel.trim() || "Ohne Namen", bereiche: r.bereiche })),
        weg: [...stand.weg], breite: stand.breite,
      }, fertig), "haupt");
      const zurueck = k("Zurücksetzen", "Zurücksetzen", () => {
        if (zurueck.classList.contains("sicher")) return sichern(null, zurueck);
        const text = (s) => { zurueck.textContent = zurueck.title = s; zurueck.setAttribute("aria-label", s); };
        zurueck.classList.add("sicher");
        text("Wirklich zurücksetzen?");
        setTimeout(() => { zurueck.classList.remove("sicher"); text("Zurücksetzen"); }, 4000);
      });
      bau.replaceChildren(el("h2", { textContent: "Seite anpassen" }), el("p", { textContent: `Zieh die Bereiche am Griff oder nimm die Pfeile.${reiterDa ? " Ein leerer Reiter verschwindet beim Speichern." : ""} Das gilt nur für dich, auf allen deinen Geräten.` }), gruppen, el("div", { className: "ao-tun" }, neu),
        fehler, el("div", { className: "ao-tun ao-leiste" }, fertig, k("Abbrechen", "Abbrechen", schliessen), gespeichert ? zurueck : null));
      zeichnen();
      bau.hidden = false;
      inhalt.hidden = leiste.hidden = true;
      wurzel.hidden = false;
      wahl.offen?.(true);
      scrollTo(0, 0);
    }
    function schliessen() {
      offen = false;
      bau.hidden = true;
      bau.replaceChildren();
      inhalt.hidden = false;
      wurzel.hidden = !!wahl.nurListe;
      wahl.offen?.(false);
      malen();
    }

    return {
      feld: wurzel,
      /** Bereiche: [{ id, titel, e: Element oder Funktion, reiter, breit, kopf }] */
      setzen(liste, wennLeer = "") {
        const oft = {};
        bereiche = liste.map((b) => { const n = oft[b.id] = (oft[b.id] || 0) + 1; return n > 1 ? { ...b, id: `${b.id}~${n}` } : b; });
        leerText = wennLeer;
        wahl.gefuellt?.(bereiche.length > 0);
        if (!offen) malen();
      },
      bearbeiten,
      reiter: () => da,
      oeffne(id) { will = { reiter: id }; if (!offen) malen(); },
      /** Den Reiter zeigen, auf dem ein Bereich liegt. */
      zu(id) { will = { bereich: id }; if (!offen) malen(); },
    };
  };
  window.kiraAnordnung.platz = platz;
})();
