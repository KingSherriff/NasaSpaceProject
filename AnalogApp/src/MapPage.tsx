// Map: the engine's results, every body on its own grid. Loads the app's data again whenever an engine run has written it.
import { useEffect, useMemo, useState } from 'react';
import { Globe, Map as MapIcon, Play } from 'lucide-react';
import { useEngine } from './api';
import { colorOf, loadData, type Data } from './data';
import { computeFilter } from './filter';
import { go, useStore } from './store';
import BodyMap from './BodyMap';
import Sidebar from './Sidebar';
import { AboutModal, DetailCard, Legend } from './Panels';
import { Btn } from './ui';

const GROUP = 'flex overflow-hidden rounded-md border border-line bg-panel/90 backdrop-blur';
const btn = (on: boolean) => `flex items-center gap-1.5 border-r border-line px-3 py-1.5 text-sm last:border-r-0 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-signal ${on ? 'bg-white/10 text-white' : 'text-mute hover:text-white'}`;

export default function MapPage({ shown }: { shown: boolean }) {
  const [data, setData] = useState<Data | null>(null);
  const [loads, setLoads] = useState(0); // the maps are built for one set of data, so each load makes them anew
  const [err, setErr] = useState('');
  const [visited, setVisited] = useState<string[]>([]);
  const { targets, experiments, filtersOn, sliders, bounds, init, view, projection, set: setState } = useStore();
  const { version, online, state, run } = useEngine();
  useEffect(() => { loadData(`${import.meta.env.BASE_URL}data/`).then((d) => { init(d); setData(d); setLoads((n) => n + 1); setErr(''); }).catch((e) => setErr(String(e.message ?? e))); }, [init, version]);
  useEffect(() => { if (!visited.includes(view)) setVisited([...visited, view]); }, [view, visited]);
  const b = data?.bodies[view];
  const res = useMemo(() => (b ? computeFilter(b, targets, experiments, filtersOn[b.id] ?? [], sliders[b.id] ?? {}, bounds[b.id] ?? {}) : null), [b, targets, experiments, filtersOn, sliders, bounds]);
  if (!data && err) return ( // nothing has been made yet: say what makes it
    <div className="mx-auto mt-10 max-w-xl rounded-lg border border-line bg-panel p-5 text-sm">
      <h2 className="text-base font-semibold">No results to show yet</h2>
      <p className="mt-1.5 text-mute">The map shows what the engine makes from the data. It takes two steps:</p>
      <ol className="mt-2 list-decimal space-y-1 pl-5 text-mute">
        <li>Download datasets on the <a href="#data" className="text-[#d7dde8] underline">Data</a> page.</li>
        <li>Run the engine. The map appears here when it is done.</li>
      </ol>
      <div className="mt-3 flex gap-2"><Btn onClick={() => go('data')}>Go to Data</Btn>{online && state && <Btn kind="primary" disabled={state.job.running} onClick={() => void run(state.steps)}><Play size={13} aria-hidden />Run the engine</Btn>}</div>
      <p className="mt-3 font-mono text-xs text-mute/70">{err}</p>
    </div>);
  if (!data || !b || !res) return <div className="grid h-full place-items-center font-mono text-sm text-mute">Loading cells…</div>;
  return (<>
    {/* every body visited stays mounted (just hidden), so it keeps its position and pins while another is shown */}
    {visited.filter((id) => data.bodies[id]).map((id) => <BodyMap key={`${id} ${loads}`} data={data} body={id} res={id === view ? res : null} hidden={id !== view || !shown} />)}
    <Sidebar data={data} res={res} />
    <div className="absolute left-1/2 top-3 z-20 flex -translate-x-1/2 gap-2 md:left-[calc(50%+10rem)]">
      <div role="group" aria-label="Choose a body" className={GROUP}>
        {data.index.bodies.map((x) => (
          <button key={x.id} aria-pressed={view === x.id} onClick={() => setState({ view: x.id, hovered: null })} className={btn(view === x.id)}>
            <span className="size-2 rounded-full" style={{ background: colorOf(x.id) }} />{x.name}</button>))}
      </div>
      <div role="group" aria-label="Map projection" className={GROUP}>
        {([['globe', 'Globe', Globe], ['flat', 'Flat', MapIcon]] as const).map(([p, name, Icon]) => (
          <button key={p} aria-pressed={projection === p} onClick={() => setState({ projection: p })} className={btn(projection === p)}>
            <Icon size={14} aria-hidden />{name}</button>))}
      </div>
    </div>
    <Legend data={data} res={res} />
    <DetailCard data={data} />
    <AboutModal data={data} />
  </>);
}
