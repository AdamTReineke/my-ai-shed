/**
 * Writes docs/14-shelves.html: the printable build plan for the 2 floor + 2 + 1 shelves.
 * Drawings, cut list and screw counts all come from tools/shelf-layout.js and the stud positions
 * in tools/fea/geometry.json, so rerun this after changing the shelves.
 *
 *   node tools/shelf-plan.js
 */
const fs = require('fs'), path = require('path');
const S = require('./shelf-layout');
const { studs } = require('./fea/geometry.json');
const m = S.build({ option: '2+2+1' });
const T = 1.5, D = 3.5, X = S.ROOM.x, Y = S.ROOM.y;

// ---------- sizes, rounded down to 1/8" so nothing grows past the 85" limit
const nom = v => Math.floor(v * 8 + 1e-6) / 8;
const fr = v => {
  const n = Math.round(v * 16), w = Math.floor(n / 16); let a = n % 16, b = 16;
  while (a && a % 2 === 0) { a /= 2; b /= 2; }
  const g = { '1/2': '½', '1/4': '¼', '3/4': '¾', '1/8': '⅛', '3/8': '⅜', '5/8': '⅝', '7/8': '⅞' }[`${a}/${b}`];
  return `${w || !a ? w : ''}${a ? g || `${w ? '-' : ''}${a}/${b}` : ''}"`;
};
const Z1 = nom(m.railBottom[1]), Z2 = nom(m.railBottom[2]), DK = m.deck.t;
const top1 = Z1 + D + DK, top2 = Z2 + T + DK;
const by = (kind, run) => m.wood.filter(w => w.kind === kind && w.run === run);
const legs = { S: by('post', 'S'), N: by('post', 'N') };
const depth = { S: nom(m.runs[0].depth), N: nom(m.runs[1].depth) };
const lower = w => w.z0 < 40;
const len = w => Math.max(w.x1 - w.x0, w.y1 - w.y0);
const isSide = w => w.y1 - w.y0 > 5;
const cx = w => (w.x0 + w.x1) / 2, cy = w => (w.y0 + w.y1) / 2;

// ---------- cut list
const L = (run, low, side) => by('ledger', run).filter(w => lower(w) === low && isSide(w) === side);
const R = (run, low) => by('rail', run).filter(w => lower(w) === low);
const same = (a, l) => [a.length, l ?? len(a[0])];
const parts = [
  ['A', 'South legs', '2×4', ...same(legs.S, Z2 - D), 'Stand on the runners'],
  ['B', 'North legs', '2×4', ...same(legs.N, Z2), 'Stand on the floor'],
  ['C', 'Runners', '2×4', 3, depth.S, 'On edge, front to back, under the south legs'],
  ['D', 'Lower back ledgers, south', '2×4', ...same(L('S', true, false)), 'On edge'],
  ['D', 'Lower back ledger, north', '2×4', ...same(L('N', true, false)), 'On edge'],
  ['E', 'Lower rails, south', '2×4', ...same(R('S', true)), 'On edge'],
  ['E', 'Lower rail, north', '2×4', ...same(R('N', true)), 'On edge'],
  ['F', 'Side ledgers, south', '2×4', L('S', true, true).length + L('S', false, true).length, depth.S, 'Two per side wall'],
  ['F', 'Side ledgers, north', '2×4', L('N', true, true).length + L('N', false, true).length, depth.N, 'West wall'],
  ['G', 'Top back ledgers, south', '1½" sq', ...same(L('S', false, false)), 'Two strips from one 2×4'],
  ['G', 'Top back ledger, north', '1½" sq', ...same(L('N', false, false)), 'Ripped from a 2×4'],
  ['H', 'Top rails, south', '2×4', ...same(R('S', false)), 'Laid flat'],
  ['H', 'Top rail, north', '2×4', ...same(R('N', false)), 'Laid flat'],
  ['J', 'Joint blocks', '2×3', 2, Z1 - D, 'Rip a 2×4 to 2½"'],
  ['K', 'Foot plates', '½" ply', legs.S.length * 2, 10, '3½" wide, from deck offcuts'],
];
const plateScrews = legs.S.length * 2 * 7;
// Everything comes out of 96" 2x4s. Two 1½" strips come out of one board.
const cuts = [];
for (const [k, , , q, l] of parts) for (let i = 0; i < ('GK'.includes(k) ? 0 : q); i++) cuts.push(l);
const strips = parts.filter(p => p[0] === 'G').flatMap(p => Array(p[3]).fill(p[4]));
for (let i = 0; i < strips.length; i += 2) cuts.push(Math.max(...strips.slice(i, i + 2)));
const bins = [];
for (const c of cuts.sort((a, b) => b - a)) {
  const b = bins.find(b => b + 0.125 + c <= 96);
  if (b === undefined) bins.push(c); else bins[bins.indexOf(b)] = b + 0.125 + c;
}
const PRICE = { stud: 5.18, ply: 21.88, tax: 0.104 };   // docs/lumber.md: SPF 2x4-96" #2&Btr; receipts.csv: 1/2" CDX
const cost = (bins.length * PRICE.stud + 8 * PRICE.ply) * (1 + PRICE.tax);

// ---------- deck pieces and their screws
const spread = (a, b, max) => { const n = Math.ceil((b - a) / max - 1e-9); return [...Array(n + 1).keys()].map(i => a + (b - a) * i / n); };
const decks = low => ['S', 'N'].flatMap(run => {
  const wall = y => run === 'S' ? y : Y - y;                         // distance from the run's wall
  const lines = [[1, 6, 'ledger'], ...R(run, low).filter(w => w.x0 < 1).map(w => wall(cy(w))).sort((a, b) => a - b)
    .map((d, i, all) => [d, i === all.length - 1 ? 6 : 12, i === all.length - 1 ? 'front rail' : 'middle rail'])];
  return by('deck', run).filter(w => (w.z0 < 40) === low).map(w => {
    const screws = lines.flatMap(([d, gap]) => spread(w.x0 + 1, w.x1 - 1, gap).map(x => {
      const hit = [90, ...legs[run].map(cx)].find(c => Math.abs(c - x) < 1.25);   // stay off joints and leg screws
      return { x: hit === undefined ? x : hit + (x < hit || hit + 1.5 > w.x1 - 0.7 ? -1.5 : 1.5), y: wall(d) };
    }));
    return { ...w, run, screws, lines };
  });
});
const deck = [decks(true), decks(false)];
const deckScrews = deck.flat().reduce((s, d) => s + d.screws.length, 0);

// ---------- structural screws
const hits = (w, list) => list.filter(s => s > w.x0 - 0.01 && s < w.x1 + 0.01);
const sideStuds = run => studs.side.filter(s => run === 'S' ? s > 5 && s < depth.S : s > Y - depth.N && s < 131);
const ledgerHits = low => ['S', 'N'].reduce((s, r) => s + L(r, low, false).reduce((t, w) => t + hits(w, studs[r === 'S' ? 'south' : 'north']).length, 0), 0);
const sideHits = ['S', 'N'].reduce((s, r) => s + (L(r, true, true).length + L(r, false, true).length) * sideStuds(r).length, 0);
const onCenter = legs.S.filter(w => Math.abs(cx(w) - 90) < 1).length, through = legs.S.length - onCenter;
const ends = low => ['S', 'N'].reduce((s, r) => s + R(r, low).filter(w => w.x0 < 1 || w.x1 > 179).length, 0);
const joints = [
  ['Lower back ledger to each stud', '2', ledgerHits(true) * 2, 'One high, one low, slightly offset. Predrill at the stud where two ledgers meet.'],
  ['Top back ledger to each stud', '1', ledgerHits(false), 'Centered in the 1½" strip. Predrill every one.'],
  ['Side ledger to each stud', '2', sideHits * 2, 'One high, one low. Skip the corner stud: it is too close to the ledger end.'],
  ['Lower rail to leg, rail running past', '3', (through + legs.N.length) * 3, 'Through the rail into the leg’s narrow edge, zigzag. Predrill.'],
  ['Joint block to center leg', '3', onCenter * 3, 'Spread along the block. Predrill.'],
  ['Lower rail ends at center leg', '1 per rail', onCenter * 2, 'Predrill, angled toward the middle of the leg. The block carries the load.'],
  ['Lower rail to side ledger', '2', ends(true) * 2, 'One from each face, driven down at an angle, starting 1½" up. Predrill.'],
  ['Top rail to side ledger', '2', ends(false) * 2, 'Straight down, ¾" from the end. Predrill.'],
  ['Top rail to leg, rail running past', '2', (through + legs.N.length) * 2, 'Straight down into the leg top. Predrill.'],
  ['Top rail ends at center leg', '1 per rail', onCenter * 2, 'Predrill, ⅜" from the rail end. The deck above ties the two rails together.'],
];
const big = joints.reduce((s, j) => s + j[2], 0);
const buy = n => Math.ceil(n * 1.1 / 25) * 25;

// ---------- svg helpers
const n = v => +v.toFixed(2);
const rect = (x, y, w, h, c = '', extra = '') => `<rect x="${n(x)}" y="${n(y)}" width="${n(w)}" height="${n(h)}" class="${c}" ${extra}/>`;
const line = (a, b, c, d, k = 'thin') => `<line x1="${n(a)}" y1="${n(b)}" x2="${n(c)}" y2="${n(d)}" class="${k}"/>`;
const text = (x, y, s, o = {}) => `<text x="${n(x)}" y="${n(y)}" text-anchor="${o.a || 'middle'}" class="${o.c || ''}" ${o.s ? `style="font-size:${o.s}px"` : ''} ${o.r ? `transform="rotate(${o.r} ${n(x)} ${n(y)})"` : ''}>${s}</text>`;
const dot = (x, y, r = 0.7, c = 'screw') => `<circle cx="${n(x)}" cy="${n(y)}" r="${r}" class="${c}"/>`;
const tag = (x, y, s, r = 2.7) => `<circle cx="${n(x)}" cy="${n(y)}" r="${r}" class="tag"/>` + text(x, y + r * 0.37, s, { c: 'tagt', s: r * 1.15 });
const svg = (x, y, w, h, body, label, fs = 3) => `<svg viewBox="${n(x)} ${n(y)} ${n(w)} ${n(h)}" role="img" aria-label="${label}" style="font-size:${fs}px">${body}</svg>`;
const hdim = (a, b, y, s, k = 1) => line(a, y, b, y, 'dim') + line(a, y - k, a, y + k, 'dim') + line(b, y - k, b, y + k, 'dim') + text((a + b) / 2, y - 0.9 * k, s);
const vdim = (x, a, b, s, k = 1) => line(x, a, x, b, 'dim') + line(x - k, a, x + k, a, 'dim') + line(x - k, b, x + k, b, 'dim') + text(x - 1.1 * k, (a + b) / 2, s, { r: -90 });

// ---------- drawings
/** Front view. The south run is seen facing south, so west is on the right. */
function front(run) {
  const flip = run === 'S', W = flip ? X : 88.5, sx = (a, b) => flip ? X - b : a, H = 85;
  let o = line(0, 0, W, 0, 'floor') + line(0, 0, 0, -H, 'wall') + (flip ? line(W, 0, W, -H, 'wall') : '');
  const seen = new Set();
  for (const t of m.tubs.filter(t => t.run === run)) {
    const k = [t.col, t.level, t.k].join(); if (seen.has(k)) continue; seen.add(k);
    const z = [0, top1, top2][t.level] + t.k * 14.7;
    o += rect(sx(t.box.x0, t.box.x1), -z - 14.7, t.box.x1 - t.box.x0, 14.7, 'tub');
  }
  const studList = studs[flip ? 'south' : 'north'].filter(s => s > 0 && s < W);
  for (const s of studList) o += line(sx(s, s), -H, sx(s, s), -H + 3, 'thin');
  o += text(W / 2, -H - 1.5, 'Ticks at top: wall studs as drawn');
  for (const w of L(run, true, true)) for (const z of [Z1, Z2]) o += rect(sx(w.x0, w.x1), -z, T, D, 'wood2');
  for (const w of R(run, true)) o += rect(sx(w.x0, w.x1), -Z1 - D, w.x1 - w.x0, D, 'wood');
  for (const w of R(run, false)) o += rect(sx(w.x0, w.x1), -Z2 - T, w.x1 - w.x0, T, 'wood');
  o += rect(0, -top1, W, DK, 'ply') + rect(0, -top2, W, DK, 'ply');
  const frontLegs = legs[run].filter((w, i, a) => a.findIndex(q => q.x0 === w.x0) === i);
  for (const w of frontLegs) {
    const f = flip ? D : 0;
    if (flip && Math.abs(cx(w) - 90) < 1) o += rect(sx(cx(w) - 1.25, cx(w) + 1.25), -Z1, 2.5, Z1 - D, 'wood2');
    o += rect(sx(w.x0, w.x1), -Z2, T, Z2 - f, 'wood') + (flip ? rect(sx(w.x0, w.x1), -D, T, D, 'run') : '');
  }
  const xs = frontLegs.map(cx).sort((a, b) => a - b);
  xs.forEach((x, i) => o += hdim(...(flip ? [X - x, X] : [0, x]), 6 + 5 * i, `${fr(x)} to leg center`));
  if (!flip) o += '';
  const vx = -5;
  o += vdim(vx, 0, -Z1, fr(Z1)) + vdim(vx - 6, 0, -Z2, fr(Z2));
  o += text(flip ? W : 0, 6 + 5 * xs.length + 2, 'West wall', { a: flip ? 'end' : 'start', c: 'b' });
  const p = flip ? X - 112 : 66;
  o += tag(p, -Z1 - 1.8, 'E') + tag(p, -Z2 - 0.8, 'H') + tag(sx(xs[0], xs[0]), -20, flip ? 'A' : 'B');
  if (flip) o += tag(X - 90, -14, 'J') + tag(X - xs[2], -1.8, 'C');
  o += tag(flip ? 0.8 : 0.8, -Z1 + 1.8, 'F') + tag(0.8, -Z2 + 1.8, 'F');
  return svg(-17, -90, W + 22, 90 + 11 + 5 * xs.length, o, `Front view of the ${flip ? 'south' : 'north'} shelves`, flip ? 3.4 : 3);
}
/** Section, facing west. */
function section() {
  let o = line(0, 0, Y, 0, 'floor') + line(0, 0, 0, -87, 'wall') + line(Y, 0, Y, -87, 'wall') + line(0, -85, Y, -85, 'dash')
    + text((depth.S + Y - depth.N) / 2, -82, '85" limit');
  for (const t of m.tubs.filter(t => t.col === 0)) {
    const z = [0, top1, top2][t.level] + t.k * 14.7;
    o += rect(t.box.y0, -z - 14.7, t.box.y1 - t.box.y0, 14.7, 'tub');
  }
  o += rect(0, -D, depth.S, D, 'run');
  const u = y0 => y0;
  for (const run of ['S', 'N']) {
    const y0 = run === 'S' ? 0 : Y - depth.N;
    for (const z of [Z1, Z2]) o += rect(y0, -z, depth[run], D, 'wood2');
    for (const w of legs[run].slice(0, run === 'S' ? 2 : 1)) o += rect(u(w.y0), -Z2, D, Z2 - (run === 'S' ? D : 0), 'wood');
    for (const w of [...L(run, true, false), ...R(run, true)].filter(w => w.x0 < 1)) o += rect(w.y0, -Z1 - D, T, D, 'cut');
    for (const w of [...L(run, false, false), ...R(run, false)].filter(w => w.x0 < 1)) o += rect(w.y0, -Z2 - T, w.y1 - w.y0, T, 'cut');
    o += rect(y0, -top1, depth[run], DK, 'ply') + rect(y0, -top2, depth[run], DK, 'ply');
  }
  const [f, k] = legs.S;
  o += hdim(0, k.y0, 6, fr(k.y0)) + hdim(0, f.y1, 11.5, fr(f.y1)) + hdim(depth.S, Y - depth.N, 6, `aisle ${fr(Y - depth.N - depth.S)}`) + hdim(Y - depth.N, Y, 6, fr(depth.N));
  o += vdim(-4, 0, -top1, `${fr(top1)} deck`) + vdim(-9.5, 0, -top2, `${fr(top2)} deck`);
  o += tag(5, -Z1 - 1.8, 'D') + tag(24, -Z1 - 1.8, 'E') + tag(53, -Z1 - 1.8, 'E') + tag(5, -Z2 - 4.5, 'G') + tag(38, -Z2 - 0.8, 'H') + tag(15, -Z1 + 1.8, 'F') + tag(15, -Z2 + 1.8, 'F')
    + tag(cy(k), -18, 'A') + tag(cy(f), -18, 'A') + tag(cy(legs.N[0]), -18, 'B') + tag(15, -1.8, 'C');
  o += text(1, 17, 'South wall', { a: 'start', c: 'b' }) + text(Y - 1, 17, 'North wall', { a: 'end', c: 'b' });
  return svg(-16, -90, Y + 20, 109, o, 'Side view through both shelf runs, facing west', 2.9);
}
function floorPlan() {
  const v = y => -y;
  let o = rect(0, -Y, X, Y, 'room');
  for (const j of S.JOISTS) if (j > 0 && j < X) o += line(j, 0, j, -Y, 'dash');
  o += rect(90, -Y, 90, 36, 'keep') + text(135, -Y + 16, 'Keep clear') + rect(S.DOOR.clear0, -Y - 2, S.DOOR.clear1 - S.DOOR.clear0, 2, 'door') + text(cx({ x0: S.DOOR.clear0, x1: S.DOOR.clear1 }), -Y - 3, 'Door');
  o += rect(0, -depth.S, X, depth.S, 'shelf') + rect(0, -Y, 88.5, depth.N, 'shelf');
  for (const x of [...new Set(legs.S.map(w => w.x0))]) o += rect(x, -depth.S, T, depth.S, 'run');
  for (const y of legs.S.slice(0, 2).map(w => w.y0)) o += rect(88.75, -y, 2.5, T, 'cut');
  for (const w of [...legs.S, ...legs.N]) o += rect(w.x0, -w.y1, T, D, 'leg');
  const xs = [...new Set(legs.S.map(cx))].sort((a, b) => a - b);
  xs.forEach((x, i) => o += hdim(0, x, 6 + i * 5, fr(x)));
  legs.N.map(cx).forEach((x, i) => o += hdim(0, x, -Y - 3 - i * 5, fr(x)));
  o += vdim(X + 7, 0, v(legs.S[1].y0), fr(legs.S[1].y0)) + vdim(X + 13, 0, v(legs.S[0].y1), fr(legs.S[0].y1)) + vdim(-3, -Y + depth.N, -Y, fr(depth.N));
  o += tag(xs[0], -14, 'C') + tag(xs[1], -14, 'C') + tag(xs[2], -14, 'C') + text(135, -78, 'Aisle') + text(66, -18, 'South shelves') + text(22, -114, 'North shelves')
    + text(95, -29.5, 'J', { a: 'start', c: 'b' }) + text(95, -58.5, 'J', { a: 'start', c: 'b' });
  return svg(-10, -Y - 13, X + 27, Y + 33, o, 'Floor plan, north up', 3.4);
}
function screwMap(i) {
  const list = deck[i];
  let o = rect(0, -Y, X, Y, 'room');
  for (const w of [...R('S', !i), ...R('N', !i), ...L('S', !i, false), ...L('N', !i, false)]) o += rect(w.x0, -w.y1, w.x1 - w.x0, w.y1 - w.y0, 'under');
  for (const d of list) o += rect(d.x0, -d.y1, d.x1 - d.x0, d.y1 - d.y0, 'sheet');
  if (!i) for (const w of [...legs.S, ...legs.N]) o += rect(w.x0, -w.y1, T, D, 'leg');
  for (const d of list) for (const s of d.screws) o += dot(s.x, -s.y, 0.75);
  for (const run of ['S', 'N']) {
    const d = list.find(q => q.run === run);
    d.lines.forEach(([dist, gap, name], k) => {
      const y = run === 'S' ? -dist : -Y + dist, x = run === 'S' ? X + 2 : 91;
      o += text(x, y + (dist < 2 && run === 'N' ? 4 : 1), `${fr(dist)} from wall, ${gap === 6 ? 'every 6"' : 'every 12"'}`, { a: 'start' });
    });
    list.filter(q => q.run === run).forEach((q, k) => o += text(cx(q), run === 'S' ? -14 : -Y + 14, `${run}${k + 1}`, { c: 'b', s: 5 }));
  }
  return svg(-2, -Y - 2, X + 48, Y + 4, o, `${i ? 'Top' : 'Lower'} deck screw pattern`, 3.4);
}
function sheets() {
  const s = deck[0].filter(d => d.run === 'S'), nn = deck[0].filter(d => d.run === 'N');
  let o = '';
  s.forEach((d, i) => {
    const ox = i * 56, w = d.x1 - d.x0, q = nn[i];
    o += rect(ox, 0, 48, 96, 'room') + rect(ox, 96 - depth.S, w, depth.S, 'sheet2') + text(ox + 8, 96 - depth.S / 2 + 9, `S${i + 1}`, { c: 'b', s: 6 }) + text(ox + 24, 104, `${fr(w)} × ${fr(depth.S)}`);
    // drawn with the wall edge at the bottom of the sheet
    for (const l of legs.S.filter(l => l.x0 > d.x0 && l.x1 < d.x1)) o += rect(ox + l.x0 - d.x0, 96 - Math.min(l.y1, depth.S), T, D, 'leg');
    if (q) {
      const qw = q.x1 - q.x0;
      o += rect(ox, 0, qw, depth.N, 'sheet2') + text(ox + 10, 18, `N${i + 1}`, { c: 'b', s: 6 }) + text(ox + 24, -2.5, `${fr(qw)} × ${fr(depth.N)}`);
      for (const l of legs.N.filter(l => l.x0 >= q.x0 && l.x1 <= q.x1 + 0.01)) o += rect(ox + l.x0 - q.x0, depth.N - D, T, D, 'leg');
    } else o += text(ox + 24, 18, 'spare');
  });
  return svg(-2, -8, 222, 116, o + text(-1, 113, ''), 'How to cut four sheets for one shelf level', 4.6);
}
// details, drawn in inches at a larger scale
const detail = (title, body, note, box) => `<figure>${svg(...box, body, title, box[3] * 0.058)}<figcaption><b>${title}</b> ${note}</figcaption></figure>`;
const drv = (a, b, c, d) => line(a, b, c, d, 'drive') + dot(a, b, 0.2);
function details() {
  const d1 = rect(-7, 0, 14, D, 'wood') + rect(-0.75, -4, T, 4, 'wood2') + rect(-0.75, D, T, 7, 'wood2') + line(-0.75, 0, -0.75, D, 'dash') + line(0.75, 0, 0.75, D, 'dash')
    + dot(-0.25, 0.75, 0.22) + dot(0.25, 1.75, 0.22) + dot(-0.25, 2.75, 0.22) + text(4.5, 2, 'rail E') + text(1.2, 8.3, 'leg', { a: 'start' });
  const d2 = rect(-0.75, -4, T, 15, 'wood2') + rect(-7, 0, 6.97, D, 'wood') + rect(0.03, 0, 6.97, D, 'wood') + rect(-1.25, D, 2.5, 7.5, 'cut')
    + dot(-0.4, 1.75, 0.22) + dot(0.4, 1.75, 0.22) + dot(-0.4, 5, 0.22) + dot(0.4, 7, 0.22) + dot(-0.4, 9, 0.22) + text(4.5, 2, 'rail E') + text(-4.5, 2, 'rail E') + text(1.7, 8, 'block J', { a: 'start' });
  const d3 = rect(-7, 0, 6.97, T, 'wood') + rect(0.03, 0, 6.97, T, 'wood') + rect(-7, -DK, 14, DK, 'ply') + rect(-0.75, T, T, 8, 'wood2')
    + drv(-0.4, 0, -0.35, 3.4) + drv(0.4, 0, 0.35, 3.4) + text(4.5, 1.05, 'rail H') + text(-4.5, 1.05, 'rail H') + text(1.2, 7, 'leg', { a: 'start' }) + text(4.5, -0.9, 'deck');
  const d4 = rect(0, -1, 5.5, 8, 'wood2') + rect(5.5, -1, 0.5, 8, 'ply') + rect(6, 1, T, D, 'cut') + drv(7.5, 1.9, 4, 1.9) + drv(7.5, 3.6, 4, 3.6)
    + text(2, 5.8, 'stud') + text(7, 5.9, 'ledger D or F', { a: 'start' }) + text(6.3, -0.2, '½" plywood', { a: 'start' });
  const d5 = rect(-0.5, -4, 0.5, 14, 'ply') + rect(0, D, T, D, 'cut') + rect(0, 0, 9, D, 'wood') + drv(1.6, 2, 0.6, 5.0) + text(5, 1.6, 'rail E') + text(2, 5.8, 'side ledger F', { a: 'start' }) + text(-0.9, 9, 'side wall', { a: 'end' });
  const d6 = rect(-0.75, 0, T, D, 'run') + rect(-0.75, -8.5, T, 8.5, 'wood') + rect(-1.25, -6.75, 0.5, 10, 'ply') + rect(0.75, -6.75, 0.5, 10, 'ply') + rect(-6, D, 12, 0.5, 'ply')
    + [-5.8, -2.8, 0.8].map(y => drv(-1.25, y, 0.3, y) + drv(1.25, y + 1.2, -0.3, y + 1.2)).join('')
    + text(1.7, -7.6, 'leg A', { a: 'start' }) + text(1.7, -3, 'plate K', { a: 'start' }) + text(1.7, 2.2, 'runner C', { a: 'start' }) + text(0, 5.1, 'laminate: no screws into it');
  return [
    detail('1. Lower rail past a leg.', d1, 'Seen from the wall. Three screws, zigzag, ¾" to 1" apart.', [-7.5, -4.5, 15, 15.5]),
    detail('2. Lower rails meet at the center leg.', d2, 'Seen from the wall. The block stands on the runner and carries both rail ends.', [-7.5, -4.5, 15, 16]),
    detail('3. Top rails meet at the center leg.', d3, 'Seen from the aisle. One screw per rail end. Legs where the rail runs past get two.', [-7.5, -2, 15, 12]),
    detail('4. Ledger on the wall.', d4, `3½" screw: 1½" ledger, ½" plywood, 1½" into the stud.`, [-0.5, -1.5, 13, 9]),
    detail('5. Lower rail on a side ledger.', d5, 'One angled screw from each face of the rail.', [-4.5, -4.5, 14.5, 15]),
    detail('6. South leg on its runner.', d6, 'Seen from the aisle. A plate on each side stops the runner rolling.', [-7, -9, 14, 14.5]),
  ].join('');
}

// ---------- page
const table = (head, rows, cls = '') => `<table class="${cls}"><thead><tr>${head.map(h => `<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
const check = a => `<ul class="check">${a.map(s => `<li>${s}</li>`).join('')}</ul>`;
const fig = (s, c, k = '') => `<figure class="${k}">${s}<figcaption>${c}</figcaption></figure>`;
const holes = deck[0].filter(d => d.run === 'S').flatMap((d, i) => legs.S.filter(l => l.x0 > d.x0 && l.x1 < d.x1 && l.y0 < 40)
  .map(l => [`S${i + 1}`, fr(l.x0 - d.x0), `Hole starts ${fr(l.y0)} from the wall edge; matching notch in the front edge`]))
  .concat(deck[0].filter(d => d.run === 'N').flatMap((d, i) => legs.N.filter(l => l.x0 >= d.x0 && l.x1 <= d.x1 + 0.01).map(l => [`N${i + 1}`, fr(l.x0 - d.x0), 'Notch in the front edge only'])));
const studText = a => a.map(fr).join(', ');

const html = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Storage Shelves: Build Plan (2 floor + 2 + 1)</title>
<!-- Generated by tools/shelf-plan.js. Edit that file, not this one. -->
<style>
@page { size: letter; margin: 0.5in; }
* { box-sizing: border-box; }
body { font: 14px/1.45 "Segoe UI", "Helvetica Neue", Arial, sans-serif; color: #1a1a18; background: #fff; max-width: 7.5in; margin: 0 auto; padding: 24px 12px; }
h1 { font-size: 27px; line-height: 1.15; margin: 0 0 4px; }
h2 { font-size: 18px; margin: 24px 0 8px; padding-bottom: 3px; border-bottom: 2px solid #1a1a18; break-after: avoid; }
h3 { font-size: 14.5px; margin: 14px 0 4px; break-after: avoid; }
p { margin: 6px 0; } ul, ol { margin: 6px 0; padding-left: 22px; } li { margin: 4px 0; break-inside: avoid; }
.sub { color: #4a4842; margin: 0 0 12px; }
table { width: 100%; border-collapse: collapse; margin: 8px 0; font-size: 13px; }
th { text-align: left; border-bottom: 1.5px solid #1a1a18; padding: 3px 8px 3px 0; vertical-align: bottom; }
td { border-bottom: 1px solid #c9c5ba; padding: 3px 8px 3px 0; vertical-align: top; font-variant-numeric: tabular-nums; }
thead { display: table-header-group; } tr { break-inside: avoid; }
.check { list-style: none; padding: 0; } .check li { padding-left: 22px; position: relative; }
.check li::before { content: ""; position: absolute; left: 0; top: 4px; width: 11px; height: 11px; border: 1.5px solid #1a1a18; }
.box { border: 2px solid #1a1a18; padding: 8px 12px; margin: 10px 0; break-inside: avoid; }
figure { margin: 10px 0; break-inside: avoid; } figcaption { font-size: 12.5px; color: #33322e; margin-top: 2px; }
svg { display: block; width: 100%; height: auto; font-family: inherit; }
.grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px 18px; } .grid figure { margin: 2px 0; } .grid svg { height: 1.65in; } .tight { font-size: 12px; } .tight td { padding-top: 2px; padding-bottom: 2px; }
.narrow { max-width: 3.9in; } .mid { max-width: 6in; } .narrow, .mid { margin-left: auto; margin-right: auto; }
.page { break-before: page; }
rect, line, circle { vector-effect: non-scaling-stroke; stroke-width: 1; }
text { fill: #1a1a18; } .b { font-weight: 700; }
.wood { fill: #ecd5a8; stroke: #1a1a18; } .wood2 { fill: #f7ecd3; stroke: #1a1a18; } .cut { fill: #c99b55; stroke: #1a1a18; }
.run { fill: #9dbb8f; stroke: #1a1a18; } .ply { fill: #b9a27c; stroke: #1a1a18; stroke-width: .6; } .leg { fill: #1a1a18; stroke: #1a1a18; }
.tub { fill: #f1f3f4; stroke: #a9b0b4; } .room { fill: none; stroke: #1a1a18; } .shelf { fill: #f7ecd3; stroke: #8d8877; } .under { fill: #ecd5a8; stroke: none; }
.sheet { fill: none; stroke: #1a1a18; } .sheet2 { fill: #f7ecd3; stroke: #1a1a18; } .keep { fill: #f3f3f0; stroke: #8d8877; stroke-dasharray: 4 3; } .door { fill: #1a1a18; }
.thin, .dim { stroke: #55534c; } .dash { stroke: #8d8877; stroke-dasharray: 4 3; } .floor, .wall { stroke: #1a1a18; stroke-width: 2.5; }
.screw { fill: #b3261e; stroke: none; } .drive { stroke: #b3261e; stroke-width: 2; } .tag { fill: #fff; stroke: #1a1a18; } .tagt { font-weight: 700; }
@media print { body { padding: 0; max-width: none; font-size: 10.5pt; } .page + h2, .page + figure { margin-top: 0; } * { print-color-adjust: exact; -webkit-print-color-adjust: exact; } .screen { display: none; } }
</style></head><body>
<h1>Storage Shelves: Build Plan</h1>
<p class="sub">2 tubs on the floor + 2 on the lower shelf + 1 on top. Holds ${m.tubs.length} tubs at up to ${S.TUB_LB} lb each. All heights are above the finished floor.</p>
<button class="screen" onclick="print()">Print</button>

${fig(section(), '<b>Side view, facing west.</b> Letters match the cut list. Green is the runner under the south legs.')}

<div class="box"><b>Four things that matter most</b>
<ul>
<li><b>Put runners (C) under the south legs.</b> They spread the leg load on the subfloor, the tightest spot in the structure.</li>
<li><b>Hold the heights to ⅛".</b> Tubs on top reach about 84", under an 85" limit.</li>
<li><b>Fit the lower decks before any top-shelf lumber.</b> They have to drop over the legs from above.</li>
<li><b>Screw into studs, never the laminate.</b> Plywood wall covering alone doesn't count as holding a shelf.</li>
</ul></div>

<div class="page"></div>
<h2>What to buy</h2>
${table(['Item', 'Qty', 'Notes'], [
  ['2×4 × 96", SPF or Hem-Fir, stamped #2 or better', bins.length, 'Includes the runners. No spares: add one or two.'],
  ['½" CDX plywood, 4×8', 8, 'Same 4-ply sheets as the walls. Check for leftovers first.'],
  ['#10 × 3½" structural wood screws', buy(big), `${big} used, plus about 10%. Not drywall screws.`],
  ['#8 × 1⅝" deck or wood screws', buy(deckScrews + plateScrews), `${deckScrews} in the decks, ${plateScrews} in the foot plates, plus about 10%`],
  ['Straps for the tubs', '–', 'Not chosen yet. See the last step.'],
])}
<p>Lumber and plywood come to about $${cost.toFixed(0)} with tax at February 2026 Dunn prices ($${PRICE.stud} per 2×4, $${PRICE.ply} per sheet). Screws and straps are extra.</p>

<h2>Cut list</h2>
${table(['', 'Part', 'Size', 'Qty', 'Length', 'Notes'], parts.map(p => [`<b>${p[0]}</b>`, p[1], p[2], p[3], fr(p[4]), p[5]]))}
<p>Cut the legs last. Each south leg should reach from its runner to the underside of the top rail with no gap and no forcing: a leg ⅛" too long picks up extra load.</p>

<h3>Heights to mark on the walls</h3>
${table(['', 'Lower shelf', 'Top shelf'], [
  ['Top of side ledger (F)', fr(Z1), fr(Z2)],
  ['Bottom of back ledger (D or G) and rails (E or H)', fr(Z1), fr(Z2)],
  ['Top of back ledger and rails', fr(Z1 + D), fr(Z2 + T)],
  ['Top of deck', fr(top1), fr(top2)],
])}

<div class="page"></div>
<h2>Layout</h2>
${fig(floorPlan(), '<b>Floor plan, north up.</b> Black: legs. Green: runners. Dashed lines: floor joists as drawn. Leg positions are to the center of the leg, from the west wall.')}
<h2>Measure first</h2>
${check([
  'Measure each wall and trim ledgers, rails and decks to fit. The plan shows them wall to wall with no slack.',
  `Find and mark every stud. As drawn, south wall from the west: ${studText(studs.south.filter(s => s > 0 && s < X))}. North wall: ${studText(studs.north.filter(s => s > 0 && s < 91))}. Side walls from the south: ${studText([...sideStuds('S'), ...sideStuds('N')])}.`,
  'Check for wiring behind the plywood wherever a screw will go.',
  'From under the shed, check that the floor joists sit where the floor plan shows them.',
  'Measure a real tub of each brand, stacked, with lids on. The plan allows 15.2" per tub.',
  'Find the high spot of the floor along the shelves and measure all heights from there.',
])}

<div class="page"></div>
${fig(front('S'), '<b>South shelves, facing south.</b> West is on the right. Heights are to the bottom of the rails.')}
${fig(front('N'), '<b>North shelves, facing north.</b> The east end is open and stands on legs. The north side has no runners.', 'narrow')}
<div class="page"></div>
<h2>Joints</h2>
<p>Every joint in the table uses #10 × 3½" structural wood screws. Predrill with a ⅛" bit anywhere within 2" of a board end.</p>
<div class="grid">${details()}</div>
${table(['Joint', 'Screws', 'Total', 'How'], joints.map(j => [j[0], j[1], j[2], j[3]]), 'tight')}
<p><b>Foot plates (K):</b> one on each side of every south leg, 3¼" down over the runner and ¼" clear of the floor. Use seven #8 × 1⅝" screws per plate: four into the leg, three into the runner. Offset the two sides so the screws miss each other.</p>
<p><b>Nail gun:</b> fine for tacking a ledger level with one 3" ring-shank per stud. Then drive the screws. Don't count on nails for the back ledgers, which are pulled away from the wall.</p>

<div class="page"></div>
<h2>Deck cutting</h2>
${fig(sheets(), 'Four sheets make one shelf level; cut two sets. The 8-foot grain runs front to back on every piece. Wall edge of the south pieces is at the bottom, front edge of the north pieces faces them. Black marks are leg cutouts, <b>lower shelf only</b>.', 'mid')}
<h3>Leg cutouts, lower shelf only</h3>
${table(['Piece', 'West edge of piece to leg', 'Cutout'], holes)}
<p>Cut each opening 1¾" × 3¾", about ⅛" clear all round. Mark from the legs as built, not from this table. The top decks have no cutouts.</p>

<h2>Deck screw pattern</h2>
${table(['Where', 'Spacing', 'Distance from the wall, lower / top'], [
  ['Back ledger', '6"', '1" / 1"'],
  ['Middle rail (south only)', '12"', deck.map(l => fr(l[0].lines[1][0])).join(' / ')],
  ['Front rail', '6"', deck.map(l => fr(l[0].lines[2][0])).join(' / ') + ' south; ' + deck.map(l => fr(l.find(d => d.run === 'N').lines[1][0])).join(' / ') + ' north'],
])}
<ul>
<li>Use #8 × 1⅝" screws, set flush. Longer ones come through the flat top rails into the tub space.</li>
<li>Keep screws 1" from the panel's side edges and 1¼" from any rail joint or leg screw.</li>
<li>Leave about 1/16" between panels. Trim the last one to fit the wall.</li>
<li>Along the back wall a drill won't stand straight. Use a long bit.</li>
<li><b>Nails instead:</b> your 2" × .113" ring-shanks at the same spacing work on the lower shelf only. On top they can come through the rails.</li>
</ul>

<div class="page"></div>
${fig(screwMap(0), `<b>Lower deck.</b> ${deck[0].reduce((s, d) => s + d.screws.length, 0)} screws. Red: screws. Tan: rails and ledgers underneath. Black: legs.`)}
${fig(screwMap(1), `<b>Top deck.</b> ${deck[1].reduce((s, d) => s + d.screws.length, 0)} screws. The rails lie flat on the legs, so the screw lines sit farther out.`)}

<div class="page"></div>
<h2>Build order</h2>
<ol>
<li><b>Mark heights.</b> Run a level line around the walls and measure every height from it.</li>
<li><b>Lower ledgers.</b> Side ledgers (F) first, then back ledgers (D) resting on them. Tack, check level, then screw.</li>
<li><b>South runners (C).</b> Lay them on edge at the leg lines, tight to the south wall.</li>
<li><b>Legs and lower rails.</b> Clamp the rails (E) level to the legs (A, B), with rail ends on the side ledgers. Check the legs are plumb and tight to the runner or floor, then screw.</li>
<li><b>Center joint blocks (J).</b> Cut them to fit snugly under the rails, then screw them to the center legs.</li>
<li><b>Foot plates (K).</b> With the legs plumb and tight on the runners, screw a plate to each side of every south foot. Don't lean on or load the legs before this.</li>
<li><b>Lower decks.</b> Lower each piece flat over the leg tops onto the rails. This takes two people. Screw them down.</li>
<li><b>Top ledgers.</b> Side ledgers (F), then the ripped back ledgers (G).</li>
<li><b>Top rails (H).</b> Lay them flat across the leg tops and side ledgers. Trim any leg that holds a rail up, shim any gap, then screw.</li>
<li><b>Top decks.</b> The seams miss the center rail joints, so the decks tie the rails together.</li>
<li><b>Straps.</b> Fit one across the front of every shelf bay before loading. In an earthquake the frame should hold, but the tubs will probably slide. Fix the straps to framing, not to the deck.</li>
</ol>

<h2>Loading</h2>
<ul>
<li>Up to ${S.TUB_LB} lb per tub. Put the heaviest tubs on the floor.</li>
<li>Load the back row first, bottom to top.</li>
<li>After a month under load, check for loose screws, gaps under the legs and marks in the laminate.</li>
<li><b>Optional, for heavier tubs:</b> a 2×4 on edge under the lower deck, front to back between the rails, stiffens the plywood. Under a seam between panels it supports both edges. This wasn't in the frame model.</li>
</ul>

<h2>Basis</h2>
<p>Member strength comes from the frame model in <a href="15-structural-analysis.md">15-structural-analysis.md</a>. With runners, the busiest part at ${S.TUB_LB} lb per tub is the subfloor, at about 53% of capacity. Screw counts are hand checks against the model's joint forces. The joint blocks, foot plates and deck screws weren't modeled. This is a planning aid, not an engineer's review.</p>
</body></html>
`;
fs.writeFileSync(path.join(__dirname, '../docs/14-shelves.html'), html);
console.log(`docs/14-shelves.html: ${bins.length} 2x4s, 8 sheets, ${big} big screws, ${deckScrews} deck screws, $${cost.toFixed(2)}`);
