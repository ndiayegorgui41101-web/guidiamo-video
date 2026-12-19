// Cattura una parte dei fotogrammi (per renderizzare in parallelo): node cattura_parti.mjs url cartella da a [tempi]
import { createRequire } from "module"; const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const [url, out, a, b, only] = [process.argv[2], process.argv[3], +process.argv[4], +process.argv[5], process.argv[6]];
const fs = require("fs"); fs.mkdirSync(out, { recursive: true });
const br = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
const p = await br.newPage({ viewport: { width: 1080, height: 1920 } });
p.on("pageerror", e => console.log("ERR", e.message));
await p.goto(url); await p.waitForFunction(() => window.READY === true, null, { timeout: 120000 });
const jobs = only ? only.split(",").map((t, i) => [i, +t]) : [...Array(b - a).keys()].map(k => [a + k, (a + k) / 30]);
for (const [i, t] of jobs) {
  const data = await p.evaluate(t => { window.seekTo(t); return document.querySelector("canvas").toDataURL("image/png"); }, t);
  fs.writeFileSync(`${out}/f${String(i).padStart(4, "0")}.png`, Buffer.from(data.split(",")[1], "base64"));
}
await br.close();
