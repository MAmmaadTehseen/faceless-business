// lab/explain3d/stills.mjs: chosen frames of the Explain3D composition with ONE browser (a still per process would load
// every asset again). Prints the seconds per frame, which also gives the render cost per shot.
// node stills.mjs <motion dir> <bundle dir> <props.json> <frames.json> <out dir>
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
const [motion, bundle, propsFile, framesFile, outDir] = process.argv.slice(2);
const require = createRequire(path.join(motion, "package.json"));
const { openBrowser, renderStill, selectComposition } = require("@remotion/renderer");
const inputProps = JSON.parse(fs.readFileSync(propsFile, "utf8"));
const frames = JSON.parse(fs.readFileSync(framesFile, "utf8"));
const chromiumOptions = { gl: process.env.REMOTION_GL || "swangle" };
const browser = await openBrowser("chrome", { chromiumOptions });
const common = { serveUrl: bundle, inputProps, puppeteerInstance: browser, chromiumOptions, timeoutInMilliseconds: 300000 };
const composition = await selectComposition({ ...common, id: process.env.COMP || "Explain3D" });
const times = {};
let bad = 0;
for (const f of frames) {
  const t = Date.now();
  try {
    await renderStill({ ...common, composition, frame: f, output: path.join(outDir, `${String(f).padStart(5, "0")}.jpg`), imageFormat: "jpeg", jpegQuality: 88,
      onBrowserLog: (l) => { if (l.type === "error") console.log(`[browser] ${l.text.slice(0, 600)}`); } });
  } catch (e) { bad++; console.log(`frame ${f} failed: ${String(e).slice(0, 800)}`); }
  times[f] = (Date.now() - t) / 1000;
  console.log(`frame ${f}: ${times[f].toFixed(1)} s`);
}
fs.writeFileSync(path.join(outDir, "times.json"), JSON.stringify(times));
await browser.close({ silent: true }).catch(() => {});
process.exit(bad ? 1 : 0);
