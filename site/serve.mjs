// Serves the built website on this Mac: node site/serve.mjs [FOLDER ...] [--port 4321]
// The first folder that has a file wins. A browser does not run WebAssembly from a file it opened itself.
import { createServer } from 'node:http'
import { createReadStream, realpathSync } from 'node:fs'
import { readFile, stat } from 'node:fs/promises'
import { extname, join, normalize, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

/** Where site/build.mjs puts the site. */
export const BUILT = fileURLToPath(new URL('../build/site', import.meta.url))
const types = { '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.json': 'application/json', '.wasm': 'application/wasm', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.avif': 'image/avif', '.mp4': 'video/mp4', '.webm': 'video/webm', '.vtt': 'text/vtt; charset=utf-8', '.txt': 'text/plain; charset=utf-8', '.md': 'text/markdown; charset=utf-8', '.woff2': 'font/woff2', '.wgsl': 'text/plain', '.xml': 'application/xml', '.dmg': 'application/x-apple-diskimage', '.zip': 'application/zip', '.symbols': 'application/octet-stream' }

async function find(roots, path) {
  for (const root of roots) {
    for (const name of [path, join(path, 'index.html')]) {
      const at = join(root, normalize(name))
      if (!at.startsWith(root)) continue
      const s = await stat(at).catch(() => null)
      if (s?.isFile()) return { at, s }
    }
  }
}

/** The rules of `_headers`, as Cloudflare reads them: a path on a line of its own, and below it what is sent along. */
async function sentAlong(roots, path) {
  const text = await find(roots, '/_headers').then(hit => hit && readFile(hit.at, 'utf8')) ?? '', out = {}
  let on = false
  for (const line of text.split('\n')) {
    if (/^\S/.test(line)) on = new RegExp(`^${line.trim().split('*').map(p => p.replace(/[.+?^${}()|[\]\\]/g, '\\$&')).join('.*')}$`).test(path)
    else if (on && /^\s+! /.test(line)) delete out[line.trim().slice(2).toLowerCase()]
    else if (on && line.includes(':')) out[line.slice(0, line.indexOf(':')).trim().toLowerCase()] = line.slice(line.indexOf(':') + 1).trim()
  }
  return out
}

/** Serves the folders `roots`, and answers with the server. With 0 as its port, it takes one that is free. */
export function serve(roots, port) {
  const server = createServer((req, res) => answer(roots, req, res))
  return new Promise((yes, no) => server.on('error', no).listen(port, '127.0.0.1', () => yes(server)))
}

async function answer(roots, req, res) {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname)
  const hit = await find(roots, path)
  if (!hit) {
    const none = await find(roots, '/404.html')
    res.writeHead(404, { 'content-type': 'text/html; charset=utf-8' })
    return none ? createReadStream(none.at).pipe(res) : res.end('Not found')
  }
  const { at, s } = hit
  if (at.endsWith('index.html') && !path.endsWith('/') && !path.endsWith('.html')) return res.writeHead(301, { location: path + '/' }).end()
  const head = { 'content-type': types[extname(at)] ?? 'application/octet-stream', ...(await sentAlong(roots, path)), 'cache-control': 'no-cache', 'accept-ranges': 'bytes' }
  const part = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range ?? '')
  if (part && (part[1] || part[2])) {
    const from = part[1] ? +part[1] : s.size - +part[2], to = part[1] && part[2] ? Math.min(+part[2], s.size - 1) : s.size - 1
    if (from > to) return res.writeHead(416, { 'content-range': `bytes */${s.size}` }).end()
    res.writeHead(206, { ...head, 'content-range': `bytes ${from}-${to}/${s.size}`, 'content-length': to - from + 1 })
    return req.method === 'HEAD' ? res.end() : createReadStream(at, { start: from, end: to }).pipe(res)
  }
  res.writeHead(200, { ...head, 'content-length': s.size })
  req.method === 'HEAD' ? res.end() : createReadStream(at).pipe(res)
}

if (realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2), at = args.indexOf('--port'), port = at < 0 ? 4321 : Number(args.splice(at, 2)[1])
  await serve(args.length ? args.map(a => resolve(a)) : [BUILT], port)
  console.log(`http://localhost:${port}`)
}
