#!/usr/bin/env node
/* agent-57 minimal gofile "wt" bridge: loads https://gofile.io/js/wt.obf.js in
 * a VM sandbox and prints generateWT(accountToken). Does not print the token. */
'use strict';
const fs = require('fs');
const vm = require('vm');
const [, , wtPath, accountToken, uaArg, langArg] = process.argv;
if (!wtPath || !accountToken) {
  process.stderr.write('usage: node wt_bridge.js <wt.obf.js> <accountToken> [ua] [lang]\n');
  process.exit(2);
}
const userAgent = uaArg || 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36';
const language = langArg || 'en-US';
const code = fs.readFileSync(wtPath, 'utf8');
const sandbox = {
  navigator: { userAgent, language, languages: [language] },
  window: {}, console: { log() {}, warn() {}, error() {} },
  Date, Math, String, Array, Object, Number, JSON, Boolean, RegExp, Error,
  decodeURIComponent, encodeURIComponent, parseInt, parseFloat, isNaN,
};
sandbox.globalThis = sandbox;
sandbox.self = sandbox;
try {
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox, { timeout: 5000 });
} catch (e) {
  process.stderr.write('wt script failed: ' + e.message + '\n'); process.exit(2);
}
const gen = sandbox.generateWT || (sandbox.window && sandbox.window.generateWT);
if (typeof gen !== 'function') { process.stderr.write('no generateWT\n'); process.exit(2); }
const tok = gen(accountToken);
if (typeof tok !== 'string' || !/^[0-9a-f]{64}$/.test(tok)) {
  process.stderr.write('bad wt token\n'); process.exit(2);
}
process.stdout.write(tok + '\n');
