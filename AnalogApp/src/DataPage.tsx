// Data: pick datasets and download them (analog.download, through the engine's server), then run the engine on them.
import { useEffect, useMemo, useRef, useState } from 'react';
import { Download, Play } from 'lucide-react';
import { useEngine, type Dataset } from './api';
import { colorOf } from './data';
import { Btn, Code, EngineOff, Seg, Tag } from './ui';

const size = (mb: number) => (mb >= 1e6 ? `${(mb / 1e6).toFixed(1)} TB` : mb >= 1000 ? `${(mb / 1000).toFixed(1)} GB` : mb >= 1 ? `${Math.round(mb)} MB` : '< 1 MB');
const full = (d: Dataset) => d.have >= d.count;
const left = (d: Dataset) => d.mb * Math.max(0, 1 - d.have / d.count);
const TONE = { ok: 'text-signal', warn: 'text-amber-300', bad: 'text-red-300', mute: 'text-mute', now: 'text-white' };

function statusOf(d: Dataset, s: string, fraction: number | null): [string, keyof typeof TONE] {
  if (s === 'running') return [fraction != null ? `Downloading ${Math.floor(100 * fraction)}%` : 'Downloading', 'now'];
  if (s === 'queued') return ['Waiting', 'mute'];
  if (full(d)) return ['✓ Downloaded', 'ok'];
  if (s.startsWith('error')) return ['Failed', 'bad'];
  if (d.have) return [`Partly downloaded (${d.count >= 100 ? `${Math.floor((100 * d.have) / d.count)}%` : `${d.have} of ${d.count} files`})`, 'warn'];
  return [s === 'cancelled' ? 'Cancelled' : d.measured ? 'Not here; measurements kept' : 'Not downloaded', 'mute'];
}

export default function DataPage() {
  const { online, state, datasets, loadDatasets, post, run } = useEngine();
  const [selected, setSelected] = useState<Set<string> | null>(null); // null until the list is here: then the recommended set
  const [only, setOnly] = useState('All');
  const [notice, setNotice] = useState('');
  const [dismissed, setDismissed] = useState(false); // the last download's outcome is hidden once the selection changes
  const started = useRef<[number, number] | null>(null);
  const job = state?.job, downloading = !!job?.running && job.kind === 'download', busy = !!job?.running;
  useEffect(() => { if (online) void loadDatasets(); }, [online, loadDatasets]);
  useEffect(() => { if (!downloading) { started.current = null; return; } const t = setInterval(() => void loadDatasets(), 2000); return () => clearInterval(t); }, [downloading, loadDatasets]);
  const recommended = useMemo(() => new Set((datasets ?? []).filter((d) => d.recommended && !full(d) && !d.measured).map((d) => d.id)), [datasets]);
  if (!online || !state) return <EngineOff what="Downloading data" />;
  if (!datasets) return <p className="p-6 text-sm text-mute">Loading the datasets…</p>;

  const chosen = selected ?? recommended, status = job?.kind === 'download' ? job.status : {};
  const shown = (d: Dataset) => only === 'All' || d.body === only;
  const picked = datasets.filter((d) => chosen.has(d.id) && !full(d)), choosable = datasets.filter((d) => shown(d) && !full(d)), n = choosable.filter((d) => chosen.has(d.id)).length;
  const change = (next: Set<string>) => { setSelected(next); setDismissed(true); setNotice(''); };
  const toggle = (id: string) => { const next = new Set(chosen); if (!next.delete(id)) next.add(id); change(next); };
  const download = async (ids: string[]) => {
    const mb = datasets.filter((d) => ids.includes(d.id)).reduce((t, d) => t + left(d), 0);
    if (mb > 100000 && !confirm(`This is about ${size(mb)} to download. Start anyway?`)) return;
    setDismissed(false); setNotice(await post('download', { ids }));
  };

  // the bar above the table: progress while downloading, otherwise the outcome of the last download and the selection
  const ran = Object.keys(status), failed = ran.filter((id) => status[id].startsWith('error')), count = (s: string) => ran.filter((id) => status[id] === s).length;
  let progress = 0, detail = '', message: [string, keyof typeof TONE] | null = null;
  if (downloading) {
    const ds = ran.map((id) => datasets.find((d) => d.id === id)!).filter(Boolean), st = (d: Dataset) => status[d.id];
    const weight = (d: Dataset) => ((full(d) && st(d) === 'queued') || /^(already|error|cancelled)/.test(st(d)) ? 0 : d.mb); // skipped and failed datasets are no work
    const now = ds.find((d) => st(d) === 'running'), total = ds.reduce((t, d) => t + weight(d), 0);
    const done = ds.filter((d) => !['queued', 'running'].includes(st(d))).reduce((t, d) => t + weight(d), 0) + (now ? weight(now) * (job!.fraction ?? 0) : 0);
    if (!started.current || done < started.current[1]) started.current = [Date.now(), done];
    const secs = (Date.now() - started.current[0]) / 1000, rate = (done - started.current[1]) / secs, min = Math.ceil((((total - done) / rate) * 1.2) / 60); // padded, as estimates tend to run long
    const eta = secs < 15 || rate <= 0 ? '' : min <= 1 ? 'about a minute left' : min < 90 ? `about ${min} minutes left` : min < 2880 ? `about ${Math.round(min / 60)} hours left` : `about ${Math.round(min / 1440)} days left`;
    progress = total ? done / total : 0;
    message = [now ? `Downloading ${ds.indexOf(now) + 1} of ${ds.length}: ${now.name}` : 'Starting…', 'now'];
    detail = [job!.detail, total && `${Math.floor(100 * progress)}% of about ${size(total)}`, eta, 'keep the engine’s terminal open'].filter(Boolean).join(' · ');
  } else if (notice) message = [`Could not start: ${notice}.`, 'bad'];
  else if (ran.length && !dismissed) {
    if (failed.length) message = [`Finished with problems: ${count('done')} downloaded, ${failed.length} failed. The failed rows say why.`, 'bad'];
    else if (count('cancelled')) message = ['Download cancelled. Finished files are kept; the file that was in progress starts over next time.', 'mute'];
    else message = [`Download complete: ${count('done')} downloaded${count('already on disk') ? `, ${count('already on disk')} were already here` : ''}. Next, run the engine to put the new data on the map.`, 'ok'];
  }
  const finished = !downloading && !notice && ran.length > 0 && !dismissed, hiddenPicked = picked.filter((d) => !shown(d)).length;
  const groups = [...new Set(datasets.map((d) => d.group))], bodies = ['All', ...new Set(datasets.map((d) => d.body))];

  return (
    <div className="absolute inset-0 overflow-auto">
      <div className="mx-auto max-w-[1280px] px-4 pb-8 pt-4">
        <h1 className="text-lg font-semibold">Data</h1>
        <p className="mt-0.5 max-w-[90ch] text-sm text-mute">The public datasets behind the measurements. Download what you need, then run the engine: it turns the downloads into measurements per cell, and those into the results on the map.</p>
        <div className="mt-3 grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_18rem]">
          <div>
            <div className="sticky top-0 z-10 bg-[#070a10] py-2">
              {message && <p className="mb-2 flex flex-wrap items-center gap-2 text-sm font-medium"><span role="status" className={TONE[message[1]]}>{message[0]}</span>
                {finished && failed.length > 0 && <Btn onClick={() => void download(failed)}>Retry failed</Btn>}
                {finished && count('done') > 0 && <Btn kind="primary" disabled={busy} onClick={() => void run(state.steps)}><Play size={13} aria-hidden />Run the engine</Btn>}</p>}
              {downloading ? (
                <div className="flex items-center gap-3">
                  <div className="min-w-56 flex-1"><progress max={1} value={progress} className="block h-1.5 w-full accent-[#5eead4]" /><span className="text-xs text-mute">{detail}</span></div>
                  <Btn onClick={() => void post('cancel')}>Cancel</Btn>
                </div>) : (
                <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-[13px]">
                  <span className="text-mute">Show</span><Seg label="Show datasets for" options={bodies.map((b) => ({ id: b, name: b }))} value={only} onChange={setOnly} />
                  <Btn onClick={() => change(new Set(recommended))}>Select recommended</Btn>
                  <span className="ml-auto text-mute">{!picked.length ? 'Nothing selected' : `${picked.length} selected · ${size(picked.reduce((t, d) => t + left(d), 0)).replace(/^(?!<)/, 'about ')}${hiddenPicked ? ` (${hiddenPicked} hidden by the filter)` : ''}`}</span>
                  <Btn kind="primary" disabled={!picked.length || busy} title={busy ? 'The engine is busy' : undefined} onClick={() => void download(picked.map((d) => d.id))}><Download size={13} aria-hidden />Download</Btn>
                </div>)}
            </div>
            <table className="w-full border-separate border-spacing-0 overflow-clip rounded-lg border border-line bg-panel text-sm">
              <thead><tr className="text-left text-xs text-mute [&>th]:border-b [&>th]:border-line [&>th]:px-3 [&>th]:py-2 [&>th]:font-medium">
                <th className="w-9 !pr-0"><input type="checkbox" aria-label="Select all shown datasets" disabled={downloading || !choosable.length} checked={n > 0 && n === choosable.length} ref={(el) => { if (el) el.indeterminate = n > 0 && n < choosable.length; }}
                  onChange={(e) => { const next = new Set(chosen); choosable.forEach((d) => (e.target.checked ? next.add(d.id) : next.delete(d.id))); change(next); }} className="size-4 accent-[#5eead4]" /></th>
                <th>Dataset</th><th className="w-16 max-sm:hidden">Body</th><th className="w-20 text-right">Size</th><th className="w-28 sm:w-40">Status</th></tr></thead>
              {groups.map((g) => { const ds = datasets.filter((d) => d.group === g && shown(d)); return !ds.length ? null : (
                <tbody key={g}>
                  <tr><th colSpan={5} scope="colgroup" className="border-b border-line bg-white/[0.04] px-3 py-1.5 text-left text-[11px] font-medium uppercase tracking-wider text-mute">{g}</th></tr>
                  {ds.map((d) => { const s = status[d.id] ?? '', on = chosen.has(d.id) && !full(d), [text, tone] = statusOf(d, s, job?.fraction ?? null), pick = !full(d) && !downloading; return [
                    <tr key={d.id} onClick={(e) => { if (pick && !(e.target as HTMLElement).closest('a, input, label') && !getSelection()?.toString()) toggle(d.id); }}
                      className={`align-top [&>td]:border-b [&>td]:border-line [&>td]:px-3 [&>td]:py-2 ${pick ? 'cursor-pointer hover:bg-white/[0.03]' : ''} ${on ? 'bg-signal/[0.07]' : ''}`}>
                      <td className="!pr-0">{!full(d) && <input type="checkbox" id={`cb-${d.id}`} checked={on} disabled={downloading} onChange={() => toggle(d.id)} aria-describedby={`sub-${d.id} st-${d.id}`} className="mt-0.5 size-4 accent-[#5eead4]" />}</td>
                      <td><label htmlFor={full(d) ? undefined : `cb-${d.id}`} className="mr-1.5 cursor-[inherit] font-medium">{d.name}</label>{d.recommended && <Tag>Recommended</Tag>} {d.login && <Tag>NASA account</Tag>}
                        <div id={`sub-${d.id}`} className="text-[12.5px] text-mute"><span className="sm:hidden">{d.body} · </span>{d.about} · <a href={d.page} target="_blank" rel="noopener" className="underline underline-offset-2 hover:text-white">{d.source}<span className="sr-only"> (opens in new tab)</span></a></div></td>
                      <td className="text-[13px] font-medium max-sm:hidden" style={{ color: colorOf(d.body.toLowerCase()) }}>{d.body}</td>
                      <td className="whitespace-nowrap text-right tabular-nums">{size(d.mb)}</td>
                      <td id={`st-${d.id}`} title={d.measured && !full(d) ? 'The files are not on this computer, but the measurements made from them are kept and used. Download it only to make them again.' : undefined} className={`text-[13px] ${TONE[tone]}`}>{text}</td>
                    </tr>,
                    s.startsWith('error') && <tr key={`${d.id}-why`}><td className="border-b border-line" /><td colSpan={4} className="border-b border-line px-3 pb-2 text-[12.5px] text-red-300"><b>Download failed.</b> {d.login ? 'This dataset needs a working NASA Earthdata login.' : 'Try again; if it keeps failing, the source site may be down.'} <span className="text-mute">Error: {s.slice(7)}</span></td></tr>]; })}
                </tbody>); })}
            </table>
          </div>
          <aside aria-labelledby="help-title" className="rounded-lg border border-line bg-panel p-4 text-[13px] text-mute lg:sticky lg:top-2 [&_h3]:mb-1 [&_h3]:mt-4 [&_h3]:font-medium [&_h3]:text-[#d7dde8]">
            <h2 id="help-title" className="mb-2 text-sm font-semibold text-[#d7dde8]">How it works</h2>
            <ol className="list-decimal space-y-1.5 pl-4">
              <li>Pick datasets. What the engine uses today is marked Recommended, and selected to start with unless its measurements are already kept from an earlier download.</li>
              <li>Press Download. Files go to <span className="break-all font-mono text-xs text-[#d7dde8]">{state.raw_dir}</span>, one folder per dataset. Anything already there is skipped.</li>
              <li>Keep the terminal that runs the engine open until it finishes. This page can be closed and opened again meanwhile.</li>
              <li>Press Run the engine when the download is done (or Run everything under the engine’s status, top right). New data then shows up as measurements under Experiments, and on the map.</li>
            </ol>
            <h3>NASA account</h3>
            <p>Datasets marked <Tag>NASA account</Tag> need a free <a href="https://urs.earthdata.nasa.gov/users/new" target="_blank" rel="noopener" className="underline underline-offset-2 hover:text-white">NASA Earthdata account<span className="sr-only"> (opens in new tab)</span></a>. To get them, set <span className="font-mono text-xs">EARTHDATA_USERNAME</span> and <span className="font-mono text-xs">EARTHDATA_PASSWORD</span> in the terminal before starting the engine. Everything else downloads without one.</p>
            <h3>If something goes wrong</h3>
            <p>A failed dataset says why in its row, and Retry failed downloads only those again. After a cancelled or interrupted download, start it again: finished files are kept and only the unfinished file starts over.</p>
            <h3>From a terminal</h3>
            <p className="mb-1">The same downloads, in AnalogEngine/:</p><Code>python -m analog.download.downloads --recommended</Code>
          </aside>
        </div>
      </div>
    </div>);
}
