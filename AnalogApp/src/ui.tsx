// Small parts shared by the pages: buttons, inputs, tags, and the message shown where the engine is needed but not running.
import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { useEngine } from './api';

const KIND = { plain: 'border-line text-[#d7dde8] hover:border-mute', primary: 'border-signal bg-signal font-medium text-ink hover:brightness-110', danger: 'border-line text-red-300 hover:border-red-400', quiet: 'border-transparent text-mute hover:text-white' };
export function Btn({ kind = 'plain', className = '', ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { kind?: keyof typeof KIND }) {
  return <button type="button" {...p} className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-md border px-2.5 py-1 text-[13px] focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-signal disabled:cursor-default disabled:opacity-40 disabled:hover:brightness-100 ${KIND[kind]} ${className}`} />;
}
export const INPUT = 'rounded border border-line bg-ink px-1.5 py-1 text-[13px] text-[#d7dde8] placeholder:text-mute/60 focus-visible:outline-2 focus-visible:outline-signal disabled:opacity-50';
// A number that may be left empty (undefined)
export function Num({ value, onChange, className = 'w-20', ...p }: { value: number | undefined; onChange: (v: number | undefined) => void; className?: string; step?: number | 'any'; min?: number; max?: number; 'aria-label'?: string; placeholder?: string; disabled?: boolean }) {
  return <input type="number" step="any" {...p} value={value ?? ''} onChange={(e) => onChange(e.target.value === '' || Number.isNaN(+e.target.value) ? undefined : +e.target.value)} className={`${INPUT} font-mono ${className}`} />;
}
// Choices that can each be on or off
export function Chips({ options, value, onChange, label }: { options: { id: string; name?: string; title?: string; color?: string }[]; value: string[]; onChange: (v: string[]) => void; label: string }) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-1.5">
      {options.map((o) => { const on = value.includes(o.id); return (
        <button key={o.id} type="button" aria-pressed={on} title={o.title} onClick={() => onChange(on ? value.filter((x) => x !== o.id) : [...value, o.id])}
          className={`flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-[13px] focus-visible:outline-2 focus-visible:outline-signal ${on ? 'border-signal bg-signal/15 text-white' : 'border-line text-mute hover:text-white'}`}>
          {o.color && <span className="size-2 rounded-full" style={{ background: o.color }} />}{o.name ?? o.id}</button>); })}
    </div>);
}
export function Seg<T extends string>({ options, value, onChange, label }: { options: { id: T; name: ReactNode }[]; value: T; onChange: (v: T) => void; label: string }) {
  return (
    <div role="group" aria-label={label} className="inline-flex overflow-hidden rounded-md border border-line">
      {options.map((o) => <button key={o.id} type="button" aria-pressed={value === o.id} onClick={() => onChange(o.id)}
        className={`border-r border-line px-2.5 py-1 text-[13px] last:border-r-0 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-signal ${value === o.id ? 'bg-white/10 text-white' : 'text-mute hover:text-white'}`}>{o.name}</button>)}
    </div>);
}
const TAG = { mute: 'border-line text-mute', warn: 'border-amber-400/40 bg-amber-400/10 text-amber-300', ok: 'border-signal/40 bg-signal/10 text-signal', bad: 'border-red-400/40 bg-red-400/10 text-red-300' };
export const Tag = ({ kind = 'mute', children, title }: { kind?: keyof typeof TAG; children: ReactNode; title?: string }) => <span title={title} className={`inline-block whitespace-nowrap rounded-full border px-1.5 text-[11px] leading-4 ${TAG[kind]}`}>{children}</span>;
export const Code = ({ children }: { children: ReactNode }) => <code className="block rounded bg-ink px-2 py-1 font-mono text-xs text-[#d7dde8]">{children}</code>;

// Shown in place of a page that needs the engine's server
export function EngineOff({ what }: { what: string }) {
  const { online, refresh } = useEngine();
  if (online === null) return <p className="p-6 text-sm text-mute">Looking for the engine…</p>;
  return (
    <div className="mx-auto mt-10 max-w-xl rounded-lg border border-line bg-panel p-5 text-sm">
      <h2 className="text-base font-semibold">The engine is not running</h2>
      <p className="mt-1.5 text-mute">{what} is done by the engine on this computer. The map works without it. To start it, open a terminal in <span className="font-mono text-[#d7dde8]">AnalogEngine/</span> and run:</p>
      <div className="mt-2"><Code>python -m analog.engine.serve</Code></div>
      <p className="mt-2 text-mute">Leave that terminal open. This page notices by itself when the engine is there.</p>
      <div className="mt-3"><Btn onClick={() => void refresh()}>Check now</Btn></div>
    </div>);
}
