// Cattura 16:9 della scena: video (pezzo da t0 a t1, jpeg -> ffmpeg) oppure fotogrammi singoli (png).
// node cattura16.mjs URL out.mp4 FPS T0 T1      |  node cattura16.mjs URL cartella_png still t1,t2,...
import { createRequire } from "module"; const require = createRequire(import.meta.url);
const { chromium } = require("playwright"); const fs = require("fs"); const { spawn } = require("child_process");
const [url, out, fpsArg, a, b] = process.argv.slice(2);
const br = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
const p = await br.newPage({ viewport: { width: 1920, height: 1080 } });
p.on("pageerror", e => { console.log("ERR", e.message); process.exit(1); }); p.on("console", m => { if (m.type() === "error") console.log("console:", m.text()); });
await p.goto(url); await p.waitForFunction(() => window.READY === true, null, { timeout: 120000 });
const grab = (t, fmt) => p.evaluate(([t, fmt]) => { window.seekTo(t); return document.querySelector("canvas").toDataURL(fmt, .93); }, [t, fmt]);
if (fpsArg === "still") {
  fs.mkdirSync(out, { recursive: true });
  for (const t of a.split(",").map(Number)) { const d = await grab(t, "image/png"); fs.writeFileSync(`${out}/t${t.toFixed(2)}.png`, Buffer.from(d.split(",")[1], "base64")); }
} else {
  const fps = +fpsArg, t0 = +a, t1 = +b, n = Math.round((t1 - t0) * fps);
  const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(fps), "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", out], { stdio: ["pipe", "inherit", "inherit"] });
  const t00 = Date.now();
  for (let i = 0; i < n; i++) {
    const d = await grab(t0 + i / fps, "image/jpeg");
    if (!ff.stdin.write(Buffer.from(d.split(",")[1], "base64"))) await new Promise(r => ff.stdin.once("drain", r));
    if (i % 300 === 0) console.log(out, i, "/", n, ((Date.now() - t00) / 1000).toFixed(0) + "s");
  }
  ff.stdin.end(); await new Promise(r => ff.on("close", r));
}
await br.close();
