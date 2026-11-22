import { allBits, type Body } from './data';
export interface Result { n: number; idx: Uint32Array; label: Uint8Array; q: Float32Array; match: Uint8Array; top: number[]; everything: boolean } // everything: every cell passes and no experiment is chosen
// Cells of one body that pass its applied filters and sliders and are sites of every chosen experiment, with the combined label and the lowest quality.
export function computeFilter(b: Body, targets: string[], experiments: string[], filtersOn: string[], sliders: Record<string, [number, number]>, bounds: Record<string, [number, number]>): Result {
  const all = allBits(b), size = b.nrows * b.ncols;
  // label -> passes? (no target that applies to this body = any site; several = match any)
  let mask = 0, both = false;
  for (const t of targets) { if (t === 'both') both = true; else if (b.others.includes(t)) mask |= 1 << b.others.indexOf(t); }
  const ok = (l: number) => l !== 0 && ((!mask && !both) || (l & mask) !== 0 || (both && l === all));
  const pass = filtersOn.map((id) => b.columns[`filters_pass_${id}`]).filter(Boolean);
  const ranges = Object.entries(sliders).filter(([k, r]) => b.columns[k] && bounds[k] && (r[0] > bounds[k][0] || r[1] < bounds[k][1])).map(([k, r]) => [b.columns[k], r] as const); // a slider at its full range filters nothing
  const A = experiments.map((a) => [b.columns[`experiment_${a}_label`], b.columns[`experiment_${a}_quality`]] as const);
  const idx = new Uint32Array(size), label = new Uint8Array(size), q = new Float32Array(size), match = new Uint8Array(size);
  const top: number[] = [], topQ: number[] = [];
  let n = 0;
  cells: for (let i = 0; i < size; i++) {
    for (const p of pass) if (p[i] === 0) continue cells;
    for (const [col, r] of ranges) { const v = col[i]; if (v == null || v < r[0] || v > r[1]) continue cells; }
    let and = all, or = 0, mq = A.length ? 1 : 0.5;
    for (const [lab, qual] of A) {
      const l = lab?.[i] ?? 0;
      if (!ok(l)) continue cells;
      and &= l; or |= l;
      const v = qual?.[i] ?? 0; if (v < mq) mq = v;
    }
    idx[n] = i; label[n] = A.length ? and || or : 0; q[n] = mq; match[i] = 1; n++;
    if (A.length && (top.length < 10 || mq > topQ[topQ.length - 1])) {
      let p = topQ.length;
      while (p > 0 && topQ[p - 1] < mq) p--;
      top.splice(p, 0, i); topQ.splice(p, 0, mq);
      if (top.length > 10) { top.pop(); topQ.pop(); }
    }
  }
  return { n, idx, label, q, match, top, everything: n === size && !A.length };
}
