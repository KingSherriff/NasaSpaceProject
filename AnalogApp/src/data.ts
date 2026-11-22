// The app's data, written by the engine's last step (python -m analog.engine app): public/data/analog.json says what there is,
// and one <body>.json.gz per body holds its columns, one value per cell of the body's grid in cell_id order (row * ncols + col, row 0 at the north pole).
export interface Feature { key: string; feature: string; name: string; unit: string; digits: number }
export interface BodyInfo { id: string; name: string; nrows: number; ncols: number; cell_deg: number; cell_km: number; others: string[]; sources: Record<string, string> }
export interface Rule { id: string; feature: string; name: string; min: number | null; max: number | null; on: boolean; group: string; note: string }
export interface ScoreLine { target: string; factor: string; feature: string; weight: number; level: number | null; measured: number | null } // one preference: its weight and the level it came to for a body's cells
export interface Experiment { id: string; name: string; about: string; search: string[]; targets: string[]; no_data: Record<string, string[]>; combine: string; require: { factor: string; target: string; min: number | null; max: number | null }[]; lines: Record<string, ScoreLine[]> }
export interface Comparison { id: string; name: string; bodies: string[]; features: Feature[] }
export interface Match { rank: number; cell: number; similarity: number; dz: (number | null)[] }
export interface Site { body: string; name: string; lat: number; lon: number; cell: number; source: string; note: string; matches: Record<string, Record<string, Match[]>> }
export interface Index { format: string; settings: string; made: string; exported: string; note: string; bodies: BodyInfo[]; measurements: Feature[]; comparisons: Comparison[]; filters: Record<string, Rule[]>; experiments: Experiment[]; sites: Site[] }
export type Col = (number | null)[];
export interface Body extends BodyInfo { columns: Record<string, Col> }
export interface Data { index: Index; bodies: Record<string, Body> }

const FORMAT = 'analog app 2';
const get = async (url: string) => { const r = await fetch(url, { cache: 'no-cache' }); /* the engine writes these files again on every run */ if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`); return r; };
async function unpack(r: Response) {
  const bytes = new Uint8Array(await r.arrayBuffer());
  if (bytes[0] !== 0x1f || bytes[1] !== 0x8b) return JSON.parse(new TextDecoder().decode(bytes)); // already unpacked by the server (Content-Encoding: gzip)
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
}
export async function loadData(base: string): Promise<Data> {
  const index = (await (await get(`${base}analog.json`)).json()) as Index;
  if (index.format !== FORMAT) throw new Error(`analog.json is "${index.format}", this app reads "${FORMAT}": run python -m analog.engine app again`);
  const bodies = await Promise.all(index.bodies.map(async (b) => [b.id, { ...b, columns: (await unpack(await get(`${base}${b.id}.json.gz`))).columns }] as const));
  return { index, bodies: Object.fromEntries(bodies) };
}

// Cells of a body's grid
export const cellLat = (b: BodyInfo, id: number) => 90 - (Math.floor(id / b.ncols) + 0.5) * b.cell_deg;
export const cellLon = (b: BodyInfo, id: number) => -180 + ((id % b.ncols) + 0.5) * b.cell_deg;
export const cellAt = (b: BodyInfo, lat: number, lon: number) => {
  const row = Math.min(b.nrows - 1, Math.floor((90 - lat) / b.cell_deg)), col = Math.min(b.ncols - 1, Math.floor((((lon + 180) % 360) + 360) % 360 / b.cell_deg));
  return row < 0 ? -1 : row * b.ncols + col;
};
export const value = (b: Body, key: string, cell: number) => b.columns[key]?.[cell] ?? null;
export const has = (b: Body, key: string) => key in b.columns;

// Colours and labels. A label is a set of bits, bit k for the k-th of the body's others; every bit = both.
export const BODY_COLOR: Record<string, string> = { earth: '#5eead4', moon: '#f0a500', mars: '#c1440e' };
export const BOTH_COLOR = '#7b3fa0', NONE_COLOR = '#9fb0c8';
export const colorOf = (body: string) => BODY_COLOR[body] ?? NONE_COLOR;
export const inkOn = (body: string) => (body === 'mars' ? '#fff' : '#0a0d14');
export const allBits = (b: BodyInfo) => (1 << b.others.length) - 1;
export const labelBody = (b: BodyInfo, label: number) => (label === 0 ? '' : label === allBits(b) && b.others.length > 1 ? 'both' : b.others[Math.log2(label & -label)]);
export const labelColor = (b: BodyInfo, label: number) => { const t = labelBody(b, label); return t === '' ? NONE_COLOR : t === 'both' ? BOTH_COLOR : colorOf(t); };
export const nameOf = (d: Data, body: string) => d.bodies[body]?.name ?? body;
export const labelText = (d: Data, b: BodyInfo, label: number) => { const t = labelBody(b, label); return t === '' ? 'Not a site' : t === 'both' ? 'Both' : nameOf(d, t); };

export const fmtLat = (v: number) => `${Math.abs(v).toFixed(2)}°${v >= 0 ? 'N' : 'S'}`;
export const fmtLon = (v: number) => `${Math.abs(v).toFixed(2)}°${v >= 0 ? 'E' : 'W'}`;
const UNIT: Record<string, string> = { degrees: '°', C: ' °C', '%': ' %' };
export const fmtVal = (v: number | null | undefined, f: Feature) => (v == null ? 'n/a' : `${v.toFixed(f.digits)}${UNIT[f.unit] ?? (f.unit ? ` ${f.unit}` : '')}`);
export const fmtRule = (r: Rule) => (r.min != null && r.max != null ? `${r.min} to ${r.max}` : r.min != null ? `at least ${r.min}` : `at most ${r.max}`);
