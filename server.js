import express from 'express';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const app = express();
const PORT = Number(process.env.PORT) || 3000;
const HOST = '0.0.0.0';

app.disable('x-powered-by');

// Serve GeoJSON, CSV, JSON, and report assets from /data
app.use(
  '/data',
  express.static(path.join(__dirname, 'data'), {
    setHeaders(res, filePath) {
      if (filePath.endsWith('.geojson')) {
        res.setHeader('Content-Type', 'application/geo+json; charset=utf-8');
      } else if (filePath.endsWith('.csv')) {
        res.setHeader('Content-Type', 'text/csv; charset=utf-8');
      }
    },
  })
);

// Serve only the static HTML atlas versions from the repository root
const htmlFiles = new Set([
  'index.html',
  'index-v2.html',
  'index-v3.html',
  'index-v4.html',
  'index-v5.html',
  'index-v6.html',
]);

app.get('/', (_req, res) => {
  res.sendFile(path.join(__dirname, 'index.html'));
});

app.get('/:page', (req, res, next) => {
  const { page } = req.params;
  if (htmlFiles.has(page)) {
    return res.sendFile(path.join(__dirname, page));
  }
  return next();
});

// Return 404 for missing data/asset requests, otherwise fall back to index.html
app.use((req, res) => {
  if (req.path.startsWith('/data/') || path.extname(req.path)) {
    return res.status(404).json({ error: 'Not found' });
  }
  return res.sendFile(path.join(__dirname, 'index.html'));
});

app.listen(PORT, HOST, () => {
  console.log(`Miyazaki Prefecture Church Map listening on http://${HOST}:${PORT}`);
});
