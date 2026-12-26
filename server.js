import express from 'express';
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const app = express();
const PORT = Number(process.env.PORT) || 3000;
const HOST = '0.0.0.0';
const DATA_DIR = path.join(__dirname, 'data');

app.disable('x-powered-by');

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.geojson': 'application/geo+json; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.csv': 'text/csv; charset=utf-8',
  '.md': 'text/markdown; charset=utf-8',
};

// In-memory cache of gzipped static payloads keyed by file path and mtime
const gzipCache = new Map();

function sendStaticCompressed(req, res, filePath) {
  let stat;
  try {
    stat = fs.statSync(filePath);
    if (!stat.isFile()) return false;
  } catch {
    return false;
  }

  const ext = path.extname(filePath).toLowerCase();
  const contentType = MIME_TYPES[ext] || 'application/octet-stream';
  const etag = `W/"${stat.size}-${Math.floor(stat.mtimeMs)}"`;

  res.setHeader('Content-Type', contentType);
  res.setHeader('ETag', etag);
  res.setHeader('Cache-Control', ext === '.html' ? 'no-store, no-cache, must-revalidate' : 'public, max-age=300');
  res.setHeader('Vary', 'Accept-Encoding');

  if (req.headers['if-none-match'] === etag) {
    res.status(304).end();
    return true;
  }

  const acceptsGzip = /\bgzip\b/.test(req.headers['accept-encoding'] || '');
  if (acceptsGzip && MIME_TYPES[ext]) {
    const cached = gzipCache.get(filePath);
    if (cached && cached.mtimeMs === stat.mtimeMs) {
      res.setHeader('Content-Encoding', 'gzip');
      res.setHeader('Content-Length', cached.buffer.length);
      res.end(cached.buffer);
      return true;
    }

    const raw = fs.readFileSync(filePath);
    const gz = zlib.gzipSync(raw, { level: zlib.constants.Z_DEFAULT_COMPRESSION });
    gzipCache.set(filePath, { mtimeMs: stat.mtimeMs, buffer: gz });
    res.setHeader('Content-Encoding', 'gzip');
    res.setHeader('Content-Length', gz.length);
    res.end(gz);
    return true;
  }

  res.sendFile(filePath);
  return true;
}

// Serve GeoJSON, CSV, JSON, and report assets from /data with gzip + ETag caching
app.use('/data', (req, res, next) => {
  if (req.method !== 'GET' && req.method !== 'HEAD') return next();
  const safePath = path.normalize(req.path).replace(/^(\.\.(\/|\\|$))+/, '');
  const fullPath = path.join(DATA_DIR, safePath);
  if (!fullPath.startsWith(DATA_DIR + path.sep)) return next();
  if (sendStaticCompressed(req, res, fullPath)) return;
  return next();
});

// Serve archived HTML atlas versions from /archive/
const archivedHtmlFiles = new Set([
  'index-v1.html',
  'index-v2.html',
  'index-v3.html',
  'index-v4.html',
  'index-v5.html',
  'index-v6.html',
]);

app.get('/', (req, res) => {
  sendStaticCompressed(req, res, path.join(__dirname, 'index.html'));
});

app.get('/index.html', (req, res) => {
  sendStaticCompressed(req, res, path.join(__dirname, 'index.html'));
});

app.get('/archive/:page', (req, res, next) => {
  const { page } = req.params;
  if (archivedHtmlFiles.has(page) && sendStaticCompressed(req, res, path.join(__dirname, 'archive', page))) {
    return;
  }
  return next();
});

// Return 404 for missing data/asset requests, otherwise fall back to index.html
app.use((req, res) => {
  if (req.path.startsWith('/data/') || path.extname(req.path)) {
    return res.status(404).json({ error: 'Not found' });
  }
  sendStaticCompressed(req, res, path.join(__dirname, 'index.html'));
});

app.listen(PORT, HOST, () => {
  console.log(`Miyazaki Prefecture Church Map listening on http://${HOST}:${PORT}`);
});
