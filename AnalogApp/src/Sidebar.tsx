import { CircleDot, Car, ChevronDown, Info, ListOrdered, Mountain, Orbit, PanelLeftClose, PanelLeftOpen, PersonStanding, RotateCcw, SlidersHorizontal } from 'lucide-react';
import { go, useStore } from './store';
import { BOTH_COLOR, cellLat, cellLon, colorOf, fmtLat, fmtLon, fmtRule, has, inkOn, labelText, nameOf, value, type Data, type Site } from './data';
import type { Result } from './filter';

const ICON: Record<string, typeof Car> = { spacewalk: PersonStanding, rover: Car, craters: CircleDot, cave: Mountain };
const hasMatches = (s: Site) => Object.values(s.matches).some((m) => Object.keys(m).length > 0);

function DualRange({ label, unit, bounds, value, onChange }: { label: string; unit: string; bounds: [number, number]; value: [number, number]; onChange: (v: [number, number]) => void }) {
  const pct = (v: number) => ((v - bounds[0]) / (bounds[1] - bounds[0] || 1)) * 100;
  return (
    <div>
      <div className="flex items-baseline justify-between text-sm"><span>{label}</span>
        <span className="font-mono text-xs text-mute">{value[0]} to {value[1]} {unit}</span></div>
      <div className="dual mt-2">
        <div className="track" style={{ left: `${pct(value[0])}%`, right: `${100 - pct(value[1])}%` }} />
        <input type="range" min={bounds[0]} max={bounds[1]} step={1} value={value[0]} aria-label={`${label} minimum`}
          onChange={(e) => onChange([Math.min(+e.target.value, value[1]), value[1]])} />
        <input type="range" min={bounds[0]} max={bounds[1]} step={1} value={value[1]} aria-label={`${label} maximum`}
          onChange={(e) => onChange([value[0], Math.max(+e.target.value, value[0])])} />
      </div>
    </div>);
}

// Pick a site and see the places on the other bodies whose terrain is most like it.
function SiteSection({ data }: { data: Data }) {
  const s = useStore(), b = data.bodies[s.view];
  const cur = s.site == null ? null : data.index.sites[s.site];
  const found = cur ? Object.values(cur.matches)[0] ?? {} : {};
  const pick = (k: number, x: Site) => { s.pickSite(k); if (x.body === s.view && s.site !== k) s.set({ selected: { body: x.body, cell: x.cell } }); };
  const groups = data.index.bodies.map((body) => [body, data.index.sites.map((x, k) => [x, k] as const).filter(([x]) => x.body === body.id && hasMatches(x))] as const).filter(([, list]) => list.length);
  return (
    <section aria-labelledby="f-sites" className="border-t border-line pt-4">
      <button id="f-sites" aria-expanded={s.sitesOpen} onClick={() => s.set({ sitesOpen: !s.sitesOpen })} className="flex w-full items-center justify-between text-sm font-medium">
        <span className="flex items-center gap-2"><Orbit size={16} />Reference sites</span><ChevronDown size={16} className={s.sitesOpen ? '' : '-rotate-90'} /></button>
      {s.sitesOpen && <>
        <p className="mt-1.5 text-xs text-mute">Pick a site to pin its closest terrain matches on the other bodies.</p>
        {groups.length === 0 && <p className="mt-2 text-xs text-mute">No site has matches yet: they come from the engine's compare step.</p>}
        {groups.map(([body, list]) => (
          <div key={body.id} className="mt-2.5" role="group" aria-label={`${body.name} sites`}>
            <p className="mb-1 flex items-center gap-1.5 text-xs text-mute"><span className="size-2 rounded-full" style={{ background: colorOf(body.id) }} />{body.name}</p>
            <div className="flex flex-wrap gap-1.5">
              {list.map(([x, k]) => (
                <button key={x.name} aria-pressed={s.site === k} onClick={() => pick(k, x)}
                  style={s.site === k ? { background: colorOf(x.body), borderColor: colorOf(x.body), color: inkOn(x.body) } : undefined}
                  className="rounded-md border border-line px-2 py-1 text-left text-xs text-mute hover:text-white focus-visible:outline-2 focus-visible:outline-signal">{x.name}</button>))}
            </div>
          </div>))}
        {cur && <div className="mt-3 rounded-md border border-line p-2.5">
          <p className="text-xs"><span className="font-medium">{cur.name}</span> <span className="font-mono text-mute">{fmtLat(cur.lat)} {fmtLon(cur.lon)} on {nameOf(data, cur.body)}</span></p>
          {cur.body === s.view
            ? <div className="mt-1.5 flex flex-wrap gap-1.5">{Object.keys(found).map((o) => (
                <button key={o} onClick={() => s.set({ view: o })} className="rounded border border-line px-2 py-1 text-xs text-mute hover:text-white">
                  <span className="mr-1.5 inline-block size-2 rounded-full" style={{ background: colorOf(o) }} />{found[o].length} matches on {nameOf(data, o)}</button>))}</div>
            : !found[s.view] ? <p className="mt-1.5 text-xs text-mute">No matches on {b.name}.</p> : <>
              <ol className="mt-1.5 space-y-0.5">
                {found[s.view].map((m) => (
                  <li key={m.rank}><button onClick={() => s.focus(s.view, m.cell)} className={`flex w-full items-center gap-2 rounded px-1.5 py-1 text-left text-xs hover:bg-white/5 ${s.selected?.body === s.view && s.selected.cell === m.cell ? 'bg-white/10' : ''}`}>
                    <span className="grid size-4.5 shrink-0 place-items-center rounded-full font-mono text-[10px] font-semibold" style={{ background: colorOf(cur.body), color: inkOn(cur.body) }}>{m.rank}</span>
                    <span className="flex-1 font-mono">{fmtLat(cellLat(b, m.cell))} {fmtLon(cellLon(b, m.cell))}</span>
                    <span className="font-mono" title="Terrain similarity to the site">{Math.round(m.similarity * 100)}%</span></button></li>))}
              </ol>
              <p className="mt-1.5 text-[11px] text-mute">% = terrain similarity. Click a match to compare it with the site.</p></>}
        </div>}
      </>}
    </section>);
}

export default function Sidebar({ data, res }: { data: Data; res: Result }) {
  const s = useStore(), b = data.bodies[s.view];
  const targets = [...b.others.map((o) => ({ k: o, name: nameOf(data, o), c: colorOf(o), fg: inkOn(o) })), ...(b.others.length > 1 ? [{ k: 'both', name: 'Both', c: BOTH_COLOR, fg: '#fff' }] : [])];
  const rules = (data.index.filters[b.id] ?? []).filter((r) => has(b, `filters_pass_${r.id}`)), on = s.filtersOn[b.id] ?? [];
  const sliders = data.index.measurements.filter((m) => s.bounds[b.id]?.[m.key]);
  return (
    <>
      {!s.sidebar && <button onClick={() => s.set({ sidebar: true })} aria-label="Open filters"
        className="absolute left-3 top-3 z-20 hidden rounded-md border border-line bg-panel/90 p-2 backdrop-blur md:block"><PanelLeftOpen size={18} /></button>}
      <aside aria-label="Filters" className={`absolute z-20 flex flex-col border-line bg-panel/92 backdrop-blur transition-transform duration-300 max-md:inset-x-0 max-md:bottom-0 max-md:max-h-[68vh] max-md:rounded-t-xl max-md:border-t md:inset-y-0 md:left-0 md:w-80 md:border-r ${s.sidebar ? 'translate-x-0 translate-y-0' : 'max-md:translate-y-[calc(100%-3.25rem)] md:-translate-x-full'}`}>
        <header className="flex items-center justify-between px-4 py-3">
          <div><h1 className="text-[15px] font-semibold leading-tight">Results</h1>
            <p className="text-xs text-mute">Settings <span className="font-mono">{data.index.settings}</span> · made {data.index.made.slice(0, 16).replace('T', ' ')}</p></div>
          <button onClick={() => s.set({ sidebar: !s.sidebar })} aria-label={s.sidebar ? 'Collapse filters' : 'Expand filters'} aria-expanded={s.sidebar}
            className="rounded p-1.5 text-mute hover:text-white"><PanelLeftClose size={18} className="max-md:hidden" /><ChevronDown size={18} className={`md:hidden ${s.sidebar ? '' : 'rotate-180'}`} /></button>
        </header>
        <div className="flex-1 space-y-6 overflow-y-auto px-4 pb-4">
          <section aria-labelledby="f-target">
            <h2 id="f-target" className="mb-2 text-sm font-medium">{b.name} cells as analogs of</h2>
            <div className="flex overflow-hidden rounded-md border border-line" role="group" aria-label="Analog of, match any selected">
              {targets.map((t) => { const pressed = s.targets.includes(t.k); return (
                <button key={t.k} aria-pressed={pressed} onClick={() => s.toggleTarget(t.k)}
                  style={pressed ? { background: t.c, color: t.fg } : undefined}
                  className="flex-1 border-r border-line py-1.5 text-sm last:border-r-0 hover:bg-white/5 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-signal">
                  <span className="mr-1.5 inline-block size-2 rounded-full align-middle" style={{ background: pressed ? t.fg : t.c }} />{t.name}</button>); })}
            </div>
            <p className="mt-1.5 text-xs text-mute">{targets.some((t) => s.targets.includes(t.k)) ? 'Matches any selected body.' : `None selected: any site, as an analog of ${b.others.map((o) => nameOf(data, o)).join(' or ')}.`}</p>
          </section>
          <section aria-labelledby="f-app">
            <h2 id="f-app" className="mb-2 flex items-baseline justify-between text-sm font-medium"><span>Experiments <span className="font-normal text-mute">(must match all)</span></span>
              <button onClick={() => go('experiments')} className="text-xs font-normal text-mute underline-offset-2 hover:text-white hover:underline">Define</button></h2>
            {data.index.experiments.length === 0 && <p className="text-xs text-mute">None in these results. Define one on the Experiments page.</p>}
            <div className="grid grid-cols-2 gap-2">
              {data.index.experiments.map((a) => { const I = ICON[a.id] ?? Orbit, pressed = s.experiments.includes(a.id), scored = has(b, `experiment_${a.id}_label`), missing = a.no_data[b.id] ?? [];
                const tip = !scored ? `Not scored on ${b.name}` : missing.length ? `No ${b.name} data for ${missing.join(', ')}` : a.about.split('. ')[0] || a.name; return (
                <div key={a.id} className="group relative">
                  <button aria-pressed={pressed} aria-describedby={`tip-${a.id}`} onClick={() => s.toggleExperiment(a.id)}
                    className={`flex w-full items-center gap-2 rounded-md border px-2.5 py-2 text-left text-[13px] focus-visible:outline-2 focus-visible:outline-signal ${pressed ? 'border-signal bg-signal/15 text-white' : 'border-line text-mute hover:text-white'}`}>
                    <I size={16} className="shrink-0" /><span className="flex-1">{a.name}</span>{(!scored || missing.length > 0) && <span className="rounded-sm border border-amber-400/40 bg-amber-400/10 px-1 text-[10px] text-amber-300">no data</span>}</button>
                  <span id={`tip-${a.id}`} role="tooltip" className="pointer-events-none absolute inset-x-0 top-full z-30 mt-1 rounded border border-line bg-ink px-2 py-1 text-xs text-mute opacity-0 group-focus-within:opacity-100 group-hover:opacity-100">{tip}</span>
                </div>); })}
            </div>
          </section>
          {rules.length > 0 && <section aria-labelledby="f-filters">
            <h2 id="f-filters" className="mb-2 flex items-center gap-2 text-sm font-medium"><SlidersHorizontal size={14} />{b.name} filters <span className="font-normal text-mute">(from the settings)</span></h2>
            <ul className="space-y-1">
              {rules.map((r) => (
                <li key={r.id}><label className="flex items-start gap-2 text-xs" title={r.note}>
                  <input type="checkbox" checked={on.includes(r.id)} onChange={() => s.toggleFilter(b.id, r.id)} className="mt-0.5 accent-[#5eead4]" />
                  <span><span className="text-[#d7dde8]">{r.id}</span> <span className="text-mute">{r.name}: {fmtRule(r)}</span></span></label></li>))}
            </ul>
          </section>}
          {sliders.map((m) => <DualRange key={m.key} label={m.name} unit={m.unit === 'C' ? '°C' : m.unit} bounds={s.bounds[b.id][m.key]} value={s.sliders[b.id]?.[m.key] ?? s.bounds[b.id][m.key]} onChange={(r) => s.setSlider(b.id, m.key, r)} />)}
          <div className="flex items-center justify-between">
            <button onClick={s.reset} className="flex items-center gap-1.5 rounded-md border border-line px-3 py-1.5 text-sm hover:bg-white/5"><RotateCcw size={14} />Reset filters</button>
            <button onClick={() => s.set({ about: true })} className="flex items-center gap-1.5 text-sm text-mute underline-offset-2 hover:text-white hover:underline"><Info size={14} />About the data</button>
          </div>
          <SiteSection data={data} />
          <section aria-labelledby="f-top" className="border-t border-line pt-4">
            <button id="f-top" aria-expanded={s.top} onClick={() => s.set({ top: !s.top })} className="flex w-full items-center justify-between text-sm font-medium">
              <span className="flex items-center gap-2"><ListOrdered size={16} />Top sites on {b.name}</span><ChevronDown size={16} className={s.top ? '' : '-rotate-90'} /></button>
            {s.top && (res.top.length ? <ol className="mt-2 space-y-1">
              {res.top.map((i, r) => (
                <li key={i}><button onClick={() => s.focus(b.id, i)} className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-xs hover:bg-white/5">
                  <span className="w-5 font-mono text-mute">{r + 1}</span>
                  <span className="flex-1 font-mono">{fmtLat(cellLat(b, i))} {fmtLon(cellLon(b, i))}</span>
                  <span className="text-mute">{labelText(data, b, res.label[res.idx.indexOf(i)] ?? 0)}</span>
                  <span className="font-mono">{Math.min(...s.experiments.map((a) => value(b, `experiment_${a}_quality`, i) ?? 0)).toFixed(2)}</span></button></li>))}
            </ol> : <p className="mt-2 text-xs text-mute">{s.experiments.length ? `No ${b.name} cell is a site of every selected experiment.` : 'Select at least one experiment to rank sites by quality.'}</p>)}
          </section>
        </div>
      </aside>
    </>);
}
