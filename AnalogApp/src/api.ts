// The engine's local server (python -m analog.engine.serve in AnalogEngine/): downloads, experiment definitions and engine runs.
// The map needs none of it; without the server the Data and Experiments pages say how to start it.
import { create } from 'zustand';

export interface Job { kind: '' | 'download' | 'run'; running: boolean; ok: boolean | null; cancelled: boolean; started: number; seconds: number | null; status: Record<string, string>; detail: string; fraction: number | null; steps: string[]; step: string; settings: string; log: string[] }
export interface Status { settings: string; made?: string | null; shown?: { settings: string; made: string } | null; changed?: string[]; removed?: string[]; errors?: Record<string, string>; error?: string }
export interface EngineState { sets: string[]; steps: string[]; raw_dir: string; job: Job; status: Status }
export interface Dataset { id: string; group: string; body: string; name: string; source: string; page: string; about: string; mb: number; recommended: boolean; login: boolean; have: number; count: number; measured: boolean }
export interface Measurement { id: string; layer: string; name: string; sources: string[]; used: Record<string, string>; statistics: { id: string; unit: string; bodies: string[] }[] }
export interface Factor { id: string; feature: string; read: string; better: string; near?: number; far?: number; note?: string }
export interface FactorInfo extends Factor { bodies: string[]; used_by: string[] }
export interface Line { target?: string; factor: string; min?: number; max?: number; level?: number; value?: number; source?: string; target_cells?: string; target_site?: string; weight?: number; on?: boolean; note?: string }
export interface Contents { name: string; about?: string; search: string[]; combine?: string; margin: number; rank_among?: string[]; exclude?: string[]; require?: Line[]; prefer: Line[]; check_sites?: string[] }
export interface Last { cells: Record<string, Record<string, number>>; no_data: Record<string, string[]>; levels: Record<string, { target: string; factor: string; feature: string; level: number | null; measured: number | null }[]>; sites: Record<string, { site: string; label: string; quality: number | null; above: number | null }[]> }
export interface Defined { id: string; contents: Contents; error: string; changed: boolean; last: Last | null }
export interface FilterLine { body: string; id: string; feature: string; min?: number; max?: number; on: boolean; group?: string; note?: string }
export interface Listing { settings: string; bodies: { id: string; name: string }[]; measurements: Measurement[]; comparisons: { id: string; bodies: string[]; columns: string[] }[]; factors: FactorInfo[]; experiments: Defined[]; filters: Record<string, FilterLine[]>; sites: Record<string, string[]>; reads: string[]; better: string[]; combines: string[]; cell_statistics: string[] }

export class Offline extends Error {}
// An answer of the server; Offline when there is none (not running, or the app is hosted without it), an Error with the server's words when it refuses.
async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response, data: any;
  try {
    r = await fetch(`${import.meta.env.BASE_URL}api/${path}`, body === undefined ? { cache: 'no-store' } : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    data = JSON.parse(await r.text());
  } catch { throw new Offline('The engine is not running'); }
  if (!r.ok) throw new Error(data.error ?? `HTTP ${r.status}`);
  return data as T;
}

export const UPDATE = ['experiments', 'results', 'app']; // what follows from the experiments and factors; every step: state.steps
interface Engine {
  online: boolean | null; state: EngineState | null; listing: Listing | null; listingError: string; datasets: Dataset[] | null;
  settings: string; panel: boolean; version: number; // version counts finished runs that wrote the app's data, so the map loads it again
  refresh: () => Promise<void>; loadListing: () => Promise<void>; loadDatasets: () => Promise<void>;
  post: (path: string, body?: object) => Promise<string>; // '' or why not
  run: (steps: string[]) => Promise<string>; set: (p: Partial<Engine>) => void;
}
export const useEngine = create<Engine>((set, get) => ({
  online: null, state: null, listing: null, listingError: '', datasets: null, settings: 'default', panel: false, version: 0,
  refresh: async () => {
    try {
      const before = get().state?.job, state = await call<EngineState>(`state?settings=${encodeURIComponent(get().settings)}`);
      set({ online: true, state });
      if (before?.running && !state.job.running) { // a job just ended: what is on disk changed
        if (state.job.kind === 'run') { void get().loadListing(); if (state.job.ok && state.job.steps.includes('app')) set({ version: get().version + 1 }); }
        else void get().loadDatasets();
      }
    } catch (e) { if (e instanceof Offline) set({ online: false }); }
  },
  loadListing: async () => {
    try { set({ listing: await call<Listing>(`define?settings=${encodeURIComponent(get().settings)}`), listingError: '' }); }
    catch (e) { if (e instanceof Offline) set({ online: false }); else set({ listingError: String((e as Error).message) }); }
  },
  loadDatasets: async () => { try { set({ datasets: (await call<{ datasets: Dataset[] }>('downloads')).datasets }); } catch (e) { if (e instanceof Offline) set({ online: false }); } },
  post: async (path, body = {}) => {
    try { await call(path, { settings: get().settings, ...body }); await get().refresh(); return ''; }
    catch (e) { if (e instanceof Offline) set({ online: false }); return String((e as Error).message); }
  },
  run: async (steps) => { set({ panel: true }); return get().post('run', { steps }); },
  set: (p) => set(p),
}));

// What a set's results lack to follow its settings, in words; empty when they do.
export function outOfDate(s: Status | undefined): string[] {
  if (!s || s.error) return [];
  const names = (ids: string[]) => ids.join(', '), out: string[] = [];
  if (!s.made) return ['no results have been made yet'];
  if (s.changed?.length) out.push(`${s.changed.length === 1 ? 'experiment' : 'experiments'} changed: ${names(s.changed)}`);
  if (s.removed?.length) out.push(`removed but still in the results: ${names(s.removed)}`);
  if (!out.length && (s.shown?.settings !== s.settings || s.shown?.made !== s.made)) out.push(s.shown ? `the map shows other results (${s.shown.settings}, ${when(s.shown.made)})` : 'the map has no data yet');
  return out;
}
export const when = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : 'never');
// The steps that bring the results up to date: everything when there are none, only the app's data when just the map is behind.
export const stepsNeeded = (state: EngineState) => (!state.status.made ? state.steps : state.status.changed?.length || state.status.removed?.length ? UPDATE : ['app']);
