import { useEffect, useRef } from 'react';
import { X } from 'lucide-react';
import { allBits, cellLat, cellLon, colorOf, fmtLat, fmtLon, fmtVal, has, labelColor, labelText, nameOf, value, type Body, type Data } from './data';
import { useStore } from './store';
import type { Result } from './filter';

// How a cell's score for an experiment comes about, step by step, in the engine's own numbers: the filters it has to pass, each requirement,
// and per body each preference as read, its level, its weight and how far off it is. The engine keeps the parts only for an experiment's sites.
function Steps({ data, b, a, i }: { data: Data; b: Body; a: Data['index']['experiments'][number]; i: number }) {
  const col = (name: string) => value(b, `experiment_${a.id}_${name}`, i), flag = (v: number | null) => (v == null ? 'n/a' : v ? 'yes' : 'no'), n = (v: number | null) => (v == null ? '' : v.toFixed(3));
  const lines = a.lines[b.id] ?? [], targets = [...new Set(lines.map((l) => l.target))];
  return (
    <details className="mt-1.5 text-xs">
      <summary className="cursor-pointer text-mute hover:text-white">Steps of the score ({a.combine})</summary>
      <table className="mt-1 w-full font-mono text-[11px]"><tbody>
        <tr><td className="text-mute">passes the leave-out filters</td><td className="text-right">{flag(col('pass_exclude'))}</td></tr>
        {a.require.map((r) => <tr key={r.factor + r.target}><td className="text-mute">{r.factor}{r.target ? ` (${nameOf(data, r.target)})` : ''} {r.min != null ? `≥ ${r.min}` : ''}{r.max != null ? ` ≤ ${r.max}` : ''}</td><td className="text-right">{flag(col(`meet_${[r.factor, r.target].filter(Boolean).join('_')}`))}</td></tr>)}
      </tbody></table>
      {targets.map((t) => (
        <table key={t} className="mt-1.5 w-full font-mono text-[11px]">
          <thead><tr className="text-left text-mute"><th className="font-normal">as {nameOf(data, t)}</th><th className="text-right font-normal">read</th><th className="text-right font-normal">level</th><th className="text-right font-normal">weight</th><th className="text-right font-normal">off by</th></tr></thead>
          <tbody>{lines.filter((l) => l.target === t).map((l) => <tr key={l.factor}><td>{l.factor}</td><td className="text-right">{n(col(`read_${t}_${l.factor}`))}</td><td className="text-right">{n(l.level)}</td><td className="text-right">{l.weight}</td><td className="text-right">{n(col(`part_${t}_${l.factor}`))}</td></tr>)}</tbody>
        </table>))}
    </details>);
}

export function Legend({ data, res }: { data: Data; res: Result }) {
  const { sidebar, experiments, hovered, view } = useStore(), b = data.bodies[view];
  const labels = Array.from({ length: allBits(b) }, (_, k) => k + 1).filter((l) => (l & (l - 1)) === 0 || l === allBits(b)); // each other body, and both
  return (
    <div className={`absolute bottom-4 z-10 rounded-lg border border-line bg-panel/90 px-3 py-2.5 backdrop-blur transition-[left] duration-300 max-md:bottom-16 ${sidebar ? 'md:left-84' : 'md:left-4'} left-3`}>
      <p aria-live="polite" className="font-mono text-sm"><span className="text-signal">{res.n.toLocaleString()}</span> matching {b.name} cells</p>
      <ul className="mt-1.5 flex gap-3 text-xs text-mute">
        {experiments.length ? labels.map((l) => <li key={l} className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm" style={{ background: labelColor(b, l) }} />{labelText(data, b, l)}</li>)
          : <li className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm" style={{ background: labelColor(b, 0) }} />Cell passing the filters</li>}
        {experiments.length > 0 && <li>brighter = higher quality</li>}
      </ul>
      <p className="mt-1 h-4 font-mono text-xs text-mute">{hovered != null ? `${fmtLat(cellLat(b, hovered))}  ${fmtLon(cellLon(b, hovered))}` : 'hover a cell, click to compare it'}</p>
    </div>);
}

// The cell next to its closest match on each other body, on the features the comparison uses.
// A column shows the selected site when this cell is one of its matches, otherwise the cell's closest match on that body.
function Compared({ data, b, i }: { data: Data; b: Body; i: number }) {
  const siteIdx = useStore((s) => s.site), focus = useStore((s) => s.focus);
  const c = data.index.comparisons[0]; if (!c) return null;
  const site = siteIdx == null ? null : data.index.sites[siteIdx];
  const viaSite = site?.matches[c.id]?.[b.id]?.find((m) => m.cell === i);
  const others = c.bodies.filter((o) => o !== b.id && data.bodies[o]);
  const cols = others.map((o) => {
    const ob = data.bodies[o];
    if (site && viaSite && site.body === o) return { o, title: `${site.name} (match #${viaSite.rank})`, cell: site.cell, sim: viaSite.similarity as number | null, ob };
    const k = value(b, `compare_${c.id}_${o}_match`, i); if (k == null) return null;
    return { o, title: 'closest cell', cell: k, sim: value(b, `compare_${c.id}_${o}_match_similarity`, i), ob };
  });
  const head = 'mt-3 border-t border-line pt-3';
  if (!cols.some(Boolean)) return <div className={head}><h3 className="text-sm font-medium">{c.name}</h3><p className="mt-1 text-xs text-mute">This cell did not take part in the comparison (it lacks a feature or fails the comparison's filters).</p></div>;
  const Bar = ({ v, max, color }: { v: number | null; max: number; color: string }) => <div className="mt-1 h-1 rounded-full bg-line"><div className="h-full rounded-full" style={{ width: `${v == null || max <= 0 ? 0 : Math.max(2, (v / max) * 100)}%`, background: color }} /></div>;
  return (
    <div className={head}>
      <h3 className="text-sm font-medium">{c.name}: {[b.id, ...others].map((x) => nameOf(data, x)).join(' / ')}</h3>
      <table className="mt-2 w-full table-fixed border-separate border-spacing-x-2 text-xs" style={{ marginInline: '-0.5rem', width: 'calc(100% + 1rem)' }}>
        <thead><tr className="align-top text-left">
          <th className="font-normal"><span className="flex items-center gap-1.5 font-medium"><span className="size-2 rounded-full" style={{ background: colorOf(b.id) }} />{b.name}</span><span className="block text-[11px] text-mute">this cell</span></th>
          {cols.map((col, k) => (
            <th key={others[k]} className="font-normal"><span className="flex items-center gap-1.5 font-medium"><span className="size-2 rounded-full" style={{ background: colorOf(others[k]) }} />{nameOf(data, others[k])}</span>
              {col ? <><span className="block text-[11px] text-mute">{col.title}</span><span className="block font-mono text-[10px] text-mute">{fmtLat(cellLat(col.ob, col.cell))} {fmtLon(cellLon(col.ob, col.cell))}</span>
                <span className="block font-mono text-[11px]">{col.sim == null ? 'n/a' : `${Math.round(col.sim * 100)}% similar`}</span>
                <button onClick={() => focus(col.o, col.cell)} className="mt-1 rounded border border-line px-1.5 py-0.5 text-[11px] font-normal text-mute hover:text-white focus-visible:outline-2 focus-visible:outline-signal">View on {col.ob.name}</button></> : <span className="block text-[11px] text-mute">no match</span>}</th>))}
        </tr></thead>
        <tbody>
          {c.features.map((f) => { const vals = [value(b, f.key, i), ...cols.map((col) => (col ? value(col.ob, f.key, col.cell) : null))]; const max = Math.max(...vals.map((v) => v ?? 0)); return [
            <tr key={f.key}><th colSpan={vals.length} scope="rowgroup" className="pt-2.5 text-left text-[11px] font-normal text-mute">{f.name}</th></tr>,
            <tr key={f.key + 'v'}>{vals.map((v, k) => <td key={k} className="font-mono">{k > 0 && !cols[k - 1] ? '' : fmtVal(v, f)}<Bar v={v} max={max} color={colorOf(k === 0 ? b.id : others[k - 1])} /></td>)}</tr>]; })}
        </tbody>
      </table>
      <p className="mt-2 text-[11px] text-mute">Likeness of this cell to each body (its {nameOf(data, others[0])} and {others.slice(1).map((o) => nameOf(data, o)).join(', ')} neighbours on average): {others.map((o) => { const v = value(b, `compare_${c.id}_${o}_like`, i); return `${nameOf(data, o)} ${v == null ? 'n/a' : `${Math.round(v * 100)}%`}`; }).join(' · ')}</p>
    </div>);
}

export function DetailCard({ data }: { data: Data }) {
  const { selected, select, view } = useStore();
  useEffect(() => { const k = (e: KeyboardEvent) => e.key === 'Escape' && select(null); addEventListener('keydown', k); return () => removeEventListener('keydown', k); }, [select]);
  if (!selected || selected.body !== view) return null;
  const b = data.bodies[view], i = selected.cell;
  const failed = (data.index.filters[b.id] ?? []).filter((r) => value(b, `filters_pass_${r.id}`, i) === 0).map((r) => r.id);
  const site = data.index.sites.find((s) => s.body === b.id && s.cell === i);
  return (
    <section aria-label="Cell details" className="absolute right-4 top-4 z-20 max-h-[calc(100%-2rem)] w-[22rem] overflow-y-auto rounded-lg border border-line bg-panel/95 p-4 backdrop-blur max-md:inset-x-3 max-md:top-3 max-md:w-auto">
      <div className="flex items-start justify-between">
        <div><h2 className="flex items-center gap-2 font-mono text-sm"><span className="size-2 rounded-full" style={{ background: colorOf(b.id) }} />{fmtLat(cellLat(b, i))}, {fmtLon(cellLon(b, i))}</h2>
          <p className="text-xs text-mute">{site ? `${site.name} · ` : ''}{b.name} cell {i}</p></div>
        <button onClick={() => select(null)} aria-label="Close details" className="rounded p-1 text-mute hover:text-white"><X size={16} /></button>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
        {data.index.measurements.filter((m) => has(b, m.key)).map((m) => <div key={m.key}><dt className="text-xs text-mute">{m.name}</dt><dd className="font-mono">{fmtVal(value(b, m.key, i), m)}</dd></div>)}
      </dl>
      {(data.index.filters[b.id] ?? []).length > 0 && <p className="mt-2 text-xs text-mute">{failed.length ? <>Excluded by the filters <span className="font-mono text-[#d7dde8]">{failed.join(', ')}</span></> : 'Passes every filter'}</p>}
      <Compared data={data} b={b} i={i} />
      <ul className="mt-4 space-y-3 border-t border-line pt-3">
        {data.index.experiments.filter((a) => has(b, `experiment_${a.id}_label`)).map((a) => { const l = value(b, `experiment_${a.id}_label`, i) ?? 0, q = value(b, `experiment_${a.id}_quality`, i) ?? 0, missing = a.no_data[b.id] ?? []; return (
          <li key={a.id} className="text-sm">
            <div className="flex items-center justify-between gap-2"><span>{a.name}</span>
              <span className="flex items-center gap-1.5">{missing.length > 0 && <span title={`No ${b.name} data for ${missing.join(', ')}`} className="rounded-sm border border-amber-400/40 bg-amber-400/10 px-1.5 py-px text-[10px] text-amber-300">no data</span>}
                <span className="rounded px-1.5 py-px text-xs font-medium" style={{ background: l ? labelColor(b, l) : '#1b2331', color: l ? (labelColor(b, l) === colorOf('mars') || l === allBits(b) ? '#fff' : '#1a1200') : '#8a95a8' }}>{labelText(data, b, l)}</span></span></div>
            <div className="mt-1.5 flex items-center gap-2"><div role="meter" aria-label={`${a.name} quality`} aria-valuemin={0} aria-valuemax={1} aria-valuenow={q} className="h-1.5 flex-1 overflow-hidden rounded-full bg-line">
              <div className="h-full" style={{ width: `${q * 100}%`, background: labelColor(b, l) }} /></div><span className="w-9 text-right font-mono text-xs">{q.toFixed(2)}</span></div>
            <p className="mt-1 font-mono text-xs text-mute">{b.others.filter((o) => has(b, `experiment_${a.id}_score_${o}`)).map((o) => `as ${nameOf(data, o)} ${(value(b, `experiment_${a.id}_score_${o}`, i) ?? 0).toFixed(2)}`).join(' · ')}</p>
            {has(b, `experiment_${a.id}_pass_exclude`) && <Steps data={data} b={b} a={a} i={i} />}
          </li>); })}
      </ul>
    </section>);
}

export function AboutModal({ data }: { data: Data }) {
  const { about, set } = useStore(); const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = ref.current; if (!d) return; if (about && !d.open) d.showModal(); if (!about && d.open) d.close(); }, [about]);
  const ix = data.index;
  return (
    <dialog ref={ref} onClose={() => set({ about: false })} className="m-auto w-[min(36rem,92vw)] rounded-lg border border-line bg-panel p-5 text-[#d7dde8]">
      <div className="flex items-center justify-between"><h2 className="text-base font-semibold">About the data</h2>
        <button onClick={() => set({ about: false })} aria-label="Close" className="text-mute hover:text-white"><X size={16} /></button></div>
      <p className="mt-2 text-sm text-mute">Results of the settings set <span className="font-mono text-[#d7dde8]">{ix.settings}</span>, made {ix.made.replace('T', ' ')}. Every body is divided into cells of about 55 km, and every body is compared with every other.{ix.note ? ` Note: ${ix.note}` : ''}</p>
      <ul className="mt-3 divide-y divide-line text-sm">
        {ix.bodies.map((b) => <li key={b.id} className="py-2"><p className="flex items-center gap-2"><span className="size-2 rounded-full" style={{ background: colorOf(b.id) }} />{b.name} <span className="font-mono text-xs text-mute">{b.ncols} × {b.nrows} cells of {b.cell_deg.toFixed(3)}° ({b.cell_km} km)</span></p>
          <p className="mt-0.5 text-xs text-mute">{Object.entries(b.sources).map(([f, d]) => `${f} from ${d}`).join(' · ') || 'no measurements'}</p></li>)}
        {ix.experiments.map((a) => { const missing = Object.entries(a.no_data).filter(([, m]) => m.length); return (
          <li key={a.id} className="py-2"><p>{a.name}</p><p className="text-xs text-mute">Scores cells of {a.search.map((x) => nameOf(data, x)).join(', ')} as analogs of {a.targets.map((x) => nameOf(data, x)).join(' and ')}.
            {missing.length > 0 && ` No data for: ${missing.map(([body, m]) => `${nameOf(data, body)} (${m.join(', ')})`).join('; ')}.`}</p></li>); })}
      </ul>
    </dialog>);
}
