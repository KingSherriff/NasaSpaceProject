import { useEffect, useRef, useState } from 'react';
import maplibregl from 'maplibre-gl';
import { allBits, cellAt, cellLat, cellLon, colorOf, fmtLat, fmtLon, inkOn, labelColor, nameOf, type Data } from './data';
import type { Result } from './filter';
import { MAP_PROJECTION, useStore } from './store';

// Imagery per body. Earth: Esri World Imagery. Moon and Mars: NASA Solar System Treks, whose tiles are equirectangular (2 x 1 tiles at
// level 0) while MapLibre wants web-mercator, so the "trek://" protocol below builds each mercator tile from the Trek tiles that cover it.
const IMAGERY: Record<string, { tiles: string; credit: string; maxzoom: number }> = {
  earth: { tiles: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', credit: 'Imagery © Esri, Maxar, Earthstar Geographics, and the GIS User Community', maxzoom: 18 },
  moon: { tiles: 'trek://Moon/EQ/LRO_WAC_Mosaic_Global_303ppd_v02/{z}/{x}/{y}', credit: 'Moon imagery: NASA / GSFC / Arizona State University (LRO WAC), via NASA Solar System Treks', maxzoom: 8 },
  mars: { tiles: 'trek://Mars/EQ/Mars_Viking_MDIM21_ClrMosaic_global_232m/{z}/{x}/{y}', credit: 'Mars imagery: NASA / JPL / USGS (Viking MDIM 2.1), via NASA Solar System Treks', maxzoom: 8 },
};
const T = 256;
const mercLat = (ty: number, n: number) => (Math.atan(Math.sinh(Math.PI * (1 - (2 * ty) / n))) * 180) / Math.PI;
let registered = false;
function registerTrek() {
  if (registered) return; registered = true;
  maplibregl.addProtocol('trek', async (params, abort) => {
    const m = /^trek:\/\/(.+)\/(\d+)\/(\d+)\/(\d+)$/.exec(params.url); if (!m) throw new Error(`Bad trek url ${params.url}`);
    const layer = m[1], z = +m[2], x = +m[3], y = +m[4], n = 2 ** z;
    const L = Math.max(0, z - 1), deg = 180 / 2 ** L, rows = 2 ** L; // Trek level with the same pixels-per-degree
    const lon0 = (x / n) * 360 - 180, lonSpan = 360 / n;
    const c0 = Math.floor((lon0 + 180) / deg + 1e-9), c1 = Math.ceil((lon0 + lonSpan + 180) / deg - 1e-9) - 1;
    const r0 = Math.max(0, Math.floor((90 - mercLat(y, n)) / deg)), r1 = Math.min(rows - 1, Math.floor((90 - mercLat(y + 1, n)) / deg - 1e-9));
    const src = new OffscreenCanvas((c1 - c0 + 1) * T, (r1 - r0 + 1) * T), sctx = src.getContext('2d')!;
    await Promise.all(Array.from({ length: (c1 - c0 + 1) * (r1 - r0 + 1) }, async (_, k) => {
      const c = c0 + (k % (c1 - c0 + 1)), r = r0 + Math.floor(k / (c1 - c0 + 1));
      const res = await fetch(`https://trek.nasa.gov/tiles/${layer}/1.0.0/default/default028mm/${L}/${r}/${c}.jpg`, { signal: abort.signal });
      if (!res.ok) return; // leave a gap rather than failing the whole tile
      sctx.drawImage(await createImageBitmap(await res.blob()), (c - c0) * T, (r - r0) * T);
    }));
    const out = new OffscreenCanvas(T, T), octx = out.getContext('2d')!;
    const sx = ((lon0 + 180) / deg - c0) * T, sw = (lonSpan / deg) * T;
    for (let j = 0; j < T; j++) { // one output row at a time: mercator rows are not evenly spaced in latitude
      const sy = Math.min(src.height - 1, Math.max(0, ((90 - mercLat(y + (j + 0.5) / T, n)) / deg - r0) * T));
      octx.drawImage(src, sx, Math.floor(sy), sw, 1, 0, j, T, 1);
    }
    return { data: await (await out.convertToBlob({ type: 'image/jpeg', quality: 0.9 })).arrayBuffer() };
  });
}

const W = 4096; // the overlay canvas covers the whole web-mercator world
const MAX_LAT = 85.0511, PIN_LAT = 84.5; // a web-mercator map stops short of the poles, so polar cells are cut off and polar pins sit at its edge
const COORDS: [[number, number], [number, number], [number, number], [number, number]] = [[-180, MAX_LAT], [180, MAX_LAT], [180, -MAX_LAT], [-180, -MAX_LAT]];
const yN = (lat: number) => { const s = Math.sin((Math.max(-MAX_LAT, Math.min(MAX_LAT, lat)) * Math.PI) / 180); return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI); };
const xN = (lon: number) => (lon + 180) / 360;
const rgb = (hex: string) => [1, 3, 5].map((k) => parseInt(hex.slice(k, k + 2), 16));
const clampLat = (v: number) => Math.max(-PIN_LAT, Math.min(PIN_LAT, v));

export default function BodyMap({ data, body, res, hidden }: { data: Data; body: string; res: Result | null; hidden: boolean }) {
  const b = data.bodies[body];
  const el = useRef<HTMLDivElement>(null), mapRef = useRef<maplibregl.Map | null>(null);
  const canvas = useRef<HTMLCanvasElement>(document.createElement('canvas'));
  const resRef = useRef(res); if (res) resRef.current = res;
  const [ready, setReady] = useState(false);
  const busy = useRef(false), dirty = useRef(false), lastUrl = useRef<string | null>(null);
  const { hovered, selected, flyReq, site, projection, hover, select } = useStore();

  useEffect(() => {
    registerTrek();
    canvas.current.width = canvas.current.height = W;
    const im = IMAGERY[body];
    const map = new maplibregl.Map({
      container: el.current!, center: body === 'earth' ? [-60, 25] : [20, 10], zoom: 1.6, minZoom: 0.5, maxZoom: 9, renderWorldCopies: false,
      attributionControl: { compact: true },
      style: { version: 8, projection: { type: MAP_PROJECTION[useStore.getState().projection] },
        ...(body === 'earth' ? { sky: { 'atmosphere-blend': ['interpolate', ['linear'], ['zoom'], 0, 1, 5, 1, 7, 0] } } : {}),
        sources: im ? { base: { type: 'raster', tileSize: 256, maxzoom: im.maxzoom, attribution: im.credit, tiles: [im.tiles] } } : {},
        layers: [{ id: 'bg', type: 'background', paint: { 'background-color': '#05070d' } },
          // slightly dimmed so the coloured cells stay readable on top of the imagery
          ...(im ? [{ id: 'base', type: 'raster' as const, source: 'base', paint: { 'raster-brightness-max': 0.85, 'raster-saturation': -0.15 } }] : [])] },
    });
    mapRef.current = map;
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
    map.on('load', () => { // the cells' image source is added with its first drawing (below), so no blank image can arrive after it
      map.addSource('hl', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
      map.addLayer({ id: 'hl-h', type: 'line', source: 'hl', filter: ['==', ['get', 'k'], 'h'], paint: { 'line-color': '#fff', 'line-width': 2 } });
      map.addLayer({ id: 'hl-s', type: 'line', source: 'hl', filter: ['==', ['get', 'k'], 's'], paint: { 'line-color': '#5eead4', 'line-width': 3 } });
      setReady(true);
    });
    const cellOf = (e: maplibregl.MapMouseEvent) => {
      const { lng, lat } = e.lngLat; if (!Number.isFinite(lat) || lat > 90 || lat < -90) return null;
      const id = cellAt(b, lat, lng); return id >= 0 && resRef.current?.match[id] ? id : null;
    };
    map.on('mousemove', (e) => { const i = cellOf(e); map.getCanvas().style.cursor = i == null ? '' : 'pointer'; hover(i); });
    map.on('mouseout', () => hover(null));
    map.on('click', (e) => select(cellOf(e)));
    // flags on the sites of this body that have matches on other bodies
    const flags = data.index.sites.map((s, k) => { if (s.body !== body || !Object.values(s.matches).some((m) => Object.keys(m).length)) return null;
      const f = document.createElement('button'); f.type = 'button'; f.className = 'site-flag'; f.textContent = s.name.replace(/\s*\(.*\)/, '');
      f.style.setProperty('--c', colorOf(body)); f.title = `${s.name}: show its matches on the other bodies`; f.dataset.k = String(k);
      f.addEventListener('click', (ev) => { ev.stopPropagation(); useStore.getState().set({ site: k, selected: { body, cell: s.cell } }); });
      return new maplibregl.Marker({ element: f, anchor: 'bottom', offset: [0, -9], opacityWhenCovered: '0' }).setLngLat([s.lon, clampLat(s.lat)]).addTo(map);
    });
    return () => { flags.forEach((f) => f?.remove()); mapRef.current = null; setReady(false); map.remove(); };
  }, [data, body]);

  useEffect(() => { // redraw the cells that pass whenever the filters change
    const map = mapRef.current; if (!ready || !map || !res) return;
    const fills = Array.from({ length: allBits(b) + 1 }, (_, l) => { const [r, g, bl] = rgb(labelColor(b, l));
      return Array.from({ length: 16 }, (_, k) => `rgba(${r},${g},${bl},${l === 0 ? 0.38 : 0.3 + 0.7 * (k / 15)})`); });
    const half = b.cell_deg / 2;
    const draw = () => {
      const r = resRef.current!, ctx = canvas.current.getContext('2d')!; ctx.clearRect(0, 0, W, W);
      if (r.everything) return; // tinting every cell says nothing and hides the imagery
      for (let k = 0; k < r.n; k++) {
        const i = r.idx[k], la = cellLat(b, i), lo = cellLon(b, i);
        const x0 = Math.round(xN(lo - half) * W), x1 = Math.round(xN(lo + half) * W), y0 = Math.round(yN(la + half) * W), y1 = Math.round(yN(la - half) * W);
        if (y1 <= y0) continue; // beyond the map's edge at the poles
        ctx.fillStyle = fills[r.label[k]][Math.round(r.q[k] * 15)];
        ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
      }
    };
    // Encoding the canvas is async, so keep only the newest frame in flight (sliders fire many updates).
    if (busy.current) { dirty.current = true; return; }
    busy.current = true;
    const push = () => {
      dirty.current = false; draw();
      canvas.current.toBlob((blob) => {
        if (blob && mapRef.current === map) {
          const url = URL.createObjectURL(blob), old = lastUrl.current, source = map.getSource('cells') as maplibregl.ImageSource | undefined; lastUrl.current = url;
          if (source) source.updateImage({ url, coordinates: COORDS });
          else { // no 'raster-resampling': 'nearest' here: in maplibre-gl 5.24 it turns this overlay into an opaque black sheet
            map.addSource('cells', { type: 'image', url, coordinates: COORDS });
            map.addLayer({ id: 'cells', type: 'raster', source: 'cells', paint: { 'raster-fade-duration': 0 } }, 'hl-h');
          }
          if (old) setTimeout(() => URL.revokeObjectURL(old), 2000);
        }
        if (dirty.current) push(); else busy.current = false;
      });
    };
    push();
  }, [res, ready, b]);

  useEffect(() => { // outlines of the hovered and selected cells
    const map = mapRef.current; if (!ready || !map) return;
    const half = b.cell_deg / 2, cl = (v: number) => Math.max(-MAX_LAT, Math.min(MAX_LAT, v));
    const f = (i: number | null, k: string) => { if (i == null) return []; const la = cellLat(b, i), lo = cellLon(b, i);
      return [{ type: 'Feature' as const, properties: { k }, geometry: { type: 'Polygon' as const, coordinates: [[[lo - half, cl(la - half)], [lo + half, cl(la - half)], [lo + half, cl(la + half)], [lo - half, cl(la + half)], [lo - half, cl(la - half)]]] } }]; };
    (map.getSource('hl') as maplibregl.GeoJSONSource).setData({ type: 'FeatureCollection', features: [...f(hidden ? null : hovered, 'h'), ...f(selected?.body === body ? selected.cell : null, 's')] });
  }, [hovered, selected, ready, b, body, hidden]);

  useEffect(() => { // the chosen site: its flag lights up on its own body, and its matches are pinned on the others
    el.current?.querySelectorAll<HTMLElement>('.site-flag').forEach((f) => f.classList.toggle('on', f.dataset.k === String(site)));
    const map = mapRef.current; if (!ready || !map || site == null) return;
    const s = data.index.sites[site], matches = Object.values(s.matches)[0]?.[body] ?? [], pins: maplibregl.Marker[] = [];
    for (const m of matches) {
      const p = document.createElement('button'); p.type = 'button'; p.className = 'site-pin'; p.textContent = String(m.rank);
      p.style.background = colorOf(s.body); p.style.color = inkOn(s.body);
      p.title = `#${m.rank} match on ${b.name} for ${s.name} (${nameOf(data, s.body)}): ${fmtLat(cellLat(b, m.cell))} ${fmtLon(cellLon(b, m.cell))}, ${Math.round(m.similarity * 100)}% similar`;
      p.setAttribute('aria-label', p.title);
      p.addEventListener('click', (e) => { e.stopPropagation(); useStore.getState().set({ selected: { body, cell: m.cell } }); });
      pins.push(new maplibregl.Marker({ element: p, opacityWhenCovered: '0' /* hide pins on the far side of the globe */ }).setLngLat([cellLon(b, m.cell), clampLat(cellLat(b, m.cell))]).addTo(map));
    }
    if (!hidden) {
      const to = s.body === body ? s.cell : matches[0]?.cell;
      if (to != null) map.flyTo({ center: [cellLon(b, to), clampLat(cellLat(b, to))], zoom: Math.max(map.getZoom(), 2.4), speed: 1.2, essential: true });
    }
    return () => pins.forEach((p) => p.remove());
  }, [site, ready, data, b, body, hidden]);

  useEffect(() => { // Globe / Flat: switch projection in place, keeping the view, overlay and pins
    const map = mapRef.current; if (!ready || !map) return;
    map.setProjection({ type: MAP_PROJECTION[projection] });
  }, [projection, ready]);

  useEffect(() => {
    const map = mapRef.current; if (!flyReq || flyReq.body !== body || !map || !ready) return;
    map.flyTo({ center: [cellLon(b, flyReq.cell), clampLat(cellLat(b, flyReq.cell))], zoom: Math.max(map.getZoom(), 3.5), speed: 1.3, essential: true });
  }, [flyReq, ready, b, body]);

  // inline style: maplibre-gl.css sets .maplibregl-map{position:relative}, which beats Tailwind's layered `absolute` and collapses the map to 0 height.
  // No className here: MapLibre puts its own classes on this element, and React would wipe them whenever hidden changes.
  return <div ref={el} data-hidden={hidden} style={{ position: 'absolute', inset: 0, visibility: hidden ? 'hidden' : 'visible' }} aria-hidden={hidden} role="application" aria-label={`Map of ${b.name}`} />;
}
