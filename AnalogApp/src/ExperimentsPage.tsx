// Experiments: define them from factors, define factors from measurements, and see what the last run made of each (analog.engine.define, through the engine's server).
// Every choice is picked from what the engine lists, so a new layer, dataset, factor, filter or site appears here without changes to this page.
import { useEffect, useState, type ReactNode } from 'react';
import { create } from 'zustand';
import { Copy, Map as MapIcon, Plus, Trash2, TriangleAlert, Check, X } from 'lucide-react';
import { useEngine, type Contents, type Defined, type Factor, type FactorInfo, type Line, type Listing } from './api';
import { colorOf } from './data';
import { go, useStore } from './store';
import { Btn, Chips, EngineOff, INPUT, Num, Seg, Tag } from './ui';

type Tab = 'experiments' | 'factors' | 'measurements';
interface Draft { id: string; isNew: boolean; named: boolean; contents: Contents } // named: the id was typed, so it no longer follows the name
interface FactorDraft extends Factor { isNew: boolean }
interface Define { tab: Tab; current: string | null; drafts: Record<string, Draft>; factor: FactorDraft | null; saved: string | null; set: (p: Partial<Define>) => void }
// Kept outside the page so that unsaved changes survive a visit to the map or the data
const useDefine = create<Define>((set) => ({ tab: 'experiments', current: null, drafts: {}, factor: null, saved: null, set: (p) => set(p) }));
const NEW = '+new';

const KINDS = { level: 'A level, directly', value: 'A stated measurement', target_cells: 'The target body’s cells', target_site: 'A site on the target body' } as const;
type Kind = keyof typeof KINDS;
const kindOf = (l: Line): Kind => ('value' in l || 'source' in l ? 'value' : 'target_cells' in l ? 'target_cells' : 'target_site' in l ? 'target_site' : 'level');
const READ: Record<string, string> = { value: 'the measurement as it is', fraction: 'a percentage as 0 to 1', percentile: 'its rank, 0 to 1, among the searched body’s cells', proximity: '1 within the near distance, falling to 0 at the far distance' };
const BETTER: Record<string, string> = { lower: 'only being above the level counts against a cell', higher: 'only being below the level counts against a cell', equal: 'being above or below the level both count against a cell' };
const CELLS = ['median', 'mean', 'min', 'max', 'p05', 'p10', 'p25', 'p75', 'p90', 'p95'];
const COMBINE: Record<string, string> = { rms: 'weighted root mean square of the differences from the levels', mean: 'weighted mean of the differences from the levels', worst: 'the largest difference alone, whatever the weights' };
const num = (x: number | null | undefined) => (x == null ? 'n/a' : String(Number(x.toPrecision(4))));
const UNIT: Record<string, string> = { C: '°C', degrees: '°' };
const slug = (name: string) => name.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^[^a-z]+|_+$/g, '');
const clean = <T,>(x: T): T => JSON.parse(JSON.stringify(x, (_, v) => (v === '' ? undefined : v))); // as it is saved: nothing empty
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
const blank = (bodies: string[]): Contents => ({ name: 'New experiment', about: '', search: bodies, margin: 0.03, rank_among: [], exclude: [], require: [], prefer: [], check_sites: [] });

// What stands in the way of saving, in words; the engine checks again when it saves.
function problems(d: Draft, listing: Listing): string[] {
  const c = d.contents, out: string[] = [], factor = (id: string) => listing.factors.find((f) => f.id === id);
  if (!c.name?.trim()) out.push('Give the experiment a name.');
  if (d.isNew && !/^[a-z][a-z0-9_]*$/.test(d.id)) out.push('The id is lower-case letters, digits and _, starting with a letter.');
  if (d.isNew && listing.experiments.some((e) => e.id === d.id)) out.push(`There already is an experiment with the id ${d.id}.`);
  if (!c.search.length) out.push('Choose at least one body to search.');
  if (c.margin == null) out.push('Give the margin a number.');
  for (const l of c.require ?? []) {
    if (!factor(l.factor)) out.push(`Required: the factor ${l.factor} is not in the factors.`);
    else if (l.min == null && l.max == null) out.push(`Required ${l.factor}: give a minimum, a maximum or both.`);
    else if (factor(l.factor)!.feature.includes('{target}') && !l.target) out.push(`Required ${l.factor}: choose the body it is compared with.`);
  }
  for (const l of c.prefer) {
    const what = `Preferred ${l.factor} (as an analog of ${listing.bodies.find((b) => b.id === l.target)?.name ?? l.target})`, kind = kindOf(l);
    if (!factor(l.factor)) out.push(`${what}: the factor is not in the factors.`);
    if (!(l.weight! > 0)) out.push(`${what}: the weight has to be above 0.`);
    if (kind === 'level' && l.level == null) out.push(`${what}: give the level a number.`);
    if (kind === 'value' && (l.value == null || !l.source?.trim())) out.push(`${what}: a stated measurement needs its number and where it comes from.`);
    if (kind === 'target_site' && !l.target_site) out.push(`${what}: choose the site.`);
    if (kind === 'target_cells' && !/^(mean|median|min|max|p\d+(\.\d+)?)$/.test(l.target_cells ?? '')) out.push(`${what}: the statistic is mean, median, min, max or p and a number.`);
  }
  return out;
}

export default function ExperimentsPage() {
  const { online, listing, listingError, loadListing, settings } = useEngine();
  const { tab, drafts, factor, set } = useDefine();
  useEffect(() => { if (online) void loadListing(); }, [online, settings, loadListing]);
  const unsaved = Object.keys(drafts).length > 0 || !!factor;
  useEffect(() => { if (!unsaved) return; const warn = (e: BeforeUnloadEvent) => e.preventDefault(); addEventListener('beforeunload', warn); return () => removeEventListener('beforeunload', warn); }, [unsaved]);
  if (!online) return <EngineOff what="Defining experiments" />;
  if (listingError) return (
    <div className="mx-auto mt-10 max-w-2xl rounded-lg border border-line bg-panel p-5 text-sm">
      <h2 className="text-base font-semibold">The settings cannot be read</h2>
      <p role="alert" className="mt-1.5 text-red-300">{listingError}</p>
      <p className="mt-2 text-mute">Fix the file in <span className="font-mono text-[#d7dde8]">AnalogEngine/settings/{settings}/</span>, then try again.</p>
      <div className="mt-3"><Btn onClick={() => void loadListing()}>Try again</Btn></div>
    </div>);
  if (!listing) return <p className="p-6 text-sm text-mute">Reading the settings and the tables…</p>;
  const TABS: { id: Tab; name: ReactNode }[] = [{ id: 'experiments', name: `Experiments ${listing.experiments.length}` }, { id: 'factors', name: `Factors ${listing.factors.length}` }, { id: 'measurements', name: 'Measurements' }];
  return (
    <div className="absolute inset-0 flex flex-col">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line px-4 py-2">
        <h1 className="text-lg font-semibold">Experiments</h1>
        <Seg label="What to define" options={TABS} value={tab} onChange={(t) => set({ tab: t })} />
        <p className="text-xs text-mute">{tab === 'experiments' ? 'An experiment says which cells suit a use, as an analog of which body, in terms of factors.' : tab === 'factors' ? 'A factor says once what an idea such as “dry” means: a measurement, how it is read, and which way is better.' : 'Everything the engine has measured per cell. Any of it can become a factor.'}</p>
      </div>
      <div className="min-h-0 flex-1">
        {tab === 'experiments' ? <Experiments listing={listing} /> : tab === 'factors' ? <Factors listing={listing} /> : <Measurements listing={listing} />}
      </div>
    </div>);
}

// ----------------------------------------------------------------------------- experiments

function Experiments({ listing }: { listing: Listing }) {
  const { current, drafts, set } = useDefine();
  const ids = listing.experiments.map((e) => e.id), shown = current && (ids.includes(current) || drafts[current]) ? current : ids[0] ?? (drafts[NEW] ? NEW : null);
  const start = (contents: Contents) => set({ current: NEW, drafts: { ...drafts, [NEW]: { id: slug(contents.name), isNew: true, named: false, contents } } });
  const entry = listing.experiments.find((e) => e.id === shown);
  const sites = (e: Defined) => { const n = Object.values(e.last?.cells ?? {}).reduce((t, by) => t + Object.values(by).reduce((a, b) => a + b, 0), 0); return e.last ? `${n.toLocaleString()} sites` : 'not run yet'; };
  return (
    <div className="flex h-full max-md:flex-col">
      <nav aria-label="Experiments" className="shrink-0 overflow-y-auto border-line p-2 max-md:max-h-40 max-md:border-b md:w-60 md:border-r">
        <ul className="space-y-0.5">
          {listing.experiments.map((e) => { const d = drafts[e.id]; return (
            <li key={e.id}><button aria-current={shown === e.id ? 'true' : undefined} onClick={() => set({ current: e.id })}
              className={`w-full rounded-md px-2.5 py-1.5 text-left focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-signal ${shown === e.id ? 'bg-white/10' : 'hover:bg-white/5'}`}>
              <span className="flex items-center justify-between gap-2 text-sm"><span className="truncate">{d?.contents.name ?? e.contents.name ?? e.id}</span>
                {e.error ? <Tag kind="bad">problem</Tag> : d ? <Tag kind="warn">unsaved</Tag> : e.changed && <Tag title="Changed since the results were made">not run</Tag>}</span>
              <span className="block truncate text-xs text-mute"><span className="font-mono">{e.id}</span> · {sites(e)}</span></button></li>); })}
          {drafts[NEW] && <li><button aria-current={shown === NEW ? 'true' : undefined} onClick={() => set({ current: NEW })} className={`w-full rounded-md px-2.5 py-1.5 text-left ${shown === NEW ? 'bg-white/10' : 'hover:bg-white/5'}`}>
            <span className="flex items-center justify-between gap-2 text-sm"><span className="truncate">{drafts[NEW].contents.name || 'New experiment'}</span><Tag kind="warn">unsaved</Tag></span>
            <span className="block text-xs text-mute">new</span></button></li>}
        </ul>
        <div className="mt-2 px-1"><Btn disabled={!!drafts[NEW]} title={drafts[NEW] ? 'Save or discard the new experiment first' : undefined} onClick={() => start(blank(listing.bodies.map((b) => b.id)))}><Plus size={13} aria-hidden />New experiment</Btn></div>
      </nav>
      <div className="min-w-0 flex-1 overflow-y-auto">
        {shown ? <Editor key={shown} listing={listing} entry={entry} draft={drafts[shown]} onCopy={(c) => start({ ...c, name: `${c.name} copy` })} />
          : <p className="p-6 text-sm text-mute">No experiments yet. Press New experiment to define the first.</p>}
      </div>
    </div>);
}

const H = ({ children, hint }: { children: ReactNode; hint?: ReactNode }) => <div className="mb-1.5 mt-5 flex flex-wrap items-baseline gap-x-2 border-t border-line pt-3"><h3 className="text-sm font-medium">{children}</h3>{hint && <p className="text-xs text-mute">{hint}</p>}</div>;
const TH = 'px-1.5 pb-1 text-left text-[11px] font-normal text-mute first:pl-0';
const TD = 'px-1.5 py-1 align-top first:pl-0';

function Editor({ listing, entry, draft, onCopy }: { listing: Listing; entry?: Defined; draft?: Draft; onCopy: (c: Contents) => void }) {
  const { drafts, saved, set } = useDefine(), { post, loadListing, run, state, settings } = useEngine();
  const [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const d: Draft = draft ?? { id: entry!.id, isNew: false, named: true, contents: entry!.contents }, c = d.contents, key = d.isNew ? NEW : d.id;
  const dirty = d.isNew || (!!draft && !same(clean(c), clean(entry!.contents)));
  const put = (next: Draft) => { setError(''); set({ saved: null, drafts: { ...drafts, [key]: next } }); };
  const change = (patch: Partial<Contents>) => put({ ...d, contents: { ...c, ...patch } });
  const discard = () => { const { [key]: _, ...rest } = drafts; set({ drafts: rest, ...(d.isNew ? { current: null } : {}) }); setError(''); };
  const factor = (id: string): FactorInfo | undefined => listing.factors.find((f) => f.id === id);
  const body = (id: string) => listing.bodies.find((b) => b.id === id)?.name ?? id;
  const unit = (f?: Factor) => { if (!f || f.feature.startsWith('compare.')) return ''; const [layer, fn, ...st] = f.feature.split('.'); const u = listing.measurements.find((m) => m.id === `${layer}.${fn}`)?.statistics.find((s) => s.id === st.join('.'))?.unit ?? ''; return UNIT[u] ?? u; };
  const wrong = problems(d, listing);

  const save = async () => {
    setBusy(true);
    const why = await post('experiment', { id: d.id, contents: clean(c), new: d.isNew });
    setBusy(false); setError(why);
    if (why) return;
    await loadListing();
    const { [key]: _, ...rest } = useDefine.getState().drafts;
    set({ drafts: rest, current: d.id, saved: d.id });
  };
  const remove = async () => {
    if (!confirm(`Delete the experiment “${c.name}”? Its file settings/${settings}/experiments/${d.id}.toml is removed.`)) return;
    const why = await post('experiment/remove', { id: d.id });
    setError(why); if (!why) { discard(); await loadListing(); set({ current: null }); }
  };

  // filters a cell can be asked to pass: every group and id of any body's filters, and whatever the file already names
  const filterNames = [...new Set([...Object.values(listing.filters).flat().flatMap((f) => [f.group, f.id]), ...(c.exclude ?? []), ...(c.rank_among ?? [])].filter(Boolean) as string[])];
  const filterOptions = filterNames.map((name) => { const members = Object.values(listing.filters).flat().filter((f) => f.group === name || f.id === name);
    return { id: name, title: members.length ? members.map((f) => `${body(f.body)} ${f.id}: ${f.feature} ${f.min != null ? `≥ ${f.min}` : ''}${f.max != null ? `≤ ${f.max}` : ''}${f.on ? '' : ' (off)'}`).join('\n') : 'Not a filter of any body' }; });
  const factorOptions = (now: string) => <>{!factor(now) && <option value={now}>{now} (not a factor)</option>}{listing.factors.map((f) => <option key={f.id} value={f.id}>{f.id}</option>)}</>;
  const meaning = (f?: FactorInfo) => (f ? <span title={f.note}>{f.feature} · read as {f.read}{f.read === 'proximity' ? ` (${f.near} to ${f.far} km)` : ''} · {f.better === 'equal' ? 'at the level is best' : `${f.better} is better`}</span> : null);
  const first = listing.factors[0]?.id ?? '';

  const require = c.require ?? [], prefer = c.prefer ?? [];
  const setRequire = (k: number, patch: Partial<Line> | null) => change({ require: patch ? require.map((l, i) => (i === k ? { ...l, ...patch } : l)) : require.filter((_, i) => i !== k) });
  const setPrefer = (k: number, next: Line | null) => change({ prefer: next ? prefer.map((l, i) => (i === k ? next : l)) : prefer.filter((_, i) => i !== k) });
  const addPrefer = (target: string) => { const at = prefer.map((l) => l.target).lastIndexOf(target) + 1 || prefer.length; change({ prefer: [...prefer.slice(0, at), { target, factor: first, level: 0.5, weight: 1, on: true }, ...prefer.slice(at)] }); };
  const withKind = (l: Line, kind: Kind): Line => { const { level, value, source, target_cells, target_site, ...rest } = l;
    return kind === 'level' ? { ...rest, level: level ?? 0.5 } : kind === 'value' ? { ...rest, value, source: source ?? '' } : kind === 'target_cells' ? { ...rest, target_cells: target_cells ?? 'median' } : { ...rest, target_site: target_site ?? listing.sites[l.target!]?.[0] ?? '' }; };
  const targets = [...new Set(prefer.map((l) => l.target!))], untargeted = listing.bodies.filter((b) => !targets.includes(b.id));
  const siteChoices = c.search.map((b) => [b, (listing.sites[b] ?? []).filter((s) => !(c.check_sites ?? []).includes(s))] as const).filter(([, list]) => list.length);

  // per searched body, whether the engine's data lets it be scored: said here, before running
  const coverage = c.search.map((b) => {
    const lines = prefer.filter((l) => l.on !== false && l.target !== b), lacks = (l: Line) => !factor(l.factor)?.bodies.includes(b);
    const required = [...new Set(require.filter(lacks).map((l) => l.factor))], missing = [...new Set(lines.filter(lacks).map((l) => l.factor))], n = lines.filter((l) => !lacks(l)).length;
    const text = !lines.length ? 'not scored: no preference is for another body' : required.length ? `no sites: no data for the required ${required.join(', ')}` : !n ? `not scored: no data for ${missing.join(', ')}` : missing.length ? `scored on ${n} of ${lines.length} preferences; no data for ${missing.join(', ')}` : `data for all ${lines.length} preferences`;
    return { b, text, ok: !!lines.length && !required.length && !missing.length };
  });

  return (
    <div className="mx-auto max-w-5xl px-4 pb-10">
      <div className="sticky top-0 z-10 -mx-4 flex flex-wrap items-center gap-2 border-b border-line bg-[#070a10] px-4 py-2">
        <input value={c.name ?? ''} onChange={(e) => put({ ...d, id: d.isNew && !d.named ? slug(e.target.value) : d.id, contents: { ...c, name: e.target.value } })} aria-label="Name" placeholder="Name" className={`${INPUT} min-w-40 flex-1 !text-[15px] font-medium`} />
        {d.isNew ? <label className="flex items-center gap-1.5 text-xs text-mute">id<input value={d.id} onChange={(e) => put({ ...d, id: e.target.value, named: true })} aria-label="Id: the file name" title="The file name, and the name in result columns. It cannot be changed later." className={`${INPUT} w-36 font-mono`} /></label>
          : <span className="font-mono text-xs text-mute" title={`settings/${settings}/experiments/${d.id}.toml`}>{d.id}</span>}
        <Btn kind="primary" disabled={!dirty || busy || wrong.length > 0} onClick={() => void save()}>{busy ? 'Saving…' : 'Save'}</Btn>
        <Btn disabled={!draft} onClick={discard}>{d.isNew ? 'Discard' : 'Revert'}</Btn>
        {!d.isNew && <Btn onClick={() => onCopy(clean(c))} disabled={!!drafts[NEW]} title="Start a new experiment from this one"><Copy size={13} aria-hidden />Duplicate</Btn>}
        {!d.isNew && <Btn kind="danger" onClick={() => void remove()} aria-label="Delete the experiment"><Trash2 size={13} aria-hidden /></Btn>}
      </div>
      <div id="e-messages" aria-live="polite" className="mt-2 space-y-1 text-[13px]">
        {entry?.error && <p role="alert" className="text-red-300">The file as it is on disk cannot be used: {entry.error}. Fix it here and save.</p>}
        {error && <p role="alert" className="text-red-300">Not saved: {error}</p>}
        {dirty && wrong.map((w) => <p key={w} className="text-amber-300">{w}</p>)}
        {saved === d.id && !dirty && entry?.changed && <p className="flex flex-wrap items-center gap-2 text-signal"><Check size={14} aria-hidden />Saved. The results and the map still show the experiment as it was.
          <Btn kind="primary" disabled={!!state?.job.running} onClick={() => void run(['experiments', 'results', 'app'])}>Update results</Btn></p>}
      </div>

      <div className="mt-3 grid grid-cols-[7rem_minmax(0,1fr)] items-start gap-x-3 gap-y-2.5 text-[13px]">
        <label htmlFor="e-about" className="pt-1 text-mute">About</label>
        <textarea id="e-about" rows={2} value={c.about ?? ''} onChange={(e) => change({ about: e.target.value })} placeholder="What the experiment is for, and where its numbers come from" className={`${INPUT} w-full`} />
        <span className="pt-0.5 text-mute">Search</span>
        <div><Chips label="Bodies whose cells are scored" options={listing.bodies.map((b) => ({ id: b.id, name: b.name, color: colorOf(b.id) }))} value={c.search} onChange={(v) => change({ search: listing.bodies.map((b) => b.id).filter((b) => v.includes(b)) })} />
          <ul className="mt-1.5 space-y-0.5 text-xs">{coverage.map(({ b, text, ok }) => <li key={b} className={`flex gap-1.5 ${ok ? 'text-mute' : 'text-amber-300'}`}>{ok ? <Check size={13} className="mt-px shrink-0 text-signal" aria-hidden /> : <TriangleAlert size={13} className="mt-px shrink-0" aria-hidden />}<span>{body(b)}: {text}</span></li>)}</ul></div>
        <span className="pt-0.5 text-mute">Leave out</span>
        <div><Chips label="Filters a cell has to pass" options={filterOptions} value={c.exclude ?? []} onChange={(v) => change({ exclude: v })} />
          <p className="mt-1 text-xs text-mute">Cells failing any chosen filter are left out. A body without the filter is not asked. Hover a filter to see its rule.</p></div>
        <span className="pt-0.5 text-mute">Rank among</span>
        <div><Chips label="Cells that percentile ranks are among" options={filterOptions} value={c.rank_among ?? []} onChange={(v) => change({ rank_among: v })} />
          <p className="mt-1 text-xs text-mute">Percentile ranks are among the searched body’s cells that pass these filters (none chosen: all its cells).</p></div>
        <label htmlFor="e-margin" className="pt-1 text-mute">Margin</label>
        <div className="flex items-center gap-2"><Num value={c.margin} onChange={(v) => change({ margin: v as number })} step={0.01} min={0} aria-label="Margin" className="w-20" /><span className="text-xs text-mute">When a cell’s two best scores are closer than this, its label is “both”.</span></div>
        <label htmlFor="e-combine" className="pt-1 text-mute">Score from</label>
        <div className="flex items-center gap-2"><select id="e-combine" value={c.combine ?? 'rms'} onChange={(e) => change({ combine: e.target.value })} className={INPUT}>{[...new Set([...listing.combines, c.combine ?? 'rms'])].map((x) => <option key={x}>{x}</option>)}</select>
          <span className="text-xs text-mute">{COMBINE[c.combine ?? 'rms'] ?? ''}</span></div>
      </div>

      <H hint="A cell that does not meet these is not a site. Limits are in the measurement’s own unit.">Required</H>
      {require.length > 0 && <table className="text-[13px]"><thead><tr><th className={TH}>Factor</th><th className={TH}>At least</th><th className={TH}>At most</th><th className={TH}>Note</th><th className={TH} /></tr></thead>
        <tbody>{require.map((l, k) => { const f = factor(l.factor), targeted = !!f?.feature.includes('{target}'); return (
          <tr key={k}>
            <td className={TD}><select value={l.factor} onChange={(e) => setRequire(k, { factor: e.target.value, target: factor(e.target.value)?.feature.includes('{target}') ? l.target ?? listing.bodies[0].id : undefined })} aria-label="Factor" className={`${INPUT} w-48`}>{factorOptions(l.factor)}</select>
              {targeted && <select value={l.target ?? ''} onChange={(e) => setRequire(k, { target: e.target.value })} aria-label="Compared with" className={`${INPUT} ml-1.5`}>{listing.bodies.map((b) => <option key={b.id} value={b.id}>vs {b.name}</option>)}</select>}
              <p className="mt-0.5 max-w-80 text-[11px] text-mute">{meaning(f)}</p></td>
            <td className={TD}><Num value={l.min} onChange={(v) => setRequire(k, { min: v })} aria-label="At least" placeholder="none" /></td>
            <td className={TD}><Num value={l.max} onChange={(v) => setRequire(k, { max: v })} aria-label="At most" placeholder="none" /> <span className="text-xs text-mute">{unit(f)}</span></td>
            <td className={TD}><input value={l.note ?? ''} onChange={(e) => setRequire(k, { note: e.target.value })} aria-label="Note" placeholder="why" className={`${INPUT} w-56`} /></td>
            <td className={TD}><button onClick={() => setRequire(k, null)} aria-label={`Remove the requirement ${l.factor}`} className="rounded p-1 text-mute hover:text-white"><X size={14} /></button></td>
          </tr>); })}</tbody></table>}
      <Btn className="mt-1" disabled={!first} onClick={() => change({ require: [...require, { factor: first }] })}><Plus size={13} aria-hidden />Add a requirement</Btn>

      <H hint="What a good analog of each body looks like. A site’s score for a body is how close it is to these levels; the weights say how much each counts.">Preferred</H>
      {targets.map((t) => (
        <div key={t} className="mb-3 rounded-md border border-line p-2.5">
          <h4 className="flex items-center gap-2 text-[13px] font-medium"><span className="size-2 rounded-full" style={{ background: colorOf(t) }} />As an analog of {body(t)}</h4>
          <div className="overflow-x-auto"><table className="mt-1.5 text-[13px]"><thead><tr><th className={TH}>On</th><th className={TH}>Factor</th><th className={TH}>Level given as</th><th className={TH}>Level</th><th className={TH}>Weight</th><th className={TH}>Note</th><th className={TH} /></tr></thead>
            <tbody>{prefer.map((l, k) => { if (l.target !== t) return null; const f = factor(l.factor), kind = kindOf(l), u = unit(f);
              const found = Object.entries(entry?.last?.levels ?? {}).map(([b, lines]) => [b, lines.find((x) => x.target === t && x.factor === l.factor)] as const).filter(([, x]) => x && kind !== 'level');
              return (
              <tr key={k} className={l.on === false ? 'opacity-50' : ''}>
                <td className={TD}><input type="checkbox" checked={l.on !== false} onChange={(e) => setPrefer(k, { ...l, on: e.target.checked })} aria-label={`Use ${l.factor}`} className="mt-1.5 size-4 accent-[#5eead4]" /></td>
                <td className={TD}><select value={l.factor} onChange={(e) => setPrefer(k, { ...l, factor: e.target.value })} aria-label="Factor" className={`${INPUT} w-48`}>{factorOptions(l.factor)}</select>
                  <p className="mt-0.5 max-w-64 text-[11px] text-mute">{meaning(f)}</p></td>
                <td className={TD}><select value={kind} onChange={(e) => setPrefer(k, withKind(l, e.target.value as Kind))} aria-label="Level given as" className={`${INPUT} w-44`}>{Object.entries(KINDS).map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></td>
                <td className={`${TD} min-w-52`}>
                  {kind === 'level' && <><Num value={l.level} onChange={(v) => setPrefer(k, { ...l, level: v })} step={0.05} aria-label="Level" /> <span className="text-[11px] text-mute">{f?.read === 'percentile' ? 'rank, 0 to 1' : f?.read === 'value' ? u : '0 to 1'}</span></>}
                  {kind === 'value' && <><Num value={l.value} onChange={(v) => setPrefer(k, { ...l, value: v })} aria-label="Measurement" /> <span className="text-[11px] text-mute">{u}</span>
                    <input value={l.source ?? ''} onChange={(e) => setPrefer(k, { ...l, source: e.target.value })} aria-label="Source of the measurement" placeholder="where it comes from (needed)" className={`${INPUT} mt-1 block w-52`} /></>}
                  {kind === 'target_cells' && <><select value={l.target_cells} onChange={(e) => setPrefer(k, { ...l, target_cells: e.target.value })} aria-label="Statistic over the target body's cells" className={INPUT}>{[...new Set([...CELLS, l.target_cells ?? 'median'])].map((s) => <option key={s}>{s}</option>)}</select> <span className="text-[11px] text-mute">of {body(t)}’s cells</span></>}
                  {kind === 'target_site' && <select value={l.target_site} onChange={(e) => setPrefer(k, { ...l, target_site: e.target.value })} aria-label="Site on the target body" className={`${INPUT} w-52`}>{[...new Set([...(listing.sites[t] ?? []), ...(l.target_site ? [l.target_site] : [])])].map((s) => <option key={s}>{s}</option>)}</select>}
                  {found.map(([b, x]) => <p key={b} className={`mt-0.5 text-[11px] ${x!.level == null ? 'text-amber-300' : 'text-mute'}`}>{x!.level == null ? `last run, for ${body(b)} cells: no level, as ${body(b)} or ${body(t)} has no data for it` : `last run, for ${body(b)} cells: ${num(x!.measured)} ${u} → level ${num(x!.level)}`}</p>)}
                </td>
                <td className={TD}><Num value={l.weight} onChange={(v) => setPrefer(k, { ...l, weight: v })} step={0.5} min={0} aria-label="Weight" className="w-16" /></td>
                <td className={TD}><input value={l.note ?? ''} onChange={(e) => setPrefer(k, { ...l, note: e.target.value })} aria-label="Note" placeholder="why" className={`${INPUT} w-40`} /></td>
                <td className={TD}><button onClick={() => setPrefer(k, null)} aria-label={`Remove the preference ${l.factor} for ${body(t)}`} className="rounded p-1 text-mute hover:text-white"><X size={14} /></button></td>
              </tr>); })}</tbody></table></div>
          <Btn className="mt-1" onClick={() => addPrefer(t)}><Plus size={13} aria-hidden />Add a preference</Btn>
        </div>))}
      <div className="flex flex-wrap items-center gap-2 text-[13px] text-mute">{untargeted.length > 0 && first && <>Add what an analog of
        {untargeted.map((b) => <Btn key={b.id} onClick={() => addPrefer(b.id)}><span className="size-2 rounded-full" style={{ background: colorOf(b.id) }} />{b.name}</Btn>)} looks like.</>}
        {!first && 'There are no factors yet: define one under Factors first.'}</div>

      <H hint="Known places that should come out as sites and rank well. Every run reports how they did.">Check sites</H>
      <div className="flex flex-wrap items-center gap-1.5 text-[13px]">
        {(c.check_sites ?? []).map((s) => <span key={s} className="flex items-center gap-1 rounded-md border border-line py-0.5 pl-2 pr-1">{s}<button onClick={() => change({ check_sites: c.check_sites!.filter((x) => x !== s) })} aria-label={`Remove ${s}`} className="rounded p-0.5 text-mute hover:text-white"><X size={12} /></button></span>)}
        <select value="" onChange={(e) => e.target.value && change({ check_sites: [...(c.check_sites ?? []), e.target.value] })} aria-label="Add a check site" className={INPUT}>
          <option value="">Add a site…</option>
          {siteChoices.map(([b, list]) => <optgroup key={b} label={body(b)}>{list.map((s) => <option key={s}>{s}</option>)}</optgroup>)}
        </select>
      </div>

      {!d.isNew && entry && <LastRun entry={entry} listing={listing} stale={dirty || entry.changed} />}
    </div>);
}

function LastRun({ entry, listing, stale }: { entry: Defined; listing: Listing; stale: boolean }) {
  const set = useStore((s) => s.set), body = (id: string) => listing.bodies.find((b) => b.id === id)?.name ?? id, last = entry.last;
  const label = (l: string) => (l === 'both' ? 'both' : body(l));
  return (<>
    <H hint={!last ? undefined : stale ? 'From before the latest changes: update the results to see their effect.' : 'What the engine made of this definition.'}>Last run</H>
    {!last ? <p className="text-[13px] text-mute">Not run yet. Save, then press Update results.</p> : (
      <div className="space-y-3 text-[13px]">
        {Object.keys(last.sites).map((b) => { const cells = last.cells[b] ?? {}, total = Object.values(cells).reduce((a, x) => a + x, 0), checked = last.sites[b] ?? [], above = checked.filter((x) => x.above != null).map((x) => x.above!).sort((a, z) => a - z);
          const median = above.length ? (above[Math.floor((above.length - 1) / 2)] + above[Math.ceil((above.length - 1) / 2)]) / 2 : null;
          return (
          <div key={b}>
            <p><span className="mr-1.5 inline-block size-2 rounded-full" style={{ background: colorOf(b) }} /><span className="font-medium">{body(b)}</span>: {total.toLocaleString()} sites{total > 0 && <span className="text-mute"> ({Object.entries(cells).map(([l, n]) => `${label(l)} ${n.toLocaleString()}`).join(' · ')})</span>}
              {(last.no_data[b] ?? []).length > 0 && <span className="text-amber-300"> · no data for {last.no_data[b].join(', ')}</span>}</p>
            {checked.length > 0 && <table className="mt-1 text-xs"><thead><tr><th className={TH}>Check site</th><th className={TH}>Label</th><th className={TH}>Quality</th><th className={TH}>Ranks above</th></tr></thead>
              <tbody>{checked.map((x) => <tr key={x.site}><td className={TD}>{x.site}</td><td className={TD}>{x.label ? label(x.label) : <span className="text-amber-300">not a site</span>}</td><td className={`${TD} font-mono`}>{x.quality == null ? '' : x.quality.toFixed(2)}</td><td className={`${TD} font-mono`}>{x.above == null ? '' : `${Math.round(x.above * 100)}% of sites`}</td></tr>)}</tbody></table>}
            {median != null && <p className="mt-0.5 text-xs text-mute">{above.length} of {checked.length} check sites are sites; at the median they rank above {Math.round(median * 100)}% of the experiment’s sites (50% is what chance gives).</p>}
          </div>); })}
        {!stale && <Btn onClick={() => { set({ experiments: [entry.id] }); go('map'); }}><MapIcon size={13} aria-hidden />Show on the map</Btn>}
      </div>)}
  </>);
}

// ----------------------------------------------------------------------------- factors

function Factors({ listing }: { listing: Listing }) {
  const { factor: draft, set } = useDefine(), { post, loadListing } = useEngine();
  const [error, setError] = useState('');
  const body = (id: string) => listing.bodies.find((b) => b.id === id)?.name ?? id;
  const plain = ({ bodies: _, used_by: __, ...f }: FactorInfo): Factor => f;
  const old = draft && !draft.isNew ? listing.factors.find((f) => f.id === draft.id) : undefined;
  const write = async (lines: Factor[]) => { const why = await post('factors', { factors: lines.map(clean) }); setError(why); if (!why) { await loadListing(); set({ factor: null }); } };
  const save = () => { const { isNew, ...f } = draft!, line = f.read === 'proximity' ? f : { ...f, near: undefined, far: undefined }; return write(isNew ? [...listing.factors.map(plain), line] : listing.factors.map((x) => (x.id === f.id ? line : plain(x)))); };
  const remove = () => confirm(`Delete the factor ${draft!.id}?`) && write(listing.factors.filter((x) => x.id !== draft!.id).map(plain));
  const edit = (patch: Partial<FactorDraft>) => { setError(''); set({ factor: { ...draft!, ...patch } }); };
  const features = listing.measurements.flatMap((m) => m.statistics.filter((s) => s.bodies.length).map((s) => ({ group: m.layer, id: `${m.id}.${s.id}`, name: `${m.name}, ${s.id}${s.unit ? ` (${s.unit})` : ''}: ${s.bodies.map(body).join(', ')}` })));
  const compared = listing.comparisons.flatMap((c) => c.columns.map((col) => ({ group: 'Comparison results', id: `compare.${c.id}.${col}`, name: `${c.id}: ${col.replace('{target}', 'target body')}` })));
  const groups = [...new Set([...features, ...compared].map((f) => f.group))];
  const wrong = !draft ? [] : [!/^[a-z][a-z0-9_]*$/.test(draft.id) && 'The id is lower-case letters, digits and _, starting with a letter.', draft.isNew && listing.factors.some((f) => f.id === draft.id) && `There already is a factor called ${draft.id}.`, draft.read === 'proximity' && !(draft.far! > draft.near!) && 'Proximity needs a near distance smaller than the far distance.'].filter(Boolean) as string[];
  return (
    <div className="flex h-full max-lg:flex-col">
      <div className="min-w-0 flex-1 overflow-auto p-4">
        <div className="mb-2 flex items-center gap-3"><Btn disabled={!!draft} onClick={() => set({ factor: { id: '', feature: features[0]?.id ?? '', read: 'percentile', better: 'lower', note: '', isNew: true } })}><Plus size={13} aria-hidden />New factor</Btn>
          <span className="text-xs text-mute">Select a factor to change it. The numbers (levels, weights, limits) are in the experiments.</span></div>
        <table className="w-full border-separate border-spacing-0 rounded-lg border border-line bg-panel text-[13px]">
          <thead><tr className="text-left text-xs text-mute [&>th]:border-b [&>th]:border-line [&>th]:px-3 [&>th]:py-2 [&>th]:font-medium"><th>Factor</th><th>Measurement</th><th>Read as</th><th>Better</th><th>Data on</th><th>Used by</th></tr></thead>
          <tbody>{listing.factors.map((f) => (
            <tr key={f.id} onClick={() => { setError(''); set({ factor: { ...plain(f), isNew: false } }); }} aria-selected={draft?.id === f.id && !draft.isNew}
              className={`cursor-pointer align-top [&>td]:border-b [&>td]:border-line [&>td]:px-3 [&>td]:py-1.5 ${draft?.id === f.id && !draft.isNew ? 'bg-signal/[0.07]' : 'hover:bg-white/[0.03]'}`}>
              <td><button className="font-mono text-[#d7dde8] underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-signal">{f.id}</button><div className="max-w-72 text-xs text-mute">{f.note}</div></td>
              <td className="font-mono text-xs">{f.feature}</td><td>{f.read}{f.read === 'proximity' && <span className="text-mute"> {f.near} to {f.far} km</span>}</td><td>{f.better}</td>
              <td>{f.bodies.length ? <span className="flex gap-1">{f.bodies.map((b) => <span key={b} title={body(b)} className="size-2.5 rounded-full" style={{ background: colorOf(b) }} />)}<span className="sr-only">{f.bodies.map(body).join(', ')}</span></span> : <Tag kind="warn">no data</Tag>}</td>
              <td className="text-xs text-mute">{f.used_by.join(', ') || 'not used'}</td>
            </tr>))}</tbody>
        </table>
      </div>
      {draft && <aside aria-label={draft.isNew ? 'New factor' : `Factor ${draft.id}`} className="shrink-0 overflow-y-auto border-line p-4 text-[13px] max-lg:border-t lg:w-[24rem] lg:border-l">
        <div className="flex items-center justify-between"><h2 className="text-sm font-semibold">{draft.isNew ? 'New factor' : <>Factor <span className="font-mono">{draft.id}</span></>}</h2>
          <button onClick={() => set({ factor: null })} aria-label="Close without saving" className="rounded p-1 text-mute hover:text-white"><X size={16} /></button></div>
        <div className="mt-3 grid grid-cols-[5.5rem_minmax(0,1fr)] items-start gap-x-3 gap-y-3">
          {draft.isNew && <><label htmlFor="f-id" className="pt-1 text-mute">Id</label><div><input id="f-id" value={draft.id} onChange={(e) => edit({ id: e.target.value })} placeholder="such as dusty" className={`${INPUT} w-full font-mono`} /><p className="mt-0.5 text-xs text-mute">The name experiments use. It cannot be changed later.</p></div></>}
          <label htmlFor="f-feature" className="pt-1 text-mute">Measurement</label>
          <div><select id="f-feature" value={draft.feature} onChange={(e) => edit({ feature: e.target.value })} className={`${INPUT} w-full`}>
            {![...features, ...compared].some((f) => f.id === draft.feature) && <option value={draft.feature}>{draft.feature} (no data yet)</option>}
            {groups.map((g) => <optgroup key={g} label={g}>{[...features, ...compared].filter((f) => f.group === g).map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}</optgroup>)}</select>
            <p className="mt-0.5 break-all font-mono text-xs text-mute">{draft.feature}</p></div>
          <label htmlFor="f-read" className="pt-1 text-mute">Read as</label>
          <div><select id="f-read" value={draft.read} onChange={(e) => edit({ read: e.target.value, ...(e.target.value === 'proximity' ? { near: draft.near ?? 25, far: draft.far ?? 100 } : {}) })} className={INPUT}>{listing.reads.map((r) => <option key={r}>{r}</option>)}</select>
            <p className="mt-0.5 text-xs text-mute">A cell’s number is {READ[draft.read] ?? draft.read}. Levels in experiments are on the same scale.</p>
            {draft.read === 'proximity' && <p className="mt-1.5 flex items-center gap-1.5 text-xs text-mute">near <Num value={draft.near} onChange={(v) => edit({ near: v })} aria-label="Near, km" className="w-16" /> far <Num value={draft.far} onChange={(v) => edit({ far: v })} aria-label="Far, km" className="w-16" /> km</p>}</div>
          <span className="pt-1 text-mute">Better</span>
          <div><Seg label="Which way is better" options={listing.better.map((b) => ({ id: b, name: b }))} value={draft.better} onChange={(b) => edit({ better: b })} /><p className="mt-0.5 text-xs text-mute">{BETTER[draft.better] ?? ''}.</p></div>
          <label htmlFor="f-note" className="pt-1 text-mute">Note</label>
          <textarea id="f-note" rows={2} value={draft.note ?? ''} onChange={(e) => edit({ note: e.target.value })} placeholder="What it stands for, and why this measurement" className={`${INPUT} w-full`} />
        </div>
        <div aria-live="polite" className="mt-2 space-y-1">{error && <p role="alert" className="text-red-300">Not saved: {error}</p>}{wrong.map((w) => <p key={w} className="text-amber-300">{w}</p>)}</div>
        <div className="mt-3 flex items-center gap-2">
          <Btn kind="primary" disabled={wrong.length > 0 || !draft.feature || (!!old && same(clean(plain(old)), clean({ ...draft, isNew: undefined })))} onClick={() => void save()}>Save</Btn>
          <Btn onClick={() => set({ factor: null })}>Cancel</Btn>
          {old && <Btn kind="danger" className="ml-auto" disabled={old.used_by.length > 0} title={old.used_by.length ? `Used by ${old.used_by.join(', ')}: take it out of those experiments first` : undefined} onClick={() => void remove()}><Trash2 size={13} aria-hidden />Delete</Btn>}
        </div>
        {old && old.used_by.length > 0 && <p className="mt-2 text-xs text-mute">Used by {old.used_by.join(', ')}: a change here changes those experiments, and their results are out of date until the next run.</p>}
      </aside>}
    </div>);
}

// ----------------------------------------------------------------------------- measurements

function Measurements({ listing }: { listing: Listing }) {
  const set = useDefine((s) => s.set);
  const make = (feature: string) => set({ tab: 'factors', factor: { id: '', feature, read: 'percentile', better: 'lower', note: '', isNew: true } });
  return (
    <div className="h-full overflow-auto p-4">
      <table className="w-full border-separate border-spacing-0 rounded-lg border border-line bg-panel text-[13px]">
        <thead><tr className="text-left text-xs text-mute [&>th]:border-b [&>th]:border-line [&>th]:px-3 [&>th]:py-2 [&>th]:font-medium"><th>Measurement</th><th>Statistics with data</th>{listing.bodies.map((b) => <th key={b.id}><span className="mr-1.5 inline-block size-2 rounded-full" style={{ background: colorOf(b.id) }} />{b.name}, from</th>)}<th /></tr></thead>
        {[...new Set(listing.measurements.map((m) => m.layer))].map((layer) => (
          <tbody key={layer}>
            <tr><th colSpan={3 + listing.bodies.length} scope="colgroup" className="border-b border-line bg-white/[0.04] px-3 py-1.5 text-left text-[11px] font-medium uppercase tracking-wider text-mute">{layer}</th></tr>
            {listing.measurements.filter((m) => m.layer === layer).map((m) => { const stats = m.statistics.filter((s) => s.bodies.length), unit = stats.find((s) => s.unit)?.unit; return (
              <tr key={m.id} className="align-top [&>td]:border-b [&>td]:border-line [&>td]:px-3 [&>td]:py-1.5">
                <td><span className="font-medium">{m.name}</span>{unit && <span className="text-mute"> ({UNIT[unit] ?? unit})</span>}<div className="font-mono text-xs text-mute">{m.id}</div></td>
                <td className="font-mono text-xs">{stats.length ? stats.map((s) => <span key={s.id} title={s.bodies.length < listing.bodies.length ? `Only ${s.bodies.join(', ')}` : undefined} className="mr-2 inline-block">{s.id}</span>) : <span className="font-sans text-amber-300">No data yet. On the <a href="#data" className="underline">Data</a> page: {m.sources.join(', ')}</span>}</td>
                {listing.bodies.map((b) => <td key={b.id} className="font-mono text-xs text-mute">{m.used[b.id] ?? '–'}</td>)}
                <td className="text-right">{stats.length > 0 && <Btn onClick={() => make(`${m.id}.${(stats.find((s) => s.id === 'mean') ?? stats[0]).id}`)}><Plus size={13} aria-hidden />Factor</Btn>}</td>
              </tr>); })}
          </tbody>))}
      </table>
      <p className="mt-2 text-xs text-mute">A feature is written measurement.statistic, such as terrain.slope.p90. Statistics over time come first: temperature.air.max.p90 is the 90th percentile within the cell of the warmest month’s maximum.</p>
    </div>);
}
