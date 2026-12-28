/**
 * Storage shelf options: tub count, clip check, structure and lumber cost.
 *
 *   node tools/shelves.js                  # compare all options
 *   node tools/shelves.js --deck=adv34     # 3/4" AdvanTech instead of 1/2" CDX
 *
 * The interactive 3D version is shelf-viewer.html; both use tools/shelf-layout.js.
 */
const S = require('./shelf-layout');

const args = Object.fromEntries(process.argv.slice(2).map(a => a.replace(/^--/, '').split('=')));
const deck = args.deck || 'cdx12';
if (!S.DECKS[deck]) {
  console.error(`Unknown deck "${deck}". Use one of: ${Object.keys(S.DECKS).join(', ')}`);
  process.exit(1);
}
const usd = n => '$' + n.toFixed(2);
let failed = false;

// Prove the checker can fail: shove a tub 3" into a post, and another 3" into its neighbour.
for (const [col, dx, hit] of [[2, -3, 'post'], [1, -3, 'tub']]) {
  const m = S.build(), t = m.tubs.find(t => t.run === 'S' && t.col === col && t.row === 1);
  t.at.x += dx;
  if (!S.check(m).some(b => b.startsWith(`tub ${t.i + 1},`) && b.includes(`hits ${hit}`))) {
    console.error(`Clip checker self-test FAILED (${hit})`);
    process.exit(1);
  }
}

for (const option of Object.keys(S.OPTIONS)) {
  const m = S.build({ option, deck }), s = m.structure;
  console.log(`\n=== ${m.opt.name} ===`);
  console.log(`Tubs: ${m.tubs.length} (${s.tubWeight} lb)   aisle ${(m.aisle.y1 - m.aisle.y0).toFixed(1)}"   headroom above top tubs ${(S.ROOM.z - m.topOfTubs).toFixed(1)}"`);
  for (const tub of ['greenmade', 'hdx', 'mixed']) {
    const bad = S.check(S.build({ option, tub, deck }));
    if (bad.length) failed = true;
    console.log(`Clip check, ${tub}: ${bad.length ? 'FAIL' : 'clear'}`);
    [...new Set(bad)].slice(0, 5).forEach(b => console.log('   ' + b));
  }
  const worst = Math.max(...m.tubs.map(t => S.blockers(m, t).length));
  console.log(`Worst tub to reach: move ${worst} others first`);
  console.log(`Shelf load ${s.psf.toFixed(0)} psf | rail ${(s.railBending * 100).toFixed(0)}% bending, ${s.railDeflection.toFixed(2)}" sag | deck ${(s.deckBending * 100).toFixed(0)}% bending, ${s.deckDeflection.toFixed(2)}" sag`);
  const pct = r => r.map(v => (v * 100).toFixed(0)).join('-') + '%';
  console.log(`South middle leg ${s.legs.middle.map(Math.round).join('-')} lb | center joist ${pct(s.joist)} tubs only, ${pct(s.joistWithPerson)} with a 200 lb person over it`);
  if (m.opt.note) console.log(`NOTE: ${m.opt.note}`);
  console.log(`Floor under stacks ${s.floorPsf.toFixed(0)} psf of ${s.floorLimit} psf design`);
  for (const l of m.cost.lines) console.log(`  ${String(l.qty).padStart(3)} × ${l.name.padEnd(26)} @ ${usd(l.each).padStart(6)}  ${usd(l.total).padStart(8)}`);
  console.log(`  Total with 10.4% tax: ${usd(m.cost.total)} (${usd(m.cost.total / m.tubs.length)} per tub), hangers and screws not included`);
  console.log(`  Not priced: ${m.hangers} 2×4 joist hangers (rail to side ledger) and screws`);
  console.log('  Cuts: ' + m.cost.cutList.map(c => `${c.qty} ${c.label.toLowerCase()} @ ${c.len.toFixed(2)}"`).join(', '));
}
process.exit(failed ? 1 : 0);
