import { createRequire } from "module"; const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const [url, out, fps, dur, only] = [process.argv[2], process.argv[3], +process.argv[4], +process.argv[5], process.argv[6]];
const fs = require("fs"); fs.mkdirSync(out, { recursive: true });
const b = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
p.on("console", m => console.log("console:", m.text())); p.on("pageerror", e => console.log("ERR", e.message));
await p.goto(url); await p.waitForFunction(() => window.READY === true, null, { timeout: 60000 });
const times = only ? only.split(",").map(Number) : [...Array(Math.round(fps * dur)).keys()].map(i => i / fps);
let i = 0;
for (const t of times) {
  const data = await p.evaluate(t => { window.seekTo(t); return document.querySelector("canvas").toDataURL("image/png"); }, t);
  fs.writeFileSync(`${out}/f${String(i++).padStart(4, "0")}.png`, Buffer.from(data.split(",")[1], "base64"));
}
await b.close();
