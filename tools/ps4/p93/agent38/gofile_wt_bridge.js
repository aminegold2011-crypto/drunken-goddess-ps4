#!/usr/bin/env node
/*
 * agent-38 p93 helper: gofile.io X-Website-Token ("wt") bridge.
 *
 * gofile.io's public web client (https://gofile.io/js/wt.obf.js) exposes a
 * global generateWT(accountToken) function; every API request must carry its
 * output in the X-Website-Token header (see /js/services/contents.js).  This
 * bridge loads that public script in a minimal VM sandbox (only navigator
 * fields + standard globals) and prints the token for one account token.
 *
 * Usage:
 *   node gofile_wt_bridge.js <wt.obf.js> <accountToken> [userAgent] [language]
 *
 * Output: exactly one lowercase 64-hex token line on stdout.  Errors go to
 * stderr with exit code 2; never prints the account token itself.
 */
'use strict';

const fs = require('fs');
const vm = require('vm');

const [, , wtPath, accountToken, userAgentArg, languageArg] = process.argv;
if (!wtPath || !accountToken) {
  process.stderr.write('usage: node gofile_wt_bridge.js <wt.obf.js> <accountToken> [userAgent] [language]\n');
  process.exit(2);
}
const userAgent = userAgentArg || 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36';
const language = languageArg || 'en-US';

let code;
try {
  code = fs.readFileSync(wtPath, 'utf8');
} catch (error) {
  process.stderr.write('cannot read wt script: ' + error.message + '\n');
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
  vm.runInContext(code, sandbox, { timeout: 5000 });
} catch (error) {
  process.stderr.write('wt script failed: ' + error.message + '\n');
  process.exit(2);
}
const generate = sandbox.generateWT || (sandbox.window && sandbox.window.generateWT);
if (typeof generate !== 'function') {
  process.stderr.write('wt script did not define generateWT()\n');
  process.exit(2);
}
try {
  const token = generate(accountToken);
  if (typeof token !== 'string' || !/^[0-9a-f]{64}$/.test(token)) {
    process.stderr.write('generateWT returned unexpected value\n');
    process.exit(2);
  }
  process.stdout.write(token + '\n');
} catch (error) {
  process.stderr.write('generateWT threw: ' + error.message + '\n');
  process.exit(2);
}
