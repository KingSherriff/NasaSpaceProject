import { create } from 'zustand';
import { has, type Data } from './data';
export type Projection = 'globe' | 'flat';
export const PAGES = ['data', 'experiments', 'map'] as const; // in the order of the work: get data, define experiments, look at the results
export type Page = (typeof PAGES)[number];
export const pageOf = (hash: string) => PAGES.find((p) => `#${p}` === hash) ?? null; // the page is the address's #part, so Back and reload work
export const go = (page: Page) => { location.hash = page; };
export const MAP_PROJECTION: Record<Projection, 'globe' | 'mercator'> = { globe: 'globe', flat: 'mercator' };
type R = [number, number];
type PerBody<T> = Record<string, T>;
interface State {
  page: Page;
  view: string; projection: Projection; // the body shown, and 3D globe or flat (web-mercator) map for every body
  targets: string[]; experiments: string[]; // body ids or 'both': sites labelled as analogs of these (none = any); experiment ids a cell must be a site of
  filtersOn: PerBody<string[]>; // ids of the body's filters applied, starting with those on in the settings
  bounds: PerBody<Record<string, R>>; sliders: PerBody<Record<string, R>>; // per measurement key: the data's range and the chosen range
  selected: { body: string; cell: number } | null; hovered: number | null; flyReq: { body: string; cell: number; t: number } | null;
  site: number | null; // index into index.sites
  sidebar: boolean; about: boolean; top: boolean; sitesOpen: boolean;
  init: (d: Data) => void; toggleTarget: (t: string) => void; toggleExperiment: (a: string) => void; toggleFilter: (body: string, id: string) => void;
  setSlider: (body: string, key: string, r: R) => void; reset: () => void;
  select: (cell: number | null) => void; hover: (cell: number | null) => void; focus: (body: string, cell: number) => void;
  pickSite: (k: number) => void; set: (p: Partial<State>) => void;
}
const tog = <T,>(a: T[], v: T) => (a.includes(v) ? a.filter((x) => x !== v) : [...a, v]);
let defaults: Pick<State, 'filtersOn' | 'sliders'> = { filtersOn: {}, sliders: {} };
export const useStore = create<State>((set, get) => ({
  page: pageOf(location.hash) ?? 'map', view: 'earth', projection: 'globe', targets: [], experiments: [], filtersOn: {}, bounds: {}, sliders: {},
  selected: null, hovered: null, flyReq: null, site: null, sidebar: true, about: false, top: true, sitesOpen: true,
  init: (d) => {
    const filtersOn: PerBody<string[]> = {}, bounds: PerBody<Record<string, R>> = {};
    for (const b of Object.values(d.bodies)) {
      const rules = d.index.filters[b.id] ?? [];
      filtersOn[b.id] = rules.filter((r) => r.on && has(b, `filters_pass_${r.id}`)).map((r) => r.id);
      bounds[b.id] = {};
      for (const m of d.index.measurements) { // the range of the cells the default filters let through
        const col = b.columns[m.key]; if (!col) continue;
        const pass = filtersOn[b.id].map((id) => b.columns[`filters_pass_${id}`]);
        let lo = Infinity, hi = -Infinity;
        for (let i = 0; i < col.length; i++) { const v = col[i]; if (v == null || pass.some((p) => p[i] === 0)) continue; if (v < lo) lo = v; if (v > hi) hi = v; }
        if (lo <= hi) bounds[b.id][m.key] = [Math.floor(lo), Math.ceil(hi)];
      }
    }
    defaults = { filtersOn, sliders: bounds };
    const s = get(), ids = d.index.experiments.map((a) => a.id); // loading again after an engine run keeps what still applies
    set({ filtersOn, bounds, sliders: bounds, view: d.bodies[s.view] ? s.view : d.index.bodies[0]?.id ?? 'earth', experiments: s.experiments.filter((a) => ids.includes(a)), selected: null, hovered: null, site: null });
  },
  toggleTarget: (t) => set({ targets: tog(get().targets, t) }),
  toggleExperiment: (a) => set({ experiments: tog(get().experiments, a) }),
  toggleFilter: (body, id) => set({ filtersOn: { ...get().filtersOn, [body]: tog(get().filtersOn[body] ?? [], id) } }),
  setSlider: (body, key, r) => set({ sliders: { ...get().sliders, [body]: { ...get().sliders[body], [key]: r } } }),
  reset: () => set({ targets: [], experiments: [], ...defaults }),
  select: (cell) => set({ selected: cell == null ? null : { body: get().view, cell } }), hover: (hovered) => set({ hovered }),
  focus: (body, cell) => set({ view: body, selected: { body, cell }, flyReq: { body, cell, t: Date.now() } }),
  pickSite: (k) => set({ site: get().site === k ? null : k }),
  set: (p) => set(p),
}));
