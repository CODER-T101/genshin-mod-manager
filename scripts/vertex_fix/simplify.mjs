// Helper for fix_vertex_limit.py:  node simplify.mjs <work folder>
// Finds the smallest loss that makes the model fit, then measures how far every original point really moved.
import { MeshoptSimplifier as S } from './meshopt_simplifier.mjs';
import fs from 'fs';
await S.ready;
const D = process.argv[2] + '/', job = JSON.parse(fs.readFileSync(D + 'job.json'));
const load = (f, T) => { const b = fs.readFileSync(D + f); return new T(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); };
for (const s of job.shapes) { s.p = load(s.i + '.pos', Float32Array); s.a = load(s.i + '.att', Float32Array); s.draws = s.draws.map((_, k) => load(`${s.i}_${k}.idx`, Uint32Array)); }

function run(E, useKept) {
  for (const s of job.shapes) {
    s.out = s.draws.map(x => (E === 0 || (s.keep && !useKept)) ? x
      : S.simplifyWithAttributes(x, s.p, 3, s.a, 8, [.01, .01, .01, .05, .05, .02, .02, .02], null, 0, E,
                                 s.draws.length > 1 ? ['ErrorAbsolute', 'LockBorder'] : ['ErrorAbsolute'])[0]);
    const v = new Set(); for (const o of s.out) for (const i of o) v.add(i);
    s.v = v.size;
  }
  return job.regions.reduce((t, r) => t + Math.max(...r.map(i => job.shapes[i].v)), 0);
}
function pointTri(q, a, b, c) {
  const sub = (x, y) => [x[0]-y[0], x[1]-y[1], x[2]-y[2]], dot = (x, y) => x[0]*y[0]+x[1]*y[1]+x[2]*y[2];
  const ab = sub(b,a), ac = sub(c,a), ap = sub(q,a), d1 = dot(ab,ap), d2 = dot(ac,ap);
  const at = (o, u, s, v, t) => Math.hypot(q[0]-o[0]-u[0]*s-v[0]*t, q[1]-o[1]-u[1]*s-v[1]*t, q[2]-o[2]-u[2]*s-v[2]*t);
  if (d1 <= 0 && d2 <= 0) return at(a,ab,0,ac,0);
  const bp = sub(q,b), d3 = dot(ab,bp), d4 = dot(ac,bp); if (d3 >= 0 && d4 <= d3) return at(b,ab,0,ac,0);
  const vc = d1*d4-d3*d2; if (vc <= 0 && d1 >= 0 && d3 <= 0) return at(a,ab,d1/(d1-d3||1),ac,0);
  const cp = sub(q,c), d5 = dot(ab,cp), d6 = dot(ac,cp); if (d6 >= 0 && d5 <= d6) return at(c,ab,0,ac,0);
  const vb = d5*d2-d1*d6; if (vb <= 0 && d2 >= 0 && d6 <= 0) return at(a,ab,0,ac,d2/(d2-d6||1));
  const va = d3*d6-d5*d4; if (va <= 0 && d4-d3 >= 0 && d5-d6 >= 0) { const w=(d4-d3)/((d4-d3)+(d5-d6)||1); return at(b,sub(c,b),w,ac,0); }
  const n = va+vb+vc || 1; return at(a,ab,vb/n,ac,vc/n);
}
// Largest movement in this shape, looking no further than `limit` (Infinity = further than that)
function measure(s, limit) {
  let worst = 0; const h = Math.max(limit, 0.004), key = (x,y,z) => (x*73856093 ^ y*19349663 ^ z*83492791);
  const P = i => [s.p[i*3], s.p[i*3+1], s.p[i*3+2]], c = v => Math.floor(v / h);
  for (let k = 0; k < s.draws.length; k++) {
    if (s.out[k] === s.draws[k]) continue;
    const o = s.out[k], grid = new Map();
    for (let t = 0; t < o.length; t += 3) {
      const T = [P(o[t]), P(o[t+1]), P(o[t+2])], lo = [0,1,2].map(i => c(Math.min(T[0][i],T[1][i],T[2][i]) - limit)), hi = [0,1,2].map(i => c(Math.max(T[0][i],T[1][i],T[2][i]) + limit));
      for (let x = lo[0]; x <= hi[0]; x++) for (let y = lo[1]; y <= hi[1]; y++) for (let z = lo[2]; z <= hi[2]; z++) { const g = key(x,y,z); let l = grid.get(g); if (!l) grid.set(g, l = []); l.push(T); }
    }
    const test = q => { let d = Infinity; for (const T of grid.get(key(c(q[0]),c(q[1]),c(q[2]))) || []) { const e = pointTri(q, T[0], T[1], T[2]); if (e < d) d = e; } if (d > limit) d = Infinity; if (d > worst) worst = d; };
    const x = s.draws[k], seen = new Set();
    for (let t = 0; t < x.length; t += 3) {
      const a = P(x[t]), b = P(x[t+1]), d = P(x[t+2]);
      for (const i of [x[t],x[t+1],x[t+2]]) if (!seen.has(i)) { seen.add(i); test(P(i)); }
      test([0,1,2].map(i => (a[i]+b[i]+d[i]) / 3)); if (worst === Infinity) return worst;
    }
  }
  return worst;
}
let total = run(0, false), used = 'none', E = 0;
for (const all of [false, true]) {
  if (total <= job.limit) break;
  if (all && !job.shapes.some(s => s.keep)) break;
  let lo = 0, hi = job.maxMove; if (run(hi, all) > job.limit) { total = run(hi, all); continue; }
  for (let i = 0; i < 13; i++) { const m = (lo + hi) / 2; if (run(m, all) <= job.limit) hi = m; else lo = m; }
  total = run(hi, all); used = all ? 'all' : 'toggles'; E = hi;
}
const fits = total <= job.limit; let worst = 0;
if (fits) for (const s of job.shapes) { s.moved = measure(s, job.maxMove); worst = Math.max(worst, s.moved); s.out.forEach((o, k) => fs.writeFileSync(`${D}${s.i}_${k}.new`, new Uint8Array(o.buffer, o.byteOffset, o.byteLength))); }
fs.writeFileSync(D + 'result.json', JSON.stringify({ fits, total, used, worst: worst === Infinity ? null : worst }));
