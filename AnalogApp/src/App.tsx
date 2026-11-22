import { Component, useEffect, type ReactNode } from 'react';
import { useEngine } from './api';
import { pageOf, useStore } from './store';
import Nav from './Nav';
import DataPage from './DataPage';
import ExperimentsPage from './ExperimentsPage';
import MapPage from './MapPage';

// A page that fails says so and offers a way on, instead of leaving the screen empty.
class Safe extends Component<{ children: ReactNode }, { error: string }> {
  state = { error: '' };
  static getDerivedStateFromError(e: unknown) { return { error: String((e as Error)?.message ?? e) }; }
  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div role="alert" className="relative z-10 mx-auto mt-10 max-w-xl rounded-lg border border-line bg-panel p-5 text-sm">
        <h2 className="text-base font-semibold">This page ran into a problem</h2>
        <p className="mt-1.5 text-mute">Nothing on disk was changed by it. Reloading usually helps; unsaved changes on this page are lost.</p>
        <p className="mt-2 font-mono text-xs text-red-300">{this.state.error}</p>
        <button onClick={() => location.reload()} className="mt-3 rounded-md border border-line px-2.5 py-1 text-[13px] hover:border-mute">Reload</button>
      </div>);
  }
}

// Three pages in the order of the work: Data (download), Experiments (define), Map (look). The map stays mounted while another page is
// shown, so it keeps its position and selection; the engine is asked how it is doing every few seconds, every second while it works.
export default function App() {
  const page = useStore((s) => s.page), setPage = useStore((s) => s.set);
  const refresh = useEngine((e) => e.refresh), running = useEngine((e) => !!e.state?.job.running);
  useEffect(() => { const sync = () => setPage({ page: pageOf(location.hash) ?? 'map' }); addEventListener('hashchange', sync); return () => removeEventListener('hashchange', sync); }, [setPage]);
  useEffect(() => {
    void refresh();
    const t = setInterval(() => { if (!document.hidden) void refresh(); }, running ? 1000 : 5000);
    return () => clearInterval(t);
  }, [refresh, running]);
  return (
    <div className="flex h-full flex-col">
      <Nav />
      <main className="relative min-h-0 flex-1 overflow-hidden">
        <div className={`absolute inset-0 overflow-hidden ${page === 'map' ? '' : 'invisible'}`} aria-hidden={page !== 'map'}><Safe><MapPage shown={page === 'map'} /></Safe></div>
        {page === 'data' && <Safe><DataPage /></Safe>}
        {page === 'experiments' && <Safe><ExperimentsPage /></Safe>}
      </main>
    </div>);
}
