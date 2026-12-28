/**
 * Shelf + tub layout engine. Shared by tools/shelves.js (CLI) and shelf-viewer.html
 * (loaded with a plain <script>, so the page works straight from disk).
 *
 * Interior coordinates, inches: x = east from west wall, y = north from south wall,
 * z = up from the finished floor (top of the laminate). Every solid is an axis-aligned box {x0,x1,y0,y1,z0,z1}.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.ShelfLayout = factory();
})(typeof self !== 'undefined' ? self : this, function () {

  // Laminate over the 3/4" AdvanTech. ASSUMED thickness including underlayment: measure and update.
  const LAMINATE = 0.5;
  const WALL_HEIGHT = 87.25;                    // top of subfloor to truss bearing, dimensions.scad
  const TRUSS_Z = WALL_HEIGHT - LAMINATE;       // underside of the bottom chords

  // z: measured usable height. The trusses are higher; the difference leaves room for the light bars.
  const ROOM = { x: 180, y: 132, z: 85 };

  // From model/dimensions.scad: frame starts 13.5" from the east exterior corner + 3/4" shim;
  // interior face is 6" in from the exterior. In-swing, hinged on the west jamb.
  const DOOR = { x0: 140.25, x1: 171.75, clear0: 141.4375, clear1: 170.5625, height: 75.3 - LAMINATE, slab: 1.75 };

  // Floor joists, 2x8 running north-south. From model/dimensions.scad: 16" o.c. starting at the
  // west exterior face, plus one at the east end. Centers here are from the interior west wall.
  const JOISTS = [...Array(12).keys()].map(i => 0.75 + 16 * i).concat(191.25).map(x => x - 6);
  const JOIST_T = 1.5;
  /** Distance from x to the nearest joist center. */
  const joistOffset = x => Math.min(...JOISTS.map(j => Math.abs(j - x)));

  // Trusses as extruded [y, z] outlines, from model/truss_data.scad and end_truss_data.scad.
  // Outlines are in truss coordinates: y from the south exterior face, z from the chord underside.
  const mirror = p => p.map(([y, z]) => [144 - y, z]).reverse();
  const both = p => [p, mirror(p)];
  const TRUSS = {
    xs: [1, 2, 3, 4, 5, 6, 7].map(i => 24 * i - 6),
    lumber: [
      [[0.125, 0], [143.875, 0], [143.875, 3.5], [0.125, 3.5]],
      ...both([[0, 3.5], [71.9375, 39.4688], [71.9375, 43.3819], [0, 7.4131]]),
      ...both([[44.5, 3.625], [48, 3.625], [48, 27.375], [44.5, 25.625]]),
      [[48.125, 24], [95.875, 24], [95.875, 27.5], [48.125, 27.5]],
    ],
    gussets: [
      [[66, 24], [78, 24], [78, 40.4131], [72, 43.4131], [66, 40.4131]],
      ...both([[43.7903, 20.364], [52.7346, 24.8361], [49.1569, 31.9916], [40.2126, 27.5194]]),
      ...both([[40, 0], [48, 0], [48, 10], [40, 10]]),
      ...both([[0, 0], [8, 0], [8, 10], [5.1738, 10], [0, 7.4131]]),
    ],
    // Gable ends: 2x6, bearing 1.5" lower because the chord doubles as the wall's top plate.
    endXs: [2.75 - 6, 192 - 2.75 - 6], endDrop: 1.5,
    end: [
      [[0.125, 0], [143.875, 0], [143.875, 1.5], [0.125, 1.5]],
      ...both([[0, 7.2361], [71.9375, 43.2048], [71.9375, 44.8819], [0, 8.9131]]),
      ...[8, 24, 40, 56, 72, 88, 104, 120, 136].map(c => {
        const top = y => 43.111 - Math.abs(y - 72) / 2, a = c - 0.75, b = c + 0.75;
        return [[a, 1.625], [b, 1.625], [b, top(b)], [a, top(a)]];
      }),
    ],
  };

  // North wall panel that must stay removable. 36" deep = usual electrical working space.
  const KEEP_CLEAR = { x0: 90, x1: 180, y0: 96, y1: 132, z0: 0, z1: 85 };

  const TUBS = {
    greenmade: { name: 'Greenmade (Costco)', l: 30.4, w: 20.4, h: 14.7 },
    hdx: { name: 'HDX (Home Depot)', l: 28.6, w: 19.6, h: 15.2 },
  };
  const SLOT = { l: 30.4, w: 20.4, h: 15.2 };  // envelope: either brand fits any slot
  const TUB_LB = 40;

  // Tubs per level, bottom to top. Level 0 is the floor.
  const OPTIONS = {
    '3+2': { name: '3 floor + 2 shelf', levels: [3, 2] },
    '2+2': { name: '2 floor + 2 shelf', levels: [2, 2] },
    '2+1+1': { name: '2 floor + 1 + 1', levels: [2, 1, 1] },
    // Only fits with the top rails laid flat on the legs and tighter gaps.
    '2+2+1': { name: '2 floor + 2 + 1', levels: [2, 2, 1], flatTop: true, headroom: 1,
      note: 'Top rails lie flat to save height. Keep shelf tubs to about 25 lb: at 40 lb the center joist is at or over its limit.' },
  };

  const LIFT = 0.75;        // a tub is slid in raised by this much, then set down
  const HEADROOM = 1.25;    // gap between a full stack and the rail above it
  const WALL_GAP = 0.25;
  const ROW_GAP = 0.5;      // between back and front tubs
  const T = 1.5, D = 3.5;   // 2x4

  // Prices: docs/lumber.md (Dunn, Feb 2026) and docs/receipts.csv. Tax rate from receipts.
  const PRICES = {
    studs: [
      { len: 92.625, price: 4.58, name: 'Hem-Fir 2×4 × 92⅝"' },
      { len: 96, price: 4.88, name: 'Hem-Fir 2×4 × 96"' },
      { len: 104.625, price: 5.68, name: 'Hem-Fir 2×4 × 104⅝"' },
      { len: 120, price: 6.18, name: 'Hem-Fir 2×4 × 120"' },
    ],
    tax: 0.104,
  };
  // EI and FbS are APA panel design capacities per foot of width, strong axis.
  const DECKS = {
    cdx12: { name: '1/2" CDX plywood', t: 0.5, price: 21.88, EI: 125000, FbS: 370, psf: 1.5 },
    adv34: { name: '3/4" AdvanTech', t: 0.75, price: 42.88, EI: 300000, FbS: 770, psf: 2.4 },
  };
  const KERF = 0.125;

  // x0/length place the leg lines. Ends listed in sideWalls have a ledger on that wall, not legs.
  const RUNS = [
    { id: 'S', name: 'South wall', wall: 'south', x0: 0.5, length: 179, bays: 4, cols: 2, deep: 2, sideWalls: ['west', 'east'] },
    { id: 'N', name: 'North wall, west half', wall: 'north', x0: 0.5, length: 88, bays: 2, cols: 2, deep: 1, sideWalls: ['west'] },
  ];
  const runDepth = r => WALL_GAP + r.deep * SLOT.l + (r.deep - 1) * ROW_GAP + 0.35;

  const box = (x0, x1, y0, y1, z0, z1) => ({ x0, x1, y0, y1, z0, z1 });
  const EPS = 1e-6;
  const overlaps = (a, b) =>
    a.x0 < b.x1 - EPS && b.x0 < a.x1 - EPS &&
    a.y0 < b.y1 - EPS && b.y0 < a.y1 - EPS &&
    a.z0 < b.z1 - EPS && b.z0 < a.z1 - EPS;
  // Exact for a box moving along one axis, which is all the paths here do.
  const sweep = (a, b) => box(Math.min(a.x0, b.x0), Math.max(a.x1, b.x1), Math.min(a.y0, b.y0),
    Math.max(a.y1, b.y1), Math.min(a.z0, b.z0), Math.max(a.z1, b.z1));

  /** Cheapest purchase for a list of cut lengths: first-fit into each stock size, then shrink bins. */
  function packStuds(cuts) {
    let best = null;
    for (const base of PRICES.studs) {
      if (cuts.some(c => c.len > base.len)) continue;
      const bins = [];
      for (const c of [...cuts].sort((a, b) => b.len - a.len)) {
        let bin = bins.find(b => b.used + KERF + c.len <= base.len);
        if (!bin) bins.push(bin = { used: -KERF, cuts: [] });
        bin.used += KERF + c.len;
        bin.cuts.push(c);
      }
      for (const b of bins)
        b.stock = PRICES.studs.filter(s => s.len >= b.used).sort((p, q) => p.price - q.price)[0];
      const cost = bins.reduce((s, b) => s + b.stock.price, 0);
      if (!best || cost < best.cost - EPS) best = { cost, bins };
    }
    return best;
  }

  const isFlat = (opt, i) => !!opt.flatTop && i === opt.levels.length - 1;

  function build({ option = '3+2', tub = 'greenmade', deck = 'cdx12' } = {}) {
    const opt = OPTIONS[option], dk = DECKS[deck];
    const wood = [], slots = [], cuts = [];
    let hangers = 0;

    // Elevations: base[i] = surface that level i's tubs stand on.
    const base = [0], railBottom = [];
    for (let i = 1; i < opt.levels.length; i++) {
      railBottom[i] = base[i - 1] + opt.levels[i - 1] * SLOT.h + (opt.headroom ?? HEADROOM);
      base[i] = railBottom[i] + (isFlat(opt, i) ? T : D) + dk.t;
    }
    const last = opt.levels.length - 1;
    const postH = opt.flatTop ? railBottom[last] : base[last] - dk.t;  // flat rails sit on the legs
    const topOfTubs = base[last] + opt.levels[last] * SLOT.h;

    for (const run of RUNS) {
      const depth = runDepth(run);
      // d = distance out from the run's own wall
      const put = (kind, x0, x1, d0, d1, z0, z1) => wood.push({
        kind, run: run.id,
        ...(run.wall === 'south' ? box(x0, x1, d0, d1, z0, z1) : box(x0, x1, ROOM.y - d1, ROOM.y - d0, z0, z1)),
      });
      const pitch = (run.length - T) / run.bays;
      const west = run.sideWalls.includes('west'), east = run.sideWalls.includes('east');
      const end0 = west ? 0 : run.x0, end1 = east ? ROOM.x : run.x0 + run.length;  // shelf extents

      const postD = [depth - D];                                   // front row
      if (run.deep === 2) postD.push(WALL_GAP + SLOT.l + ROW_GAP / 2 - D / 2);  // middle row
      for (let f = west ? 1 : 0; f <= run.bays - (east ? 1 : 0); f++)
        for (const d of postD) {
          const x = run.x0 + f * pitch;
          put('post', x, x + T, d, d + D, 0, postH);
          cuts.push({ label: 'Post', len: postH });
        }

      for (let i = 1; i <= last; i++) {
        const z = railBottom[i], flat = isFlat(opt, i), h = flat ? T : D;
        // Rails are two bays long and butt over a post.
        for (let b = 0; b < run.bays; b += 2) {
          const first = b === 0, final = b + 2 >= run.bays;
          const x0 = first ? end0 : run.x0 + b * pitch + T / 2;
          const x1 = final ? end1 : run.x0 + (b + 2) * pitch + T / 2;
          const r0 = x0 + (first && west ? T : 0), r1 = x1 - (final && east ? T : 0);  // rails butt the side ledgers
          put('ledger', x0, x1, 0, T, z, z + h);
          cuts.push({ label: flat ? 'Top ledger, ripped to 1½" square' : 'Ledger', len: x1 - x0 });
          for (const d of postD) {
            if (flat) {
              put('rail', x0, x1, d, d + D, z, z + T);
              cuts.push({ label: 'Top rail, flat', len: x1 - x0 });
              continue;
            }
            put('rail', r0, r1, d - T, d, z, z + D);               // on the wall side of the post
            cuts.push({ label: 'Rail', len: r1 - r0 });
            hangers += (r0 > x0) + (r1 < x1);
          }
        }
        for (const x of [...(west ? [0] : []), ...(east ? [ROOM.x - T] : [])]) {
          if (flat) {
            // Too thin for hangers: rail ends rest on blocks standing on the shelf below, over its
            // side ledger. The ripped ledger fills in between the rails.
            let from = T;
            for (const d of [...postD].sort((a, b) => a - b)) {
              put('block', x, x + T, d, d + D, base[i - 1], z);
              cuts.push({ label: 'Block under top rail', len: z - base[i - 1] });
              put('ledger', x, x + T, from, d, z, z + T);
              cuts.push({ label: 'Top side ledger, ripped to 1½" square', len: d - from });
              from = d + D;
            }
            continue;
          }
          put('ledger', x, x + T, T, depth, z, z + D);
          cuts.push({ label: 'Side ledger', len: depth - T });
        }
        for (let x = end0; x < end1 - EPS; x += 48)
          put('deck', x, Math.min(x + 48, end1), 0, depth, z + h, z + h + dk.t);
      }

      for (let b = 0; b < run.bays; b++) for (let c = 0; c < run.cols; c++) {
        // Bay runs from leg to leg, or to the wall where there are no end legs.
        const atWall = opt.flatTop ? T : 0;  // blocks stand against the end walls
        const b0 = b === 0 && west ? atWall : run.x0 + b * pitch + T;
        const b1 = b === run.bays - 1 && east ? ROOM.x - atWall : run.x0 + (b + 1) * pitch;
        const gap = (b1 - b0 - run.cols * SLOT.w) / (run.cols + 1);
        const cx = b0 + gap + c * (SLOT.w + gap) + SLOT.w / 2;
        for (let r = 0; r < run.deep; r++) {
          const d = WALL_GAP + SLOT.l / 2 + r * (SLOT.l + ROW_GAP);
          const cy = run.wall === 'south' ? d : ROOM.y - d;
          opt.levels.forEach((n, level) => {
            for (let k = 0; k < n; k++)
              slots.push({ run: run.id, bay: b, col: b * run.cols + c, row: r, level, k, cx, cy, base: base[level] });
          });
        }
      }
    }

    // Slots are generated wall row first, bottom up, west to east: that is also the loading order.
    const aisle = { y0: runDepth(RUNS[0]), y1: ROOM.y - runDepth(RUNS[1]) };
    const stackTop = {};
    const tubs = slots.map((s, i) => {
      const brand = tub === 'mixed' ? ((s.col + s.row + s.k + s.level) % 2 ? 'hdx' : 'greenmade') : tub;
      const t = TUBS[brand], key = [s.run, s.col, s.row, s.level].join();
      const z = stackTop[key] ?? s.base;
      stackTop[key] = z + t.h;
      return { ...s, i, brand, at: { x: s.cx, y: s.cy, z },
        box: box(s.cx - t.w / 2, s.cx + t.w / 2, s.cy - t.l / 2, s.cy + t.l / 2, z, z + t.h) };
    });

    const model = { option, opt, deck: dk, wood, tubs, aisle, base, railBottom, postH, topOfTubs, cuts, hangers,
      runs: RUNS.map(r => ({ ...r, depth: runDepth(r) })) };
    model.cost = costOf(model);
    model.structure = structureOf(model);
    return model;
  }

  const boxAt = (tub, p) => {
    const t = TUBS[tub.brand];
    return box(p.x - t.w / 2, p.x + t.w / 2, p.y - t.l / 2, p.y + t.l / 2, p.z, p.z + t.h);
  };

  /** Way in: through the door at waist height, along the aisle, slide in raised, set down. */
  function path(model, tub) {
    const ay = (model.aisle.y0 + model.aisle.y1) / 2, dx = (DOOR.clear0 + DOOR.clear1) / 2 + 1;
    const { x, y, z } = tub.at, carry = 34, hi = z + LIFT;
    return [
      { x: dx, y: 160, z: carry }, { x: dx, y: ay, z: carry }, { x: dx, y: ay, z: hi },
      { x, y: ay, z: hi }, { x, y, z: hi }, { x, y, z },
    ];
  }

  /** Fixed things a tub could hit besides shelves and other tubs. */
  const FIXED = [
    { kind: 'south wall', ...box(-10, 190, -10, 0, 0, 100) },
    { kind: 'west wall', ...box(-10, 0, -10, 142, 0, 100) },
    { kind: 'east wall', ...box(180, 190, -10, 142, 0, 100) },
    { kind: 'north wall', ...box(-10, DOOR.clear0, 132, 138.75, 0, 100) },
    { kind: 'north wall', ...box(DOOR.clear1, 190, 132, 138.75, 0, 100) },
    { kind: 'door head', ...box(DOOR.clear0, DOOR.clear1, 132, 138.75, DOOR.height, 100) },
    { kind: 'ceiling', ...box(-10, 190, -10, 132, 85, 100) },
    { kind: 'floor', ...box(-10, 190, -10, 200, -10, 0) },
    { kind: 'open door', ...box(DOOR.clear0 - DOOR.slab, DOOR.clear0, 132 - 29.125, 132, 0, DOOR.height) },
  ];

  /** Every tub, every path segment, against everything already in place. Returns problems found. */
  function check(model) {
    const bad = [];
    model.tubs.forEach((tub, n) => {
      const p = path(model, tub);
      const solids = [...FIXED, ...model.wood, ...model.tubs.slice(0, n).map(t => ({ kind: `tub ${t.i + 1}`, ...t.box }))];
      for (let s = 1; s < p.length; s++) {
        const swept = sweep(boxAt(tub, p[s - 1]), boxAt(tub, p[s]));
        for (const o of solids) if (overlaps(swept, o)) bad.push(`tub ${tub.i + 1}, move ${s}: hits ${o.kind}`);
      }
    });
    for (const w of model.wood) {
      if (overlaps(w, KEEP_CLEAR)) bad.push(`${w.kind} is in the north wall clear zone`);
      for (const f of FIXED) if (overlaps(w, f)) bad.push(`${w.kind} hits ${f.kind}`);
    }
    model.wood.forEach((a, i) => model.wood.slice(i + 1).forEach(b => {
      const notch = [a.kind, b.kind].sort().join() === 'deck,post';  // lower decks are notched round posts
      if (!notch && overlaps(a, b)) bad.push(`${a.kind} overlaps ${b.kind}`);
    }));
    return bad;
  }

  /** Tubs that must come out before this one can: anything above it or in its way, repeated. */
  function blockers(model, tub) {
    const found = new Set(), queue = [tub];
    while (queue.length) {
      const t = queue.pop(), p = path(model, t);
      const way = [sweep(boxAt(t, p[5]), boxAt(t, p[4])), sweep(boxAt(t, p[4]), boxAt(t, p[3]))];
      for (const o of model.tubs)
        if (o !== tub && o !== t && !found.has(o) && way.some(w => overlaps(w, o.box))) { found.add(o); queue.push(o); }
    }
    return [...found];
  }

  function costOf(m) {
    const packed = packStuds(m.cuts), lines = [];
    const byStock = {};
    for (const b of packed.bins) (byStock[b.stock.name] ??= { name: b.stock.name, qty: 0, each: b.stock.price }).qty++;
    lines.push(...Object.values(byStock));

    // One sheet per 48" of south shelf, 8' grain front to back; the ~34" offcut is a north shelf piece.
    const shelves = m.opt.levels.length - 1;
    const south = Math.ceil(RUNS[0].length / 48), north = Math.ceil(RUNS[1].length / 48);
    const offcutFits = 96 - KERF - runDepth(RUNS[0]) >= runDepth(RUNS[1]);
    const sheets = shelves * (south + (offcutFits ? Math.max(0, north - south) : north));
    lines.push({ name: `${m.deck.name} 4×8`, qty: sheets, each: m.deck.price });

    for (const l of lines) l.total = l.qty * l.each;
    const subtotal = lines.reduce((s, l) => s + l.total, 0);

    const cutList = {};
    for (const c of m.cuts) {
      const k = c.label + c.len.toFixed(3);
      (cutList[k] ??= { label: c.label, len: c.len, qty: 0 }).qty++;
    }
    return { lines, subtotal, tax: subtotal * PRICES.tax, total: subtotal * (1 + PRICES.tax),
      cutList: Object.values(cutList), bins: packed.bins };
  }

  /**
   * Hand checks at TUB_LB per tub. Shelves are untreated Hem-Fir #2, base values from constants.js.
   * Pairs are [expected, high]; high allows for rails and deck running continuously over a leg.
   */
  function structureOf(m) {
    const E = 1300000, CONT = 1.25, tubPsf = TUB_LB / (SLOT.l * SLOT.w / 144);
    const span = Math.max(...RUNS.map(r => (r.length - T) / r.bays));
    const L = SLOT.l + ROW_GAP;                                       // deck span, rail to rail
    const rails = m.opt.levels.slice(1).map((n, k) => {
      const flat = isFlat(m.opt, k + 1), [b, d] = flat ? [D, T] : [T, D];
      const psf = n * tubPsf + m.deck.psf, w = psf * L / 144;         // lb per inch of rail
      const Fb = 850 * 1.5 * (flat ? 1.1 : 1);                        // CF for 2x4, Cfu when flat
      return { psf, bending: (w * span ** 2 / 8) / (b * d * d / 6) / Fb,
        deflection: 5 * w * span ** 4 / (384 * E * b * d ** 3 / 12) };
    });
    const psf = Math.max(...rails.map(r => r.psf)), wd = psf / 12;    // lb per inch, 12" strip

    // Interior south legs: tubs and deck shared between ledger, middle and front rails.
    const run = RUNS[0], depth = runDepth(run), shelves = rails.length;
    const up = m.opt.levels.slice(1).reduce((a, b) => a + b);
    const front = depth - D, middle = WALL_GAP + SLOT.l + ROW_GAP / 2 - D / 2;
    const at = [T / 2, middle - T / 2, front - T / 2], load = [0, 0, 0];
    const add = (d, w) => {
      const i = d > at[1] ? 1 : 0, f = (d - at[i]) / (at[i + 1] - at[i]);
      load[i] += w * (1 - f); load[i + 1] += w * f;
    };
    for (let r = 0; r < run.deep; r++) add(WALL_GAP + SLOT.l / 2 + r * (SLOT.l + ROW_GAP), up * run.cols * TUB_LB);
    for (let k = 0; k < 50; k++) add((k + 0.5) / 50 * depth, shelves * m.deck.psf * span * depth / 144 / 50);
    const PLF = 1.3, rail = shelves * PLF * span / 12, own = m.postH / 12 * PLF;
    const legs = {
      middle: [load[1] + rail + own, (load[1] + rail) * CONT * CONT + own],
      front: [load[2] + rail + own, (load[2] + rail) * CONT + own],
    };

    // Worst floor joist: 2x8 PT, 9' between beams (y 12" to 120" inside), carrying the middle and
    // front leg of one line by position alone, plus floor tubs. Ignores the subfloor spreading load.
    const legXs = [...new Set(m.wood.filter(w => w.kind === 'post' && w.run === 'S').map(w => (w.x0 + w.x1) / 2))];
    const share = 1 - Math.min(...legXs.map(joistOffset)) / 16;
    const S9 = 9, point = (w, a, x) => x < a ? w * (S9 - a) * x / S9 : w * a * (S9 - x) / S9;
    const capacity = 850 * 1.2 * 0.8 * 1.15 * 13.14 / 12;             // CF, incising, repetitive; ft-lb
    const joist = person => [0, 1].map(k => {
      let worst = 0;
      for (let x = 0; x <= S9; x += 0.05) {
        let M = 10 * 16 / 12 * x * (S9 - x) / 2;
        for (let y = 12; y < depth; y += 0.5) M += point(m.opt.levels[0] * tubPsf * 16 / 12 * 0.5 / 12, (y - 12) / 12, x);
        M += share * (point(legs.middle[k], (middle + D / 2 - 12) / 12, x) +
          point(legs.front[k], (front + D / 2 - 12) / 12, x)) + point(person * share, (75 - 12) / 12, x);
        worst = Math.max(worst, M);
      }
      return worst / capacity;
    });
    return {
      psf, railSpan: span,
      railBending: Math.max(...rails.map(r => r.bending)),
      railDeflection: Math.max(...rails.map(r => r.deflection)),
      deckBending: (wd * L ** 2 / 8) / m.deck.FbS,
      deckDeflection: 5 * wd * L ** 4 / (384 * m.deck.EI),
      legs, joist: joist(0), joistWithPerson: joist(200),
      floorPsf: m.opt.levels.reduce((a, b) => a + b) * tubPsf,
      floorLimit: 60,
      tubWeight: m.tubs.length * TUB_LB,
    };
  }

  return { ROOM, LAMINATE, TRUSS, TRUSS_Z, DOOR, JOISTS, JOIST_T, joistOffset, KEEP_CLEAR, TUBS, SLOT, TUB_LB, OPTIONS, DECKS, FIXED, LIFT,
    build, path, boxAt, check, blockers, overlaps, packStuds };
});
