// p13e_gofile_bridge.js - par13 P13-E (agent-35 round 2) gofile.io metadata bridge.
//
// Gofile's 2027 frontend signs content requests with X-Website-Token generated
// by https://gofile.io/js/wt.obf.js (globalThis.generateWT(accountToken)) and
// serves downloads only when the guest accountToken cookie is sent. This
// bridge loads the website's own generator in a Node vm context, mints a
// guest account, resolves share codes to metadata + signed links and writes:
//   - runtime.json   (work dir ONLY: token/wt/signed links - never committed)
//   - metadata.json  (sanitized: no token, no wt, no signed URL)
//
// Usage: node p13e_gofile_bridge.js <wt.obf.js> <runtime.json> <metadata.json> <code...>
'use strict';
const vm = require('vm');
const fs = require('fs');

const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36';
const [wtPath, runtimePath, metadataPath, ...codes] = process.argv.slice(2);

function loadGenerator() {
  const ctx = {
    navigator: { language: 'en-US', userAgent: UA, platform: 'Win32', languages: ['en-US'] },
    Date, Math, JSON, console, TextEncoder, TextDecoder, Uint8Array, ArrayBuffer, Buffer,
    atob: (s) => Buffer.from(s, 'base64').toString('binary'),
    btoa: (s) => Buffer.from(s, 'binary').toString('base64'),
    setTimeout, clearTimeout, performance: { now: () => Date.now() },
  };
  ctx.globalThis = ctx; ctx.window = ctx; ctx.self = ctx;
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(wtPath, 'utf8'), ctx, { timeout: 5000 });
  if (typeof ctx.generateWT !== 'function') throw new Error('generateWT missing from wt.obf.js');
  return ctx.generateWT;
}

(async () => {
  const generateWT = loadGenerator();
  const accResp = await fetch('https://api.gofile.io/accounts', { method: 'POST', headers: { 'User-Agent': UA } });
  const acc = await accResp.json();
  if (acc.status !== 'ok') throw new Error('gofile accounts failed: ' + JSON.stringify(acc));
  const token = acc.data.token;
  const runtime = {};
  const metadata = { schema: 'dgps4.par13.agent35.gofile-metadata/1', api: 'https://api.gofile.io',
    probed_utc: new Date().toISOString(), codes: {} };
  for (const code of codes) {
    const rt = { code };
    const md = { code };
    try {
      const wt = await generateWT(token);
      rt.wt_len = typeof wt === 'string' ? wt.length : 0;
      const url = `https://api.gofile.io/contents/${encodeURIComponent(code)}?page=1&pageSize=100&sortField=name&sortDirection=1`;
      const r = await fetch(url, { headers: { 'User-Agent': UA, Authorization: 'Bearer ' + token, 'X-Website-Token': wt, 'X-BL': 'en-US' } });
      const js = await r.json().catch(() => ({}));
      md.http_status = r.status;
      md.api_status = js.status;
      const d = js.data || {};
      md.folder_id = d.id;
      md.folder_name = d.name;
      md.type = d.type;
      md.public = d.public;
      md.canAccess = d.canAccess;
      md.metadata = js.metadata || null;
      md.children = [];
      const children = d.children || {};
      for (const cid of Object.keys(children)) {
        const c = children[cid];
        let host = null;
        if (c.link) { try { host = new URL(c.link).host; } catch (e) { /* ignore */ } }
        md.children.push({
          id: c.id, name: c.name, size: c.size, md5: c.md5, type: c.type,
          mimetype: c.mimetype || null, createTime: c.createTime || null,
          link_host: host, has_link: !!c.link,
        });
        if (c.link && c.type === 'file') {
          rt.token = token;
          rt.file = { id: c.id, name: c.name, size: c.size, md5: c.md5, link: c.link };
        }
      }
      console.log(`${code}: http=${md.http_status} status=${md.api_status} folder_id=${md.folder_id} ` +
        `children=${md.children.length} file=${rt.file ? rt.file.name : '-'} size=${rt.file ? rt.file.size : '-'} ` +
        `md5=${rt.file ? rt.file.md5 : '-'} host=${md.children[0] ? md.children[0].link_host : '-'}`);
    } catch (e) {
      rt.error = String((e && e.message) || e);
      md.error = rt.error;
      console.log(`${code}: ERROR ${rt.error}`);
    }
    runtime[code] = rt;
    metadata.codes[code] = md;
  }
  fs.writeFileSync(runtimePath, JSON.stringify(runtime, null, 2));
  fs.writeFileSync(metadataPath, JSON.stringify(metadata, null, 2));
})().catch((e) => { console.error('FATAL', e); process.exit(1); });
