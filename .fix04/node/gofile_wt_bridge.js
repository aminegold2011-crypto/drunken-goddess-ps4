// Minimal bridge to evaluate gofile's wt.obf.js and call generateWT(token).
const fs = require('fs');
const vm = require('vm');
const wtPath = process.argv[2];
const token = process.argv[3];
const userAgent = process.argv[4] || 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36';
const language = process.argv[5] || 'en-US';
const code = fs.readFileSync(wtPath, 'utf8');
const navigator = { userAgent, language, languages: [language] };
const ctx = {
  navigator,
  window: {},
  self: {},
  document: {},
  location: { href: 'https://gofile.io/', origin: 'https://gofile.io' },
  Date, Math, String, Number, Boolean, Array, Object, RegExp, Error,
  parseInt, parseFloat, isNaN, decodeURIComponent, encodeURIComponent,
  unescape, escape, Uint8Array, Int32Array, Uint32Array, Buffer,
  setTimeout, clearTimeout, console,
};
ctx.window = ctx;
ctx.self = ctx;
vm.createContext(ctx);
vm.runInContext(code, ctx, { timeout: 5000 });
if (typeof ctx.generateWT !== 'function') {
  console.error('generateWT not found in wt script');
  process.exit(2);
}
const out = ctx.generateWT(token);
if (typeof out !== 'string' || !/^[0-9a-f]{64}$/i.test(out)) {
  console.error('unexpected wt output: ' + String(out).slice(0, 80));
  process.exit(3);
}
process.stdout.write(out + '\n');
