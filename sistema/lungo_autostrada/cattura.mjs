import { createRequire } from "module"; const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const [url, out, fps, t0, t1, only] = [process.argv[2], process.argv[3], +process.argv[4], +process.argv[5], +process.argv[6], process.argv[7]];
const fs = require("fs"); fs.mkdirSync(out, { recursive: true });
const b = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
p.on("pageerror", e => console.log("ERR", e.message));
await p.goto(url); await p.waitForFunction(() => window.READY === true, null, { timeout: 120000 });
const f0 = Math.round(t0 * fps), f1 = Math.round(t1 * fps);
const frames = only ? only.split(",").map(x => Math.round(+x * fps)) : [...Array(f1 - f0).keys()].map(i => i + f0);
const t = Date.now();
for (const f of frames) {
  const data = await p.evaluate(t => { window.seekTo(t); return document.querySelector("canvas").toDataURL("image/jpeg", 0.92); }, f / fps);
  fs.writeFileSync(`${out}/f${String(f).padStart(5, "0")}.jpg`, Buffer.from(data.split(",")[1], "base64"));
}
console.log("frames", frames.length, "sec", (Date.now() - t) / 1000);
await b.close();
