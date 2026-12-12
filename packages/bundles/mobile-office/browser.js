// Compiled after the pinned LibreOfficeKit browser-compatible functions.
// All blocking requests run in the dedicated Web Worker, never on the UI.
'use strict';
const {zlibSync} = self.fflate;
const basename = name => name.split('/').pop();
const join = (_, name) => name;
let config, engineData;
const require = () => self.createLibreOfficeModule;
const readFileSync = () => {
  const data = engineData;
  engineData = undefined;
  return data;
};
const createHash = () => ({update:() => ({digest:() => config.hash})});

function exchange(endpoint, body) {
  const req = new XMLHttpRequest();
  req.open(body ? 'POST' : 'GET', endpoint, false);
  req.responseType = 'arraybuffer';
  req.send(body);
  if (req.status !== 200) throw new Error('Office resource unavailable');
  return new Uint8Array(req.response);
}

function writeFileSync(_name, bytes) {
  exchange('image', bytes);
}

function preloadPdfFonts(_options, _faces, install) {
  for (const name of config.pdfFonts) install(name, exchange('font/' + name));
}

function createFontLoader(_options, _metadata, install) {
  const loaded = new Map();
  const matches = new Map();
  return {
    missingFonts:[],
    resolve(request) {
      // Mirror Kit's conversion-local lookup cache to avoid repeated sync IPC.
      const key = JSON.stringify(request);
      if (matches.has(key)) return matches.get(key);
      const names = JSON.parse(new TextDecoder().decode(exchange('fonts', key)));
      const paths = names.map(name => {
        if (!loaded.has(name)) loaded.set(name, install(name, exchange('font/' + name)));
        return loaded.get(name);
      });
      matches.set(key, paths);
      return paths;
    }
  };
}

async function convert() {
  importScripts('dsoffice.cjs');
  config = await (await fetch('job')).json();
  const bytes = new Uint8Array(await (await fetch('input')).arrayBuffer());
  engineData = new Uint8Array(await (await fetch('dsoffice.data')).arrayBuffer());
  for (const key of ['loader', 'data', 'wasm', 'metadata']) {
    config.engine[key] = new URL(config.engine[key], self.location.href).href;
  }
  const request = {...config, bytes, document:{families:new Map(config.families)}};
  const body = config.images ? JSON.stringify(await renderImagesWithWasm(request)) : (await convertWithWasm(request)).output;
  await fetch('result', {method:'POST', body});
}
convert().catch(error => fetch('failed', {method:'POST', body:error.code || 'failed'}))
  .finally(() => self.postMessage('done'));
