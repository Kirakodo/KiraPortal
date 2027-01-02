// Medikamente in der Gesundheit: kompakte Liste, Dosis ändern, absetzen und der Medikationsplan. Umgestellt wird in Gesundheit+ (ab 3.2.0).
(() => {
  if (window.kiraMedikamente) return;
  const WOCHE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
  const SLOTS = [["Morgens", 0, 10.5, "08:00"], ["Mittags", 10.5, 15, "12:00"], ["Nachmittags", 15, 17.5, "16:00"], ["Abends", 17.5, 21.5, "20:00"], ["Nachts", 21.5, 24, "22:00"]];
  const SPALTEN = ["morgens", "mittags", "abends", "zur Nacht"];
  const ANGABEN = [["wirkstoff", "Wirkstoff", "leer = Name des Medikaments"], ["handelsname", "Handelsname", "wie auf der Packung"], ["staerke", "Stärke einer Tablette", "z. B. 50 mg, dann zeigt der Plan Stückzahlen"], ["form", "Form", "z. B. Tablette"], ["einheit", "Einheit", "z. B. Stück"], ["hinweis", "Hinweis", "z. B. nüchtern"], ["grund", "Grund", "z. B. Blutdruck"]];
  const MARKEN = { neu: "Neu", wieder: "Wieder", geaendert: "Geändert" };
  const tagLang = (t) => `${t.slice(8, 10)}.${t.slice(5, 7)}.${t.slice(0, 4)}`;
  const tagKurz = (t) => tagLang(t).replace(/\d\d(\d\d)$/, "$1");
  const ohneBedarf = (n) => n.replace(/ \(bei Bedarf\)$/, "");
  const PLAN = "/api/gesundheit/medikationsplan", PDF = PLAN + ".pdf";
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const plus = (tag, n) => { const d = new Date(tag + "T12:00"); d.setDate(d.getDate() + n); return iso(d); };
  const datum = (t) => { const d = new Date(t.length > 10 ? t : t + "T12:00"); return d.toLocaleDateString("de-DE", { day: "numeric", month: "short", ...(d.getFullYear() !== new Date().getFullYear() ? { year: "numeric" } : {}) }); };
  const slot = (z) => { const h = +z.slice(0, 2) + z.slice(3, 5) / 60; return SLOTS.find((s) => h >= s[1] && h < s[2])?.[0] || "Morgens"; };
  const offen = (p) => p.umstellen || p.fragen;
  const gabenText = (gaben) => gaben.map((g) => (g.zeit === "Bedarf" ? "" : g.zeit + " Uhr ") + g.dosis).join(", ");
  const kurz = (p) => p.art === "abgesetzt" ? "Abgesetzt" : p.art === "pause" ? "Pause" : gabenText(p.gaben) + (p.gaben[0]?.zeit === "Bedarf" ? " bei Bedarf" : p.tage ? ` (${p.tage})` : "");
  const planText = (p) => (p.art === "abgesetzt" ? "Absetzen geplant ab " : p.art === "pause" ? "Pause geplant ab " : "Ab ") + datum(p.ab) + (p.art === "dosis" ? ": " + kurz(p) : "");

  // Ruhen alle Einträge, zählen nur die mit der zuletzt geltenden Dosis und Uhrzeit: sonst schaltet „Erinnerungen“ eine frühere Dosis ein
  const aktuelle = (m) => {
    const an = m.eintraege.filter((x) => x.aktiv);
    if (an.length || m.eintraege.length < 2) return an.length ? an : m.eintraege;
    const p = m.phasen.filter((x) => x.art === "dosis" && !offen(x)).pop();
    const passt = p ? m.eintraege.filter((x) => p.gaben.some((g) => g.dosis.split(" + ").includes(x.dosierung) && x.zeiten.includes(g.zeit))) : [];
    return passt.length ? passt : m.eintraege; // unklar: alle mit ihrer Dosis zeigen statt zu raten
  };

  const STIL = `
.med { border-top: 1px solid var(--rand); } .med > summary { display: grid; grid-template-columns: 28px minmax(0, 1fr) auto 14px; gap: 0 12px; min-height: 60px; padding: 8px 0; color: inherit; list-style: none; } .med > summary::-webkit-details-marker { display: none; } .med > summary::before { order: 4; width: 14px; } :where(.med > summary) > i { display: grid; place-items: center; width: 28px; height: 28px; font-style: normal; font-weight: 700; color: var(--leise); border: 1px solid var(--rand); border-radius: 50%; }
.med summary b, .med summary small { display: block; overflow-wrap: anywhere; } .med .wann { text-align: right; font-variant-numeric: tabular-nums; } .med .wann small { font-size: .8rem; }
.med summary small { white-space: pre-line; } .mehr { display: grid; gap: 12px; grid-template-columns: minmax(0, 1fr); padding: 4px 0 16px 40px; } .reihe { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; } .plant { padding: 0 0 10px 40px; } .plant small { display: block; }
.phasen li { display: grid; grid-template-columns: 92px minmax(0, 1fr) auto; gap: 4px 10px; align-items: center; padding: 6px 0; border-top: 1px solid var(--rand); overflow-wrap: anywhere; } .phasen .knopf { min-height: 40px; }
.schalter { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 48px; width: 100%; padding: 0; background: none; border: 0; text-align: left; } .schalter span { flex: none; padding: 6px 14px; font-weight: 600; border: 1px solid var(--rand); border-radius: 99px; color: var(--leise); background: var(--tief); } .schalter[aria-checked=true] span { color: #0e1116; background: var(--tuerkis); border-color: var(--tuerkis); }
.frage { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; padding: 12px; border: 1px solid #fbbf24; border-radius: 12px; }
dialog { width: min(520px, calc(100vw - 24px)); max-height: calc(100dvh - 24px); padding: 0; overflow: auto; overscroll-behavior: contain; color: inherit; background: var(--panel); border: 1px solid var(--rand); border-radius: 16px; } dialog::backdrop { background: rgba(0,0,0,.65); } dialog form { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); padding: 18px; } dialog h2 { overflow-wrap: anywhere; } dialog fieldset { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; margin: 0; padding: 0; min-width: 0; border: 0; } dialog legend { padding: 0 0 6px; color: var(--leise); font-size: .88rem; }
.slot { display: grid; grid-template-columns: 88px 104px minmax(0, 1fr); gap: 8px; align-items: center; } .slot input { padding: 8px; } .tage { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px; } .tage button, .art button { min-height: 44px; padding: 0; color: var(--leise); background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .art { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; } .tage [aria-pressed=true], .art [aria-pressed=true], .reihe [aria-pressed=true] { color: #0e1116; font-weight: 600; background: var(--tuerkis); border-color: var(--tuerkis); }
.reihe input[type=date] { flex: 1 1 140px; width: auto; } .folge { padding: 12px 14px; background: #0f2f2c; border: 1px solid #1d5f57; border-radius: 12px; } .folge ul { padding-left: 18px; list-style: disc; } .fehltext { color: var(--rot); } .ende { justify-content: flex-end; } .ende .links { margin-right: auto; }
.planzeile { padding: 12px 0; border-top: 1px solid var(--rand); display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; } .planzeile .kopf > div { flex: 1 1 60%; min-width: 0; overflow-wrap: anywhere; } .planzeile small { display: block; } .viertel { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); text-align: center; border: 1px solid var(--rand); border-radius: 10px; } .viertel div { padding: 6px 2px; overflow-wrap: anywhere; } .viertel div + div { border-left: 1px solid var(--rand); } .viertel b { display: block; font-size: 1.1rem; } .viertel .null b { font-weight: 400; color: var(--leise); } .viertel small { font-size: .8rem; }
.planwahl { display: grid; grid-template-columns: minmax(0, 1fr) 46px 46px; gap: 8px; align-items: end; } .planwahl select { width: 100%; min-width: 0; min-height: 46px; margin-top: 4px; padding: 0 10px; color: inherit; font: inherit; text-overflow: ellipsis; background: var(--tief); border: 1px solid var(--rand); border-radius: 10px; } .planwahl .knopf { min-height: 46px; padding: 0; font-size: 1.3rem; }
.frueher { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; padding: 12px; border: 1px solid #fbbf24; border-radius: 12px; } .wechsel { padding: 12px 14px; border: 1px solid var(--rand); border-radius: 12px; } .wechsel small { display: block; } .wechsel ul { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; margin-top: 10px; } .wechsel li { overflow-wrap: anywhere; }
.marke { display: inline-block; margin-right: 6px; padding: 1px 9px; font-size: .78rem; font-weight: 600; white-space: nowrap; color: var(--tuerkis); border: 1px solid var(--tuerkis); border-radius: 99px; } .marke.stopp { color: var(--rot); border-color: var(--rot); } .viertel .neu, .plantext.neu { background: #0f3f3a; } .viertel .neu b { color: var(--tuerkis); } .plantext.neu { padding: 6px 10px; border-radius: 8px; }
a.knopf { display: inline-flex; align-items: center; justify-content: center; color: inherit; text-decoration: none; } a.knopf:hover { border-color: var(--blau); }
@media (max-width: 420px) { .mehr, .plant { padding-left: 0; } .slot { grid-template-columns: 82px 96px minmax(0, 1fr); gap: 6px; } .phasen li { grid-template-columns: minmax(0, 1fr) auto; } .phasen li > small { grid-column: 1 / -1; } } @media (max-width: 360px) { .slot { grid-template-columns: 124px minmax(0, 1fr); } .slot > :first-child { grid-column: 1 / -1; } }
`;

  /** k: { el, wurzel, tun(befehl, text), senden(befehl) wirft, sagen(text), sicher(…), STATUS, OFFEN, nehmen(dosen), wannText, uhr, zumPlan() } */
  window.kiraMedikamente = (k) => {
    const { el } = k, auf = new Set();
    const knopf = (text, tun, klasse = "", m = {}) => el("button", { type: "button", className: "knopf " + klasse, textContent: text, onclick: tun, ...m });
    const heute = () => iso(new Date());

    // ----- Fragen am Stichtag
    function fragen(liste) {
      const f = liste.flatMap((m) => m.fragen.map((id) => [m, m.phasen.find((p) => p.id === id)])).filter(([, p]) => p);
      if (!f.length) return null;
      return el("section", { className: "karte" }, el("h2", { textContent: "Bitte antworten" }), ...f.map(([m, p]) => {
        const was = { abgesetzt: [`Wird ${m.titel} jetzt abgesetzt?`, "Ja, absetzen", "abgesetzt"], pause: [`Wird ${m.titel} jetzt pausiert?`, "Ja, pausieren", "pausiert"] }[p.art] || [`Gilt für ${m.titel} jetzt die neue Dosis (${kurz(p)})?`, "Ja, umstellen", "umgestellt"];
        const antwort = (ja) => k.tun({ aktion: "dosis_antwort", name: m.name, id: p.id, ja }, `${m.titel}: ${ja ? was[2] : "bleibt wie bisher"}`);
        return el("div", { className: "frage" }, el("b", { textContent: was[0] }), m.zusatz ? el("small", { textContent: m.zusatz }) : null, el("small", { textContent: `Geplant ab ${datum(p.ab)}${p.notiz ? " · " + p.notiz : ""}`.replace(/\.$/, "") + ". Bis zur Antwort bleibt die Erinnerung, wie sie ist." }),
          el("div", { className: "reihe" }, knopf(was[1], () => antwort(true), "haupt"), knopf("Nein, wie bisher", () => antwort(false)), knopf("Anderes Datum", () => dialogDosis(m, { id: p.id }))));
      }));
    }

    // ----- Kompakte Liste
    function liste(medis, dosen, plan) {
      if (!medis.length) return null;
      const zeilen = medis.map((m) => {
        const an = m.eintraege.filter((x) => x.aktiv), gilt = m.phasen.find((p) => p.id === m.gilt);
        return { m, an, gilt, weg: gilt?.art === "abgesetzt" && (!an.length || m.bedarf), naechste: an.map((x) => x.naechste).filter(Boolean).sort()[0] || "", stand: (an.find((x) => ["due", "snoozed", "missed"].includes(x.stand)) || an[0])?.stand };
      }).sort((a, b) => a.m.bedarf - b.m.bedarf || (a.naechste || "9").localeCompare(b.naechste || "9") || a.m.titel.localeCompare(b.m.titel, "de"));
      const da = zeilen.filter((z) => !z.weg), weg = zeilen.filter((z) => z.weg);
      return el("section", { className: "karte" }, el("div", { className: "kopf" }, el("h2", { textContent: "Medikamente" }), plan ? knopf("Zum Medikationsplan", k.zumPlan) : null),
        el("div", {}, ...da.map((z) => zeile(z, dosen, plan)), ...(da.length ? [] : [el("p", { textContent: "Kein laufendes Medikament." })]),
          weg.length ? el("details", { className: "med", open: auf.has("weg"), ontoggle: (ev) => { if (ev.target === ev.currentTarget) merken("weg", ev.currentTarget.open); } }, el("summary", { style: "display:flex" , textContent: `Abgesetzt (${weg.length})` }), ...weg.map((z) => zeile(z, dosen, plan))) : null));
    }
    const merken = (name, offenJetzt) => { offenJetzt ? auf.add(name) : auf.delete(name); };
    function zeile({ m, an, gilt, weg, naechste, stand }, dosen, plan) {
      const [zeichen, text, klasse] = weg ? ["✕", "", ""] : m.bedarf ? ["○", "bei Bedarf", ""] : !an.length ? ["‖", "Erinnerungen aus", ""] : stand === "scheduled" || !k.STATUS[stand] ? ["○", "", ""] : k.STATUS[stand];
      const dosis = aktuelle(m).map((x) => [x.dosierung, x.zeiten.join(", ")].filter(Boolean).join(" · ")).join(" | ");
      const t = naechste && new Date(naechste), tag = t && (iso(t) === heute() ? "heute" : iso(t) === plus(heute(), 1) ? "morgen" : datum(naechste));
      const geplant = m.phasen.filter((p) => offen(p) && p.ab > heute());
      return el("div", {}, el("details", { className: "med", open: auf.has(m.name), ontoggle: (ev) => { if (ev.target === ev.currentTarget) merken(m.name, ev.currentTarget.open); } },
        el("summary", { className: klasse }, el("i", { "aria-hidden": "true", textContent: zeichen }), el("span", {}, el("b", { textContent: m.titel }), el("small", { textContent: [m.zusatz, [dosis, text].filter(Boolean).join(" · ")].filter(Boolean).join("\n") })),
          el("span", { className: "wann" }, ...(weg ? [el("small", { textContent: "seit" }), datum(gilt.ab)] : t ? [el("small", { textContent: tag }), k.uhr(naechste)] : []))),
        mehr(m, an, weg, dosen, plan)), geplant.length ? el("div", { className: "plant" }, ...geplant.map((p) => el("small", { textContent: planText(p) }))) : null);
    }
    function mehr(m, an, weg, dosen, plan) {
      const dran = dosen.filter((d) => k.OFFEN.has(d.status) && m.eintraege.some((x) => d.id.startsWith(x.id + "@")));
      const zurueck = m.eintraege.find((x) => x.zurueck), z = m.zurueck;
      return el("div", { className: "mehr" },
        dran.length ? el("div", { className: "reihe" }, knopf(dran.length > 1 ? `Alle ${dran.length} genommen` : "Genommen", () => k.nehmen(dran), "haupt"), dran.length > 1 ? null : k.sicher("Auslassen", "Wirklich auslassen?", () => k.tun({ aktion: "auslassen", dosen: [dran[0].id] }, `${m.titel} ausgelassen`), m.titel)) : null,
        zurueck ? el("div", { className: "reihe" }, el("small", { textContent: zurueck.stand === "skipped" ? "Gerade ausgelassen." : "Gerade bestätigt." }), knopf("Zurücknehmen", () => k.tun({ aktion: "med_zurueck", id: zurueck.id }, `${m.titel}: zurückgenommen`))) : null,
        m.aenderbar ? el("div", { className: "reihe" }, ...(weg ? [knopf("Wieder beginnen", () => dialogDosis(m, {}))] : [knopf("Dosis ändern", () => dialogDosis(m, {})), knopf("Absetzen", () => dialogDosis(m, { art: "abgesetzt" }))])) : el("small", { textContent: "Dosis ändern geht hier nicht: Dieses Medikament nimmt auch jemand anderes, oder Gesundheit+ kennt es noch nicht." }),
        z ? el("div", { className: "reihe" }, el("small", { textContent: `Zuletzt geändert ${k.wannText(z.zeit)}: ${z.text}` }), knopf("Rückgängig", () => k.tun({ aktion: "dosis_rueckgaengig", name: m.name }, `${m.titel}: rückgängig gemacht`))) : null,
        ...(weg || m.bedarf ? [] : aktuelle(m).map((x, _, alle) => el("button", { type: "button", className: "schalter", role: "switch", "aria-checked": String(x.aktiv), onclick: () => k.tun({ aktion: "med_erinnern", id: x.id, an: !x.aktiv }, `${m.titel}: Erinnerungen ${x.aktiv ? "aus" : "an"}`) },
          `Erinnerungen${alle.length > 1 ? ` (${[x.dosierung, x.zeiten.join(", ")].filter(Boolean).join(", ")})` : ""}`, el("span", { textContent: x.aktiv ? "An" : "Aus" })))),
        m.phasen.length ? el("details", {}, el("summary", { textContent: "Dosisverlauf" }), el("ul", { className: "phasen" }, ...[...m.phasen].reverse().map((p) => el("li", {}, el("small", { textContent: "ab " + datum(p.ab) }),
          el("div", {}, kurz(p), offen(p) ? el("small", { textContent: " (geplant)" }) : null, p.notiz ? el("small", { style: "display:block", textContent: p.notiz }) : null), knopf("Ändern", () => dialogDosis(m, { id: p.id }), "", { "aria-label": `Eintrag ab ${datum(p.ab)} ändern` }))))) : null,
        plan ? el("div", { className: "reihe" }, knopf("Wirkstoff und Handelsname", () => angaben(plan.zeilen.find((z) => z.name === m.name) || { name: m.name, angaben: { wirkstoff: m.wirkstoff, handelsname: m.handelsname } }))) : null);
    }

    // ----- Fenster
    function fenster(bauen) {
      const form = el("form", { noValidate: true }), d = el("dialog", { "aria-label": "Medikament" }, form);
      let laeuft = false;
      const f = {
        zu: () => d.close(),
        async senden(befehl, text) {
          if (laeuft) return;
          laeuft = true;
          form.inert = true;
          try { await k.senden(befehl); d.close(); k.sagen(text); }
          catch (e) { f.fehler(e instanceof TypeError ? "Keine Verbindung. Bitte prüfen, ob es gespeichert wurde." : e?.message || "Das hat nicht geklappt."); }
          finally { laeuft = false; form.inert = false; }
        },
        fehler(t) { let p = form.querySelector(".fehltext"); if (!p) form.lastElementChild.before(p = el("p", { className: "fehltext", role: "alert" })); p.textContent = t; p.scrollIntoView({ block: "nearest" }); },
        malen: () => form.replaceChildren(...bauen(f).filter(Boolean)),
      };
      form.onsubmit = (ev) => { ev.preventDefault(); f.speichern(); };
      d.addEventListener("cancel", (ev) => { if (laeuft) ev.preventDefault(); });
      d.addEventListener("close", () => d.remove());
      k.wurzel.append(d);
      f.malen();
      d.showModal();
      return f;
    }
    function dialogDosis(m, wahl) {
      const p = m.phasen.find((x) => x.id === wahl.id), gilt = m.phasen.find((x) => x.id === m.gilt);
      const basis = [p, gilt, ...m.phasen.filter((x) => !offen(x)).reverse(), ...m.phasen].find((x) => x?.art === "dosis"), text = basis?.tage || "";
      const s = {
        weg: [], art: p?.art || wahl.art || "dosis", ab: p?.ab || heute(), notiz: p?.notiz || "", um: !(p?.fragen && p.art === "dosis" && p.ab > heute()),
        tage: text ? WOCHE.map((w) => text.split(/[,\s]+/).includes(w)) : WOCHE.map(() => true), roh: text.includes("/") ? text : "",
        slots: m.bedarf ? [{ name: "Bei Bedarf", zeit: "Bedarf", dosis: basis?.gaben[0]?.dosis || "" }] : (basis?.gaben || []).map((g) => ({ name: slot(g.zeit), ...g })),
      };
      if (!m.bedarf) {
        for (const [name, , , zeit] of SLOTS) if (name !== "Nachmittags" && !s.slots.some((x) => x.name === name)) s.slots.push({ name, zeit, dosis: "" });
        s.slots.sort((a, b) => a.zeit.localeCompare(b.zeit));
      }
      const neu = !p && gilt?.art === "abgesetzt";
      // Beim Absetzen lassen sich einzelne Einnahmen wählen, die übrigen laufen als neue Dosis weiter
      const wahlWeg = () => m.bedarf || s.art !== "abgesetzt" ? [] : s.slots.filter((x) => x.dosis.trim() && x.zeit);
      const teil = () => s.art === "abgesetzt" && s.weg.length > 0;
      // Wer eine laufende Dosis später absetzt oder pausiert, beendet sie: Ihr Eintrag bleibt, ein neuer kommt dazu
      const id = () => p && !(p.art === "dosis" && s.art !== "dosis" && s.ab > p.ab) ? p.id : undefined;
      const gaben = () => s.slots.filter((x) => x.dosis.trim() && !(teil() && s.weg.includes(x))).map((x) => ({ zeit: x.zeit, dosis: x.dosis.trim() })).sort((a, b) => a.zeit.localeCompare(b.zeit));
      const tage = () => s.roh || (s.tage.every(Boolean) ? "" : WOCHE.filter((_, i) => s.tage[i]).join(", "));
      // Was nach dem Speichern passiert, nach denselben Regeln wie in Gesundheit+
      function folge() {
        if (!s.ab) return ["Bitte ein Datum wählen."];
        const h = heute(), andere = m.phasen.filter((x) => x.id !== id()), dosisArt = s.art === "dosis" || teil(), um = teil() ? s.ab <= h : s.um, tag = s.ab === h ? "heute" : s.ab === plus(h, 1) ? "morgen" : datum(s.ab), g = gaben(), out = [];
        if (teil()) out.push(`${s.weg.map((x) => `${x.name} (${x.zeit} Uhr)`).join(" und ")} ${s.weg.length > 1 ? "entfallen" : "entfällt"}.`);
        if (dosisArt) out.push(g.length ? `Ab ${tag}: ${gabenText(g)}${tage() ? ` (${tage()})` : ""}` : "Noch keine Dosis eingetragen.");
        else if (s.art === "abgesetzt") out.push(s.ab === h ? "Ab jetzt keine Einnahme mehr." : `Letzter Tag mit Einnahme: ${datum(plus(s.ab, -1))}`);
        else out.push(`Pause ab ${tag}`);
        const neuer = andere.find((x) => !offen(x) && x.ab > s.ab && x.ab <= h);
        if (neuer) out.push(`Das ändert nur den Verlauf: Seit ${datum(neuer.ab)} gilt schon etwas Neueres, die Erinnerung bleibt.`);
        else if (s.ab > h) out.push(dosisArt && um ? "An dem Tag stellt sich die Erinnerung von selbst um. Bis dahin bleibt alles wie bisher." : "An dem Tag fragt Gesundheit+ nach und erinnert weiter wie bisher, bis du antwortest.");
        else if (dosisArt) out.push(um ? (m.bedarf ? "Die Dosis wird sofort umgestellt." : "Die Erinnerung wird sofort umgestellt.") : "Die Erinnerung bleibt auf der alten Dosis.");
        else if (!m.bedarf) out.push("Die Erinnerungen hören sofort auf.");
        if (s.art === "abgesetzt" && !teil()) for (const x of andere) if (offen(x) && x.ab > s.ab) out.push(`Entfällt: ${planText(x)}`);
        const gleich = !id() && andere.find((x) => x.ab === s.ab);
        if (gleich) out.push(`Ersetzt den bisherigen Eintrag für diesen Tag (${kurz(gleich)}).`);
        return out;
      }
      const f = fenster((f) => {
        const liste = el("ul"), neuFolge = () => liste.replaceChildren(...folge().map((t) => el("li", { textContent: t })));
        const setzen = (was) => { Object.assign(s, was); f.malen(); };
        const wahl2 = (text, an, tun, name = text) => el("button", { type: "button", "aria-pressed": String(an), "aria-label": name, textContent: text, onclick: tun });
        const tagKnopf = (text, ab) => { const b = wahl2(text, s.ab === ab, () => setzen({ ab })); b.className = "knopf"; return b; };
        neuFolge();
        const schalter = el("button", { type: "button", className: "schalter", role: "switch", "aria-checked": String(s.um), onclick: () => setzen({ um: !s.um }) }, m.bedarf ? "Dosis in der Liste mit umstellen" : "Erinnerung mit umstellen", el("span", { textContent: s.um ? "Ja" : "Nein" }));
        const feld = (x, was, m2) => el("input", { value: x[was], oninput: (ev) => { x[was] = ev.target.value; neuFolge(); }, ...m2 });
        const ziel = p ? "Eintrag ändern" : s.art === "abgesetzt" ? "absetzen" : neu ? "wieder beginnen" : "Dosis ändern";
        return [el("div", {}, el("h2", { textContent: `${m.titel}: ${ziel}` }), m.zusatz ? el("small", { textContent: m.zusatz }) : null),
          p ? el("div", { className: "art", role: "group", "aria-label": "Art" }, ...[["dosis", "Dosis"], ["abgesetzt", "Abgesetzt"], ["pause", "Pause"]].map(([a, t]) => wahl2(t, s.art === a, () => setzen({ art: a, weg: [], ...(p.art === "dosis" && p.id === m.gilt ? { ab: a === "dosis" ? p.ab : heute() } : {}) })))) : null,
          s.art !== "dosis" ? null : m.bedarf ? el("label", {}, "Dosis je Einnahme", feld(s.slots[0], "dosis", { maxLength: 60 }))
            : el("fieldset", {}, el("legend", { textContent: "Neue Dosis" }), ...s.slots.map((x) => el("div", { className: "slot" }, el("small", { textContent: x.name }), feld(x, "zeit", { type: "time", "aria-label": `${x.name}, Uhrzeit` }), feld(x, "dosis", { maxLength: 60, placeholder: "entfällt", "aria-label": `${x.name}, Dosis` }))), el("small", { textContent: "Leere Dosis heißt: Diese Einnahme entfällt." })),
          s.art !== "dosis" || m.bedarf ? null : s.roh ? el("small", { textContent: `Tage: ${s.roh}` }) : el("fieldset", {}, el("legend", { textContent: "Wochentage" }), el("div", { className: "tage" }, ...WOCHE.map((w, i) => wahl2(w, s.tage[i], () => { s.tage[i] = !s.tage[i]; f.malen(); })))),
          wahlWeg().length > 1 ? el("fieldset", {}, el("legend", { textContent: "Was absetzen?" }), el("div", { className: "reihe" }, ...[null, ...wahlWeg()].map((x) => {
            const b = wahl2(x ? `${x.name} ${x.zeit}` : "Alles", x ? s.weg.includes(x) : !s.weg.length, () => {
              const weg = !x ? [] : s.slots.filter((y) => s.weg.includes(y) !== (y === x));
              setzen({ weg: weg.length === wahlWeg().length ? [] : weg }); // alle einzeln gewählt ist dasselbe wie „Alles“
            });
            b.className = "knopf";
            return b;
          }))) : null,
          el("fieldset", {}, el("legend", { textContent: s.art === "abgesetzt" ? teil() ? "Erster Tag ohne diese Einnahme" : "Erster Tag ohne Einnahme" : "Gilt ab" }), el("div", { className: "reihe" }, tagKnopf("Heute", heute()), tagKnopf("Morgen", plus(heute(), 1)), el("input", { type: "date", value: s.ab, "aria-label": "Datum", oninput: (ev) => { s.ab = ev.target.value; neuFolge(); }, onchange: () => { if (s.ab) f.malen(); } }))),
          el("label", {}, "Notiz (freiwillig)", feld(s, "notiz", { maxLength: 500, placeholder: "z. B. vom Arzt angeordnet" })),
          s.art === "dosis" ? schalter : null,
          el("div", { className: "folge", "aria-live": "polite" }, el("b", { textContent: "Das passiert" }), liste),
          el("div", { className: "reihe ende" }, p && m.phasen.length > 1 ? (() => { const b = k.sicher("Löschen", "Wirklich löschen?", () => f.senden({ aktion: "dosis_weg", name: m.name, id: p.id }, "Eintrag gelöscht")); b.classList.add("links"); return b; })() : null,
            knopf("Abbrechen", f.zu), el("button", { className: "knopf haupt", textContent: p ? "Speichern" : s.art === "abgesetzt" ? (s.ab > heute() ? "Absetzen planen" : "Absetzen") : neu ? "Wieder beginnen" : "Dosis ändern" }))];
      });
      f.speichern = () => {
        const g = gaben(), art = teil() ? "dosis" : s.art;
        const fehler = !s.ab ? "Bitte ein Datum wählen." : art !== "dosis" ? "" : !g.length ? "Bitte eine Dosis eintragen. Zum Beenden gibt es „Absetzen“." : g.some((x) => !x.zeit) ? "Bitte eine Uhrzeit eintragen." : new Set(g.map((x) => x.zeit)).size !== g.length ? "Zwei Einnahmen haben dieselbe Uhrzeit." : !s.tage.some(Boolean) ? "Bitte mindestens einen Wochentag wählen." : "";
        if (fehler) return f.fehler(fehler);
        const wann = s.ab > heute() ? ` ab ${datum(s.ab)} geplant` : "";
        f.senden({ aktion: "dosis", name: m.name, art, ab: s.ab, notiz: s.notiz, umstellen: teil() ? s.ab <= heute() : art !== "dosis" || s.um, ...(id() ? { id: id() } : {}), ...(art === "dosis" ? { gaben: g, tage: m.bedarf ? "" : tage() } : {}) },
          `${m.titel}: ${teil() ? s.weg.map((x) => x.name).join(" und ") + " " : ""}${{ dosis: wann ? "neue Dosis" + wann : "Dosis geändert", abgesetzt: wann ? "Absetzen" + wann : "abgesetzt", pause: wann ? "Pause" + wann : "pausiert" }[s.art]}`);
      };
    }

    // ----- Medikationsplan
    // Frühere Pläne liefert Gesundheit+ ab 3.5.0. Ein gewählter Plan bleibt stehen, auch wenn sich die Seite auffrischt.
    let frueher = null, abruf = 0, karte = null;
    function plan(jetzt) {
      karte = el("section", { className: "karte" });
      const malen = (fokus = "") => {
        karte.replaceChildren(...planTeile(frueher || jetzt, waehlen).filter(Boolean));
        if (fokus) (karte.querySelector(`[data-a="${fokus}"]:not(:disabled)`) || karte.querySelector(".planwahl select"))?.focus();
      };
      const waehlen = async (ab, fokus = "") => {
        const nr = ++abruf;
        if (!ab) { frueher = null; return malen(fokus); }
        karte.setAttribute("aria-busy", "true");
        try {
          const r = await fetch(PLAN + "?stand=" + ab, { cache: "no-store" }), d = await r.json().catch(() => ({}));
          if (nr !== abruf) return;
          if (!r.ok) throw new Error(d.fehler || "Dieser Plan ließ sich nicht laden.");
          frueher = d.aktuell === false ? d : null;
        } catch (e) { if (nr === abruf) k.sagen(e instanceof TypeError ? "Keine Verbindung." : e.message, true); }
        if (nr !== abruf) return;
        karte.removeAttribute("aria-busy");
        malen(fokus);
      };
      if (frueher && !jetzt.plaene?.some((v) => v.bis && v.ab === frueher.ab && v.bis === frueher.bis)) frueher = null; // der Dosisverlauf wurde berichtigt
      malen();
      return karte;
    }
    function planwahl(p, waehlen) {
      const alle = p.plaene || [], hier = alle.findIndex((v) => v.ab === p.ab);
      if (alle.length < 2) return null;
      const wert = (v) => v.bis ? v.ab : "", pfeil = (text, name, a, v) => knopf(text, () => waehlen(wert(v), a), "", { "aria-label": name, "data-a": a, disabled: !v });
      const wahl = el("select", { onchange: (ev) => waehlen(ev.target.value, "wahl"), "data-a": "wahl" }, ...[...alle].reverse().map((v) => el("option", { value: wert(v), selected: v.ab === p.ab,
        textContent: (v.bis ? tagKurz(v.ab) + (v.bis === v.ab ? "" : ` bis ${tagKurz(v.bis)}`) : `Aktuell, seit ${tagKurz(v.ab)}`) + (v.aenderungen ? `, ${v.aenderungen} ${v.aenderungen === 1 ? "Änderung" : "Änderungen"}` : "") })));
      return el("div", { className: "planwahl" }, el("label", {}, "Welcher Plan?", wahl), pfeil("‹", "Plan davor", "aelter", alle[hier - 1]), pfeil("›", "Plan danach", "neuer", alle[hier + 1]));
    }
    function planTeile(p, waehlen) {
      const alt = p.aktuell === false, adresse = alt ? `${PDF}?stand=${p.ab}` : PDF;
      const teilbar = (() => { try { return navigator.canShare?.({ files: [new File([""], "a.pdf", { type: "application/pdf" })] }); } catch { return false; } })();
      const geb = p.geburtsdatum ? new Date(p.geburtsdatum + "T12:00").toLocaleDateString("de-DE") : "";
      const senden = async (ev) => {
        const b = ev.currentTarget;
        b.disabled = true;
        try {
          const r = await fetch(adresse);
          if (!r.ok) throw new Error("Das PDF ließ sich nicht erstellen.");
          await navigator.share({ files: [new File([await r.blob()], alt ? `Medikationsplan_frueher_${p.ab}_bis_${p.bis}.pdf` : `Medikationsplan_${p.stand.slice(0, 10)}.pdf`, { type: "application/pdf" })], title: alt ? "Früherer Medikationsplan" : "Medikationsplan" });
        } catch (e) { if (e?.name !== "AbortError") k.sagen(e instanceof TypeError ? "Keine Verbindung." : e?.message || "Das hat nicht geklappt.", true); }
        finally { b.disabled = false; }
      };
      const neu = (z, i) => z.geaendert?.[i] ? " neu" : "";
      return [el("h2", { textContent: "Medikationsplan" }), planwahl(p, waehlen),
        alt ? el("div", { className: "frueher" }, el("b", { textContent: "Früherer Plan, gilt nicht mehr" }), el("small", { textContent: `Galt vom ${tagLang(p.ab)} bis ${tagLang(p.bis)}. ${p.anmerkung || ""}` }), el("div", { className: "reihe" }, knopf("Zum aktuellen Plan", () => waehlen("", "wahl")))) : null,
        el("div", { className: "reihe" }, el("a", { className: "knopf haupt", href: adresse + (alt ? "&laden" : "?laden"), download: "", textContent: "PDF speichern" }), el("a", { className: "knopf", href: adresse, target: "_blank", rel: "noopener", textContent: "Öffnen und drucken" }), teilbar ? knopf("Senden", senden) : null),
        el("div", { className: "kopf" }, el("p", { textContent: `für ${p.person}${geb ? `, geb. am ${geb}` : ""}` }), alt ? null : knopf(geb ? "Geburtsdatum ändern" : "Geburtsdatum eintragen", () => {
          const e = el("input", { type: "date", value: p.geburtsdatum || "" });
          const f = fenster((f) => [el("h2", { textContent: "Geburtsdatum" }), el("label", {}, "Steht nur auf dem Medikationsplan", e), ende(f)]);
          f.speichern = () => f.senden({ aktion: "plan_angaben", geburtsdatum: e.value }, "Geburtsdatum gespeichert");
        })),
        p.davor ? el("div", { className: "wechsel" }, el("b", { textContent: `Änderungen ab ${tagLang(p.ab)}` }), el("small", { textContent: `gegenüber dem vorigen Plan (${tagLang(p.davor.ab)} bis ${tagLang(p.davor.bis)})` }),
          el("ul", {}, ...p.aenderungen.map((a) => el("li", {}, el("span", { className: "marke" + (a.art === "abgesetzt" || a.art === "pause" ? " stopp" : ""), textContent: a.wort }), a.titel, a.text ? el("small", { textContent: a.text }) : null)))) : null,
        el("div", {}, ...p.zeilen.map((z) => el("div", { className: "planzeile" }, el("div", { className: "kopf" }, el("div", {}, el("b", { textContent: z.wirkstoff || z.name }), el("small", { textContent: [z.handelsname, z.staerke, z.form].filter(Boolean).join(", ") }),
          z.marke ? el("small", {}, el("span", { className: "marke", textContent: MARKEN[z.marke] || z.marke }), z.vorher || "") : null),
        alt ? null : knopf("Ergänzen", () => angaben(z), "", { "aria-label": `Angaben zu ${z.name} ergänzen` })),
        z.spalten ? el("div", { className: "viertel" }, ...z.spalten.map((x, i) => el("div", { className: (x === "0" ? "null" : "") + neu(z, i) }, el("b", { textContent: x }), el("small", { textContent: SPALTEN[i] })))) : el("p", { className: "plantext" + neu(z, 0), textContent: z.text }),
        z.hinweise.length || z.grund ? el("small", { textContent: [z.hinweise.join("; "), z.grund ? `Grund: ${z.grund}` : ""].filter(Boolean).join(" · ") }) : null))),
        p.zeilen.length ? null : el("p", { textContent: alt ? "In dieser Zeit war kein Medikament eingetragen." : "Noch keine laufenden Medikamente." }), p.pausiert.length ? el("p", { textContent: `${alt ? "Damals" : "Zurzeit"} pausiert: ${p.pausiert.join(", ")}` }) : null,
        p.fehlt?.length ? el("p", { textContent: `Nicht enthalten, weil mehrere Personen es nehmen: ${p.fehlt.map(ohneBedarf).join(", ")}` }) : null,
        el("small", { textContent: alt ? "Frühere Pläne entstehen aus dem Dosisverlauf. Stimmt ein Datum nicht, ändere dort den Eintrag." : `Dosis und Zeiten kommen aus deinen Erinnerungen. ${p.hinweis}` })];
    }
    const ende = (f) => el("div", { className: "reihe ende" }, knopf("Abbrechen", f.zu), el("button", { className: "knopf haupt", textContent: "Speichern" }));
    function angaben(z) {
      const felder = ANGABEN.filter(([n]) => n in (z.angaben || {})).map(([n, t, hilfe]) => [n, t, el("input", { value: z.angaben?.[n] || "", maxLength: 200, placeholder: hilfe })]);
      const f = fenster((f) => [el("h2", { textContent: `${z.name}: Angaben` }), ...felder.map(([, t, e]) => el("label", {}, t, e)), el("small", { textContent: "Dosis, Zeiten und Erinnerungen ändern sich dadurch nicht." }), ende(f)]);
      f.speichern = () => f.senden({ aktion: "plan_angaben", name: z.name, angaben: Object.fromEntries(felder.map(([n, , e]) => [n, e.value.trim()])) }, "Angaben gespeichert");
    }
    return { fragen, liste, plan };
  };
  window.kiraMedikamente.STIL = STIL;
})();
