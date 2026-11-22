// The bar across the top: the pages in the order of the work, and the engine: whether the results follow the settings, and running it.
import { useEffect, useRef } from 'react';
import { Check, Circle, LoaderCircle, Play, TriangleAlert, X } from 'lucide-react';
import { outOfDate, stepsNeeded, UPDATE, useEngine, when, type EngineState } from './api';
import { go, PAGES, useStore, type Page } from './store';
import { Btn, Code, INPUT } from './ui';

const NAME: Record<Page, string> = { data: 'Data', experiments: 'Experiments', map: 'Map' };
const STEP: Record<string, string> = { layers: 'measurements from the downloads', filters: 'which cells pass the filters', compare: 'how alike the bodies’ cells are', experiments: 'every experiment’s sites and scores', results: 'everything in one table per body', app: 'the map’s data' };
const DOT = { off: 'bg-mute/50', ok: 'bg-signal', warn: 'bg-amber-400', bad: 'bg-red-400' };

// The engine in a few words, for the bar
function summary(online: boolean | null, state: EngineState | null): { text: string; dot: keyof typeof DOT; busy?: boolean } {
  if (online === null) return { text: 'Looking for the engine…', dot: 'off' };
  if (!online || !state) return { text: 'Engine not running', dot: 'off' };
  const { job, status } = state;
  if (job.running) return { text: job.kind === 'download' ? 'Downloading…' : `Running: ${job.step || 'starting'}`, dot: 'ok', busy: true };
  if (status.error || Object.keys(status.errors ?? {}).length) return { text: 'Settings need fixing', dot: 'bad' };
  if (job.kind === 'run' && job.ok === false && !job.cancelled) return { text: 'Last run failed', dot: 'bad' };
  return outOfDate(status).length ? { text: status.made ? 'Results out of date' : 'No results yet', dot: 'warn' } : { text: 'Results up to date', dot: 'ok' };
}

export default function Nav() {
  const page = useStore((s) => s.page);
  const { online, state, panel, set, run } = useEngine();
  const s = summary(online, state), stale = !!state && !state.job.running && !state.status.error && outOfDate(state.status).length > 0;
  return (
    <header className="relative z-30 flex h-11 shrink-0 items-center gap-1.5 border-b border-line bg-panel px-2 sm:gap-4 sm:px-3">
      <span className="text-[15px] font-semibold max-sm:hidden">Analog</span>
      <nav aria-label="Pages" className="flex h-full">
        {PAGES.map((p, k) => (
          <a key={p} href={`#${p}`} aria-current={page === p ? 'page' : undefined}
            className={`flex items-center gap-1.5 border-b-2 px-2 text-sm focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-signal sm:px-3 ${page === p ? 'border-signal text-white' : 'border-transparent text-mute hover:text-white'}`}>
            <span className={`grid size-4 place-items-center rounded-full font-mono text-[10px] ${page === p ? 'bg-signal text-ink' : 'bg-line text-mute'}`}>{k + 1}</span>{NAME[p]}</a>))}
      </nav>
      <div className="ml-auto flex items-center gap-2">
        {stale && <Btn kind="primary" onClick={() => void run(stepsNeeded(state!))} title={`Run the engine: ${stepsNeeded(state!).join(', ')}`}><Play size={13} aria-hidden /><span className="max-sm:sr-only">Update results</span></Btn>}
        <button type="button" aria-expanded={panel} aria-controls="engine-panel" onClick={() => set({ panel: !panel })}
          className="flex items-center gap-2 rounded-md border border-line px-2.5 py-1 text-[13px] hover:border-mute focus-visible:outline-2 focus-visible:outline-signal">
          {s.busy ? <LoaderCircle size={13} className="animate-spin text-signal" aria-hidden /> : <span className={`size-2 rounded-full ${DOT[s.dot]}`} />}
          <span role="status" className="max-sm:sr-only">{s.text}</span></button>
      </div>
      {panel && <EnginePanel />}
    </header>);
}

function EnginePanel() {
  const { online, state, settings, set, run, post, refresh, loadListing } = useEngine();
  const log = useRef<HTMLPreElement>(null), lines = state?.job.log.length ?? 0;
  useEffect(() => { const k = (e: KeyboardEvent) => e.key === 'Escape' && set({ panel: false }); addEventListener('keydown', k); return () => removeEventListener('keydown', k); }, [set]);
  useEffect(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight; }, [lines]);
  const head = (
    <div className="flex items-center justify-between"><h2 className="text-sm font-semibold">Engine</h2>
      <button onClick={() => set({ panel: false })} aria-label="Close" className="rounded p-1 text-mute hover:text-white"><X size={16} /></button></div>);
  const box = 'absolute right-3 top-12 z-30 flex max-h-[calc(100vh-4rem)] w-[32rem] max-w-[calc(100vw-1.5rem)] flex-col rounded-lg border border-line bg-panel p-4 shadow-xl shadow-black/40';
  if (!online || !state) return (
    <section id="engine-panel" aria-label="Engine" className={box}>{head}
      <p className="mt-2 text-sm text-mute">{online === null ? 'Looking for the engine…' : <>The engine is not running, so the map shows the results as they are. To download data, change experiments or run the engine, open a terminal in <span className="font-mono text-[#d7dde8]">AnalogEngine/</span> and run:</>}</p>
      {online === false && <><div className="mt-2"><Code>python -m analog.engine.serve</Code></div><div className="mt-3"><Btn onClick={() => void refresh()}>Check now</Btn></div></>}
    </section>);
  const { job, status, steps } = state, stale = outOfDate(status), errors = Object.entries(status.errors ?? {});
  const ran = job.kind === 'run', at = job.steps.indexOf(job.step), seconds = job.running ? Math.max(0, Math.round(Date.now() / 1000 - job.started)) : job.seconds;
  const pick = (name: string) => { set({ settings: name, listing: null }); void refresh(); void loadListing(); };
  return (
    <section id="engine-panel" aria-label="Engine" className={box}>{head}
      <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-mute">
        <span>Settings set</span>
        {state.sets.length > 1 ? <select value={settings} disabled={job.running} onChange={(e) => pick(e.target.value)} aria-label="Settings set" className={INPUT}>{state.sets.map((x) => <option key={x}>{x}</option>)}</select> : <span className="font-mono text-[#d7dde8]">{settings}</span>}
        <span>· results made {when(status.made)}</span>
      </div>
      {status.error && <p role="alert" className="mt-2 text-[13px] text-red-300">The settings cannot be read: {status.error}</p>}
      {errors.map(([id, why]) => <p key={id} role="alert" className="mt-2 text-[13px] text-red-300">Experiment <span className="font-mono">{id}</span> cannot be used: {why}. <a href="#experiments" className="underline">Open it</a></p>)}
      {!job.running && !status.error && (stale.length
        ? <p className="mt-2 flex gap-1.5 text-[13px] text-amber-300"><TriangleAlert size={14} className="mt-0.5 shrink-0" aria-hidden /><span>The results are out of date: {stale.join('; ')}.</span></p>
        : <p className="mt-2 flex gap-1.5 text-[13px] text-signal"><Check size={14} className="mt-0.5 shrink-0" aria-hidden /><span>The results follow the settings, and the map shows them.</span></p>)}

      {!job.running && <div className="mt-3 grid grid-cols-[auto_1fr] items-center gap-x-3 gap-y-2 text-xs text-mute">
        <Btn kind={stale.length && status.made ? 'primary' : 'plain'} disabled={!!status.error} onClick={() => void run(UPDATE)}><Play size={13} aria-hidden />Update results</Btn>
        <span>After changing experiments or factors. Runs experiments, results and the map’s data; under a minute.</span>
        <Btn kind={status.made ? 'plain' : 'primary'} disabled={!!status.error} onClick={() => void run(steps)}><Play size={13} aria-hidden />Run everything</Btn>
        <span>After downloading data, or editing filters or comparisons in the settings files. Measurements already made are reused.</span>
      </div>}

      {(job.running || ran) && <div className="mt-3 border-t border-line pt-3">
        <div className="flex items-center justify-between gap-2 text-[13px]">
          <p role="status" className={job.running ? '' : job.ok ? 'text-signal' : job.cancelled ? 'text-mute' : 'text-red-300'}>
            {job.kind === 'download' ? (job.running ? 'Downloading datasets: see the Data page.' : 'The last job was a download: see the Data page.') : `${job.running ? 'Running' : 'Last run'}, settings ${job.settings}: ${job.running ? `${seconds} s` : job.ok ? `finished in ${seconds} s.${job.steps.includes('app') ? ' The map shows its results.' : ''}` : job.cancelled ? 'cancelled. Finished steps keep their results.' : `failed at ${job.step || 'the start'}.`}`}</p>
          {job.running ? <Btn onClick={() => void post('cancel')}>Cancel</Btn> : ran && job.ok && job.steps.includes('app') && <Btn onClick={() => { set({ panel: false }); go('map'); }}>Open the map</Btn>}
        </div>
        {ran && <ol className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs">
          {job.steps.map((x, k) => { const done = job.running ? k < at : job.ok || k < at, now = job.running && k === at, failed = !job.running && !job.ok && k === at; return (
            <li key={x} title={STEP[x]} className={`flex items-center gap-1 ${done ? 'text-signal' : now ? 'text-white' : failed ? 'text-red-300' : 'text-mute'}`}>
              {done ? <Check size={12} aria-hidden /> : now ? <LoaderCircle size={12} className="animate-spin" aria-hidden /> : failed ? <X size={12} aria-hidden /> : <Circle size={8} aria-hidden />}{x}</li>); })}
        </ol>}
        {ran && !job.running && job.ok === false && !job.cancelled && <p role="alert" className="mt-2 text-[13px] text-red-300">{job.log[job.log.length - 1]}</p>}
        {ran && <pre ref={log} tabIndex={0} aria-label="What the engine printed" className="mt-2 max-h-64 min-h-16 overflow-auto rounded bg-ink p-2 font-mono text-[11px] leading-4 text-mute">{job.log.join('\n') || 'Starting…'}</pre>}
      </div>}
    </section>);
}
