import http from 'node:http';
import { defineConfig, type Connect } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

// /api goes to the engine's server (python -m analog.engine.serve in AnalogEngine/). Done here rather than with server.proxy, which
// prints an error for every request while the engine is not running; the app only needs to see that there is no answer.
const ENGINE = { host: '127.0.0.1', port: Number(process.env.ANALOG_ENGINE_PORT ?? 8765) };
const toEngine: Connect.NextHandleFunction = (req, res) => {
  const out = http.request({ ...ENGINE, path: `/api${req.url}`, method: req.method, headers: req.headers }, (answer) => { res.writeHead(answer.statusCode ?? 502, answer.headers); answer.pipe(res); });
  out.on('error', () => { res.statusCode = 502; res.end(); });
  req.pipe(out);
};
const engine = { name: 'analog-engine', configureServer: (server: { middlewares: Connect.Server }) => { server.middlewares.use('/api', toEngine); }, configurePreviewServer: (server: { middlewares: Connect.Server }) => { server.middlewares.use('/api', toEngine); } };
export default defineConfig({ plugins: [react(), tailwindcss(), engine], base: './' });
