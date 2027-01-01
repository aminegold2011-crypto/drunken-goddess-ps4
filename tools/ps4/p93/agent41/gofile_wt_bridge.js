#!/usr/bin/env node
/*
 * agent-41 p93 P93-25: gofile.io X-Website-Token ("wt") bridge.
 *
 * The public gofile web client script (https://gofile.io/js/wt.obf.js) defines
 * generateWT(accountToken).  Every public API request needs the generated
 * token in the X-Website-Token header.  This bridge evaluates that public
 * script in a minimal node:vm sandbox and prints the 64-hex token for one
 * guest account token.
 *
 * Usage: node gofile_wt_bridge.js <wt.obf.js> <accountToken> [userAgent] [language]
 * Output: one lowercase 64-hex line on stdout.  The account token is never
 * printed.  Exit code 2 on error.
 */
'use strict';

const fs = require('fs');
const vm = require('vm');

const args = process.argv.slice(2);
if (args.length < 2) {
  process.stderr.write('usage: node gofile_wt_bridge.js <wt.obf.js> <accountToken> [userAgent] [language]\n');
  process.exit(2);
}
const [wtPath, accountToken] = args;
const userAgent = args[2] || 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36';
const language = args[3] || 'en-US';

let source;
try {
  source = fs.readFileSync(wtPath, 'utf8');
} catch (err) {
  process.stderr.write('cannot read wt script: ' + err.message + '\n');
  process.exit(2);
}

const sandbox = {
  navigator: { userAgent, language, languages: [language] },
  window: {},
  console: { log() {}, warn() {}, error() {} },
  Date, Math, String, Array, Object, Number, JSON, Boolean, RegExp, Error,
  decodeURIComponent, encodeURIComponent, parseInt, parseFloat, isNaN,
};
sandbox.globalThis = sandbox;
sandbox.self = sandbox;

try {
  vm.createContext(sandbox);
  vm.runInContext(source, sandbox, { timeout: 5000 });
} catch (err) {
  process.stderr.write('wt script evaluation failed: ' + err.message + '\n');
  process.exit(2);
}
const generate = typeof sandbox.generateWT === 'function'
  ? sandbox.generateWT
  : (sandbox.window && typeof sandbox.window.generateWT === 'function' ? sandbox.window.generateWT : null);
if (!generate) {
  process.stderr.write('wt script does not define generateWT()\n');
  process.exit(2);
}
try {
  const token = generate(accountToken);
  if (typeof token !== 'string' || !/^[0-9a-f]{64}$/.test(token)) {
    process.stderr.write('generateWT returned unexpected value\n');
    process.exit(2);
  }
  process.stdout.write(token + '\n');
} catch (err) {
  process.stderr.write('generateWT threw: ' + err.message + '\n');
  process.exit(2);
}
