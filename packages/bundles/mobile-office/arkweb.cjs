// One short-lived loopback origin per probe or conversion. Only the signed
// browser worker sees this job's inputs. No URL is resolved to a local path.
'use strict';
const http = require('node:http');
const {randomUUID, createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const {once} = require('node:events');
const {pipeline} = require('node:stream/promises');

const tickets = () => path.resolve(os.tmpdir(), '../../mh-office');
const failure = () => Object.assign(new Error('Office browser worker unavailable'), {code:'unavailable'});
const page = '<!doctype html><meta charset="utf-8"><script src="start.js"></script>';
const start = `
const worker = new Worker('worker.js');
// An aborted Node worker loses its sockets even when finally never runs.
function closeJob() {
  worker.terminate();
  document.title = 'office-closed';
}
fetch('lifetime').then(closeJob, closeJob);
worker.onerror = () => fetch('failed', {method:'POST', body:'unavailable'});
worker.onmessage = () => worker.terminate();
`;
const check = `
(async () => {
  const bytes = Uint8Array.from('0061736d010000000105016000017f0302010007070103666f6f00000a06010400412a0b'.match(/../g), h => parseInt(h,16));
  const memory = new WebAssembly.Memory({initial:1, maximum:65536, shared:true});
  if (!crossOriginIsolated || !(memory.buffer instanceof SharedArrayBuffer)) throw Error();
  const value = new WebAssembly.Instance(new WebAssembly.Module(bytes)).exports.foo();
  await fetch('probe', {method:'POST', body:String(value)});
})().catch(() => fetch('failed', {method:'POST', body:'unavailable'}));
`;

async function read(req, limit) {
  let size = 0;
  const chunks = [];
  for await (const chunk of req) {
    if ((size += chunk.length) > limit) throw failure();
    chunks.push(chunk);
  }
  return Buffer.concat(chunks);
}

async function serve(dir, job, timeout) {
  const id = randomUUID();
  const ticket = path.join(dir, id + '.web');
  const prefix = '/' + randomUUID() + '/';
  const done = Promise.withResolvers();
  let origin;
  async function handle(req, res) {
    const send = (status, data = '', type = 'text/plain') => {
      res.writeHead(status, {'Content-Type':type});
      res.end(data);
    };
    if (req.headers.host !== origin.slice(7) || !req.url.startsWith(prefix)) return send(404);
    if (req.headers.origin && req.headers.origin !== origin) return send(403);
    const name = req.url.slice(prefix.length);
    res.setHeader('Cross-Origin-Opener-Policy', 'same-origin');
    res.setHeader('Cross-Origin-Embedder-Policy', 'require-corp');
    res.setHeader('Cross-Origin-Resource-Policy', 'same-origin');
    res.setHeader('Referrer-Policy', 'no-referrer');
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Cache-Control', 'no-store');
    // Emscripten's embind creates its method invokers with new Function.
    // Limit that permission to the Kit worker and its pthreads, never the page.
    const kit = job && (name === 'worker.js' || name === 'dsoffice.cjs');
    const script = kit ? "'unsafe-eval'" : "'wasm-unsafe-eval'";
    res.setHeader('Content-Security-Policy', `default-src 'none'; frame-ancestors 'none'; script-src 'self' ${script}; worker-src 'self'; connect-src 'self'`);
    if (req.method === 'GET') {
      if (name === 'lifetime') return; // held until server.closeAllConnections()
      if (name === '') return send(200, page, 'text/html');
      if (name === 'start.js') return send(200, start, 'text/javascript');
      if (name === 'worker.js' && !job) return send(200, check, 'text/javascript');
      if (!job) return send(404);
      if (name === 'input') return send(200, job.input, 'application/octet-stream');
      if (name === 'job') return send(200, JSON.stringify(job.config), 'application/json');
      if (job.fonts.has(name)) return send(200, job.fonts.get(name), 'application/octet-stream');
      const file = job.files.get(name);
      if (!file) return send(404);
      res.writeHead(200, {'Content-Type':file.type,'Content-Length':fs.statSync(file.path).size});
      await pipeline(fs.createReadStream(file.path), res);
      return;
    }
    if (req.method !== 'POST' || req.headers.origin !== origin) return send(403);
    if (name === 'failed') {
      const reason = (await read(req, 96)).toString();
      const code = ['input-too-large','output-too-large','invalid-document','unsupported-format','invalid-output','timeout','unavailable'].includes(reason) ? reason : 'failed';
      send(200);
      done.reject(Object.assign(new Error('Office browser conversion failed'), {code}));
    } else if (!job && name === 'probe') {
      const value = (await read(req, 8)).toString();
      send(200);
      if (value === '42') done.resolve(42);
      else done.reject(failure());
    } else if (job && name === 'fonts') {
      const paths = job.loader.resolve(JSON.parse(await read(req, 1024 * 1024)));
      send(200, JSON.stringify(paths), 'application/json');
    } else if (job && name === 'image') {
      const png = await read(req, job.remaining);
      job.saveImage(png);
      send(200);
    } else if (job && name === 'result') {
      const data = await read(req, job.images ? 1024 * 1024 : job.remaining);
      const result = job.finish(data);
      send(200);
      done.resolve(result);
    } else send(404);
  }
  const server = http.createServer((req, res) => {
    handle(req, res).catch(() => { res.destroy(); done.reject(failure()); });
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  origin = 'http://127.0.0.1:' + server.address().port;
  const timer = setTimeout(() => done.reject(failure()), timeout);
  try {
    fs.writeFileSync(ticket + '.tmp', origin + prefix, {mode:0o600, flag:'wx'});
    fs.renameSync(ticket + '.tmp', ticket);
    return await done.promise;
  } finally {
    clearTimeout(timer);
    server.close();
    server.closeAllConnections();
    fs.rmSync(ticket, {force:true});
    fs.rmSync(ticket + '.tmp', {force:true});
  }
}

exports.probe = (dir = tickets()) => serve(dir, null, 12000);
exports.run = async function run(data, document, api) {
  const {bytes, options, extension, engine, fontFaces, fontCache, operation} = data;
  const images = operation.kind === 'images';
  const fonts = new Map();
  const install = (name, content) => {
    if (!/^[\w.-]+$/.test(name)) throw failure();
    fonts.set('font/' + name, content);
    return name;
  };
  const loader = api.createFontLoader(options, document, install, fontFaces, fontCache);
  if (extension === 'pdf') api.preloadPdfFonts(options, fontFaces, install);
  const pdfFonts = [...fonts.keys()].map(key => key.slice(5));
  const {fontFallbacks, initialFontFamilies, maxImageResolution, maxOutputBytes, timeoutMs} = options;
  const {format, recalculate, sheet, pages, range, dpi, maxPages, maxDimension, maxPixels} = operation;
  const config = {
    extension, operation:{format, recalculate, sheet, pages, range, dpi, maxPages, maxDimension, maxPixels, inputPath:'', outputDir:''},
    options:{fontFallbacks, initialFontFamilies, maxImageResolution, maxOutputBytes, timeoutMs},
    pdfFonts, families:[...document.families], images,
    hash:createHash('sha256').update(bytes).digest('hex'),
    engine:{programDirectory:engine.programDirectory, loader:'dsoffice.cjs',
      wasm:'dsoffice.wasm', data:'dsoffice.data', metadata:'dsoffice.data.js.metadata'}
  };
  const files = new Map([
    ['worker.js', {path:path.join(__dirname, 'mh-worker.js'), type:'text/javascript'}],
    ['dsoffice.cjs', {path:engine.loader, type:'text/javascript'}],
    ['dsoffice.data', {path:engine.data, type:'application/octet-stream'}],
    ['dsoffice.wasm', {path:engine.wasm, type:'application/wasm'}],
    ['dsoffice.data.js.metadata', {path:engine.metadata, type:'application/json'}],
  ]);
  const saved = [];
  const job = {
    input:bytes, config, files, fonts, loader, images, remaining:options.maxOutputBytes,
    saveImage(png) {
      if (!images || saved.length >= operation.maxPages || !png.subarray(0,8).equals(Buffer.from('89504e470d0a1a0a','hex'))) throw failure();
      const target = path.join(operation.outputDir, 'page-' + String(saved.length+1).padStart(4,'0') + '.png');
      fs.writeFileSync(target, png, {flag:'wx', mode:0o600});
      this.remaining -= png.length;
      saved.push(target);
    },
    finish(output) {
      if (!images) {
        api.validateOutput(output, operation.format);
        return {output, missingFonts:loader.missingFonts};
      }
      const meta = JSON.parse(output);
      if (!saved.length || meta.images.length !== saved.length || meta.sourceSha256 !== config.hash) throw failure();
      meta.inputPath = operation.inputPath;
      meta.missingFonts = loader.missingFonts;
      meta.images.forEach((image, i) => { image.path = saved[i]; });
      return {images:meta};
    }
  };
  const result = await serve(tickets(), job, options.timeoutMs);
  return {result, entries:loader.cacheEntries};
};
