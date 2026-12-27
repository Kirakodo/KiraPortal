// Baut Icons, Banner und Schaubild neu: node docs/grafik/bauen.js (braucht Playwright)
const { chromium } = require("playwright");
const path = require("path"), fs = require("fs");
const wurzel = path.join(__dirname, "../.."), marke = path.join(wurzel, "custom_components/kiraportal/brand");
(async () => {
  const b = await chromium.launch();
  const svg = fs.readFileSync(path.join(wurzel, "custom_components/kiraportal/web/logo.svg"), "utf8");
  for (const [name, px] of [["icon", 256], ["icon@2x", 512]]) {
    const s = await b.newPage({ viewport: { width: px, height: px } });
    await s.setContent(`<style>body{margin:0}svg{display:block;width:${px}px;height:${px}px}</style>${svg}`);
    await s.screenshot({ path: path.join(marke, name + ".png"), omitBackground: true });
  }
  // Fürs Handy mit dunklem Grund. Die Maske lässt mehr Rand, weil Android sie rund oder eckig zuschneidet
  for (const [name, px, teil] of [["app-192", 192, .9], ["app-512", 512, .9], ["app-maske", 512, .8]]) {
    const s = await b.newPage({ viewport: { width: px, height: px } });
    await s.setContent(`<style>body{margin:0;height:${px}px;display:grid;place-items:center;background:#0a0f1a}svg{width:${px * teil}px;height:${px * teil}px}</style>${svg}`);
    await s.screenshot({ path: path.join(wurzel, "custom_components/kiraportal/web", name + ".png") });
  }
  for (const [name, mal] of [["logo", 1], ["logo@2x", 2]]) { // mit Schriftzug, lesbar auf hell und dunkel
    const s = await b.newPage({ viewport: { width: 640, height: 160 }, deviceScaleFactor: mal });
    await s.setContent(`<style>body{margin:0;height:160px;display:flex;align-items:center;gap:18px;font:800 82px Inter,"Segoe UI",sans-serif;letter-spacing:-.03em;color:#3b82f6}svg{width:152px;height:152px;flex:none}</style>${svg}KiraPortal`);
    await s.screenshot({ path: path.join(marke, name + ".png"), omitBackground: true });
  }
  for (const [name, w, h] of [["banner", 1280, 320], ["aufbau", 1280, 430]]) {
    const s = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2 });
    await s.goto("file://" + path.join(__dirname, name + ".html"));
    await s.screenshot({ path: path.join(wurzel, "docs/bilder", name + ".png") });
  }
  await b.close();
})();
