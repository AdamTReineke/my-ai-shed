"""Runs every layout, load case, uncertain input and fix, and writes the results.

    node tools/fea/export.js
    tools/fea/.venv/bin/python tools/fea/run.py             # all four layouts
    tools/fea/.venv/bin/python tools/fea/run.py 3+2         # only these; others are kept from the last run

Writes results/shelf-analysis.json (everything) and results/shelf-analysis.js (the part shelf-viewer.html
loads with a script tag, so the page works from disk).
"""
import os
for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
    os.environ.setdefault(v, '1')
import json
import sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from model import ShedModel, GEO, FL, HERE, FIXES
from checks import Cases, FP, SDS, GH, GV, screw_Z, screw_W
from frame import MZ

OUT = os.path.join(HERE, 'results')

# name: (label, model overrides, {strength multiplier by board kind}, Cases overrides)
VARIANTS = {
    'subfloor-soft': ('Subfloor half as stiff (long-term creep)', dict(sub=0.5)),
    'subfloor-stiff': ('Subfloor twice as stiff', dict(sub=2.0)),
    'generic': ('Subfloor only as strong and stiff as any 24 o.c. OSB', dict(panel='generic')),
    'seam-gap': ('T&G seams pass nothing', dict(seam='gap')),
    'seam-fixed': ('All subfloor seams fully continuous', dict(seam='fixed')),
    'joints-soft': ('Screwed joints 4x softer (5,000 lb/in)', dict(k=5e3)),
    'joints-stiff': ('Screwed joints near rigid', dict(k=1e6)),
    'joists-soft': ('All floor lumber 20% softer', dict(joistE=0.8)),
    'joists-stiff': ('All floor lumber 20% stiffer', dict(joistE=1.2)),
    'joist-odd': ('Joists nearest the legs 30% stiff, their neighbors 20% soft', 'odd'),
    'shelf-soft': ('Shelf lumber 20% softer', dict(shelfE=0.8)),
    'shelf-stiff': ('Shelf lumber 20% stiffer', dict(shelfE=1.2)),
    'walls-none': ('No wall or roof weight on the joist tips (as in the hand check)', dict(wall=0.0)),
    'walls-heavy': ('Walls and roof 50% heavier', dict(wall=1.5)),
}
FIX_RUNS = {                    # name: (model overrides, tub weight overrides)
    'runner': (dict(fix=('runner',)), {}),
    'light': ({}, dict(shelf_lb=25)),
    'light-top': ({}, dict(top_lb=25)),
    'block': (dict(fix=('block',)), {}),
    'blocking': (dict(fix=('blocking',)), {}),
    'strongback': (dict(fix=('strongback',)), {}),
    'sister': (dict(fix=('sister',)), {}),
    'ledger': (dict(fix=('ledger',)), {}),
}


def clean(o, nd=4):
    if isinstance(o, dict):
        return {k: clean(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v, nd) for v in o]
    if isinstance(o, (float, np.floating)):
        return float(f'{o:.{nd}g}')
    return int(o) if isinstance(o, np.integer) else o


def odd_joists(option):
    near = {int(np.argmin([abs(j - (w['x0'] + w['x1']) / 2) for j in FL['joists']]))
            for w in GEO['layouts'][option]['wood'] if w['kind'] == 'post' and w['run'] == 'S'}
    return dict(joistEach={n: 1.3 if n in near else 0.8 for n in range(13)})


def headline(m, r):
    """The handful of numbers compared between runs."""
    kinds = lambda k: m.boards.get(k, {}).get('kind')
    grav = [k for k in next(iter(r.values())) if not k.startswith('eq')]
    top = lambda want, case, key='u': float(max(v[case][key] for k, v in r.items() if kinds(k) in want and key in v[case]))
    out = {}
    for case in ('all', 'heavy', 'person'):
        if case not in grav:
            continue
        out[case] = dict(centerJoist=float(r[f'j{m.center}'][case]['bending']), centerJoistShear=float(r[f'j{m.center}'][case]['shear']),
                         worstJoist=top(('joist',), case), beam=top(('beam',), case),
                         subfloor=float(r['sub'][case]['u']), subfloorBending=float(r['sub'][case]['bending']),
                         rail=top(('rail',), case), deck=top(('deck',), case), leg=top(('post',), case, 'P'),
                         joistSag=top(('joist',), case, 'sagU'), railSag=top(('rail',), case, 'sagU'), deckSag=top(('deck',), case, 'sagU'),
                         sideLedger=float(max(v[case]['u'] for k, v in r.items() if m.boards.get(k, {}).get('side'))))
    return out


def sag_moment(m, F, n, col=0):
    """Largest sagging moment in joist n for one load column, in-lb."""
    q = m.boards[f'j{n}']['members']
    return float(max((-F[q, MZ, col]).max(), F[q, 6 + MZ, col].max()))


def sharing(option, **over):
    """Where the center legs' load goes. Puts the legs' own loads on the bare floor and reads each joist."""
    m = ShedModel(option, **over)
    c = Cases(m, persons=False, snow=False, seismic=False)
    v = m.f.vec()
    ids = [(i, x, y) for i, w, x, y in m.posts if w['run'] == 'S' and abs(x - 90) < 5]
    feet = [float(c.F[m.boards[f'w{i}']['foot'], 0, 0]) for i, *_ in ids]
    for (i, x, y), P in zip(ids, feet):
        v += m.patch(-P, 'floor', x, y, 0.01, 0.01)
    D, F, _ = m.f.solve(v)
    M = np.array([sag_moment(m, F, n) for n in range(len(m.jx))])
    # The same legs standing on one joist by themselves, simple span beam to beam.
    y0, y1 = FL['beamY']
    alone = lambda q, y: max(sum(P * ((y1 - a) * (y - y0) if y < a else (a - y0) * (y1 - y)) / (y1 - y0) for P, a in q) for y in [y])
    legs = [(P, y) for (i, x, y), P in zip(ids, feet)]
    ys = np.linspace(y0, y1, 217)
    solo = max(alone(legs, y) for y in ys)
    p = m.f.solve(m.person(float(FL['joists'][m.center]), 75.0))[1]
    soloP = max(alone([(200.0, 75.0)], y) for y in ys)
    return dict(feet=feet, kept=float(M[m.center] / solo), neighbors=[float(M[m.center + k] / solo) for k in (-2, -1, 1, 2)],
                personKept=sag_moment(m, p, m.center) / soloP, center=m.center)


def steps(option):
    """Walks from the hand check to the full model for the center joist, tubs only."""
    hand = GEO['layouts'][option]['hand']
    out = [('Hand check, low to high', hand['joist'][0], hand['joist'][1])]
    for label, over in (('Frame model with a limp subfloor and no wall weight (no sharing)', dict(sub=0.01, wall=0.0)),
                        ('Subfloor stiffness turned on', dict(wall=0.0)),
                        ('Weight of walls and roof on the overhangs', {})):
        m = ShedModel(option, **over)
        c = Cases(m, persons=False, snow=False, seismic=False)
        b = m.boards[f'j{m.center}']
        cap = 850 * 1.2 * 0.8 * 1.15 * b['b'] * b['d'] ** 2 / 6
        out.append((label, sag_moment(m, c.F, m.center) / cap, None))
    return out


def fit(option, gap=0.125):
    """Change in leg load if the center pair is cut 1/8" long (or, with opposite sign, short). Linear."""
    m = ShedModel(option)
    f, v, N0 = m.f, m.f.vec(), {}
    for i, w, x, y in m.posts:
        if w['run'] == 'S' and abs(x - 90) < 5:
            q = m.boards[f'w{i}']['foot']
            N0[i] = float(f.k[q][0, 0]) * gap
            v[f.dofs[q][1]] -= N0[i]
            v[f.dofs[q][7]] += N0[i]
    base = Cases(m, persons=False, snow=False, seismic=False)
    D = f._factor(())[1].solve(v[f.free])
    full = np.zeros(f.ndof)
    full[f.free] = D
    out = []
    for i, w, x, y in m.posts:
        q = m.boards[f'w{i}']['foot']
        dN = N0.get(i, 0) + float((f.k[q] @ f.T[q] @ full[f.dofs[q]])[0])
        out.append(dict(x=x, y=y, run=w['run'], load=float(base.F[q, 0, 0]), change=dN))
    return out


def framing():
    """Boxes for the floor boards, in the same form as shelf-layout.js wood, so the viewer can draw them."""
    top = -GEO['laminate'] - FL['thickness']
    mid, t, bw = top - FL['joistH'], FL['joistT'], sum(FL['beamPlies'])
    box = lambda *v: dict(zip(('x0', 'x1', 'y0', 'y1', 'z0', 'z1'), v))
    out = {f'j{n}': box(x - t / 2, x + t / 2, FL['y0'] + FL['rimT'], FL['y1'] - FL['rimT'], mid, top) for n, x in enumerate(FL['joists'])}
    for side, y0, y1 in (('south', FL['y0'], FL['y0'] + FL['rimT']), ('north', FL['y1'] - FL['rimT'], FL['y1'])):
        out[f'rim-{side}'] = box(FL['x0'], FL['x1'], y0, y1, mid, top)
    for side, y in zip(('south', 'north'), FL['beamY']):
        out[f'beam-{side}'] = box(FL['x0'], FL['x1'], y - bw / 2, y + bw / 2, mid - FL['beamH'], mid)
    out['sub'] = box(FL['x0'], FL['x1'], FL['y0'], FL['y1'], top, top + FL['thickness'])
    return out


def job(spec):
    kind, option, name = spec
    if kind == 'main':
        m = ShedModel(option)
        c = Cases(m)
        r = c.results()
        loads = {}
        for i, w, x, y in m.posts:
            q = c.F[m.boards[f'w{i}']['foot']]
            loads[f'w{i}'] = dict(x=x, y=y, run=w['run'], **{k: float(q[0][c.sel[k]].max()) for k in c.keys},
                                  **{n: float((np.hypot(q[1], q[2]) / np.maximum(q[0], 1e-9))[cols].max())
                                     for n, cols in (('slide', c.gravity), ('slideQuake', c.quake))})
        piers = {s: {str(x): float(max(v[c.sel['snow']])) for x, v in c.beam_reactions(f'beam-{s}').items()} for s in ('south', 'north')}
        boards = {k: dict(name=b['name'], kind=b['kind']) for k, b in m.boards.items()} | {'sub': dict(name='Subfloor', kind='subfloor')}
        return dict(key=m.lay['key'], name=m.lay['name'], center=m.center, boards=boards,
                    cases={k: next(n[1] for n in c.names if n[0] == k) for k in c.keys},
                    results=r, joints=c.joints(), legs=loads, piers=piers, headline=headline(m, r),
                    balance=dict(reactions=c.balance, joints=c.joint_balance), lifted=sorted({c.names[i][0] for i, o in enumerate(c.off) if o}),
                    shelfPush=float(np.abs(c.TOT[0::6, c.sel['eq-e'][0]].sum())))
    if kind == 'variant':
        label, over = VARIANTS[name]
        over = odd_joists(option) if over == 'odd' else over
        m = ShedModel(option, **over)
        return dict(label=label, **headline(m, Cases(m, snow=False, seismic=False).results()))
    if kind == 'fix':
        over, cs = FIX_RUNS[name]
        m = ShedModel(option, **over)
        return headline(m, Cases(m, snow=False, seismic=False, **cs).results())
    if kind == 'sharing':
        return sharing(option, **{'base': {}, 'soft': dict(sub=0.5, seam='gap'), 'stiff': dict(sub=2.0, seam='fixed'), 'none': dict(sub=0.01)}[name])
    return {'steps': steps, 'fit': fit}[kind](option)


def main():
    want = sys.argv[1:] or list(GEO['layouts'])
    path = os.path.join(OUT, 'shelf-analysis.json')
    data = json.load(open(path)) if os.path.exists(path) else {'layouts': {}}
    jobs = [('main', o, '') for o in want]
    jobs += [('steps', o, '') for o in want] + [('fit', o, '') for o in want]
    jobs += [('sharing', o, s) for o in want for s in ('base', 'soft', 'stiff', 'none')]
    jobs += [('variant', o, v) for o in want for v in VARIANTS] + [('fix', o, v) for o in want for v in FIX_RUNS]
    with ProcessPoolExecutor(min(len(jobs), max(1, (os.cpu_count() or 2) // 2))) as pool:
        done = dict(zip(jobs, pool.map(job, jobs)))
    for o in want:
        L = done['main', o, '']
        L['steps'], L['fit'] = done['steps', o, ''], done['fit', o, '']
        for kind, names in (('sharing', ('base', 'soft', 'stiff', 'none')), ('variant', VARIANTS), ('fix', FIX_RUNS)):
            L[kind] = {n: done[kind, o, n] for n in names}
        data['layouts'][o] = clean(L)
    data['seismic'] = clean(dict(SDS=SDS, Fp=FP, sideways=GH, vertical=GV))
    data['screws'] = clean(dict(z10=screw_Z(0.152, 80000, 1.5, 1.5), w10=screw_W(0.19)))
    data['layouts'] = {o: data['layouts'][o] for o in GEO['layouts'] if o in data['layouts']}
    stale = [o for o, L in data['layouts'].items() if L['key'] != GEO['layouts'][o]['key']]
    if stale:
        raise SystemExit(f'Results for {stale} came from an older drawing; run them again')
    os.makedirs(OUT, exist_ok=True)
    json.dump(data, open(path, 'w'), indent=1)
    page = {o: {k: L[k] for k in ('key', 'cases', 'boards', 'legs')} | {'results': {
        b: {c: {k: v for k, v in q.items() if k != 'peak'} for c, q in cs.items()} for b, cs in L['results'].items()}}
        for o, L in data['layouts'].items()}
    with open(os.path.join(OUT, 'shelf-analysis.js'), 'w') as f:
        f.write('// Generated by tools/fea/run.py. Loaded by shelf-viewer.html.\nwindow.SHELF_ANALYSIS = ' + json.dumps({'framing': framing(), 'layouts': page}, separators=(',', ':')) + ';\n')
    for o in want:
        L = data['layouts'][o]
        print(f"\n=== {L['name']} ===  balance {L['balance']}, feet that lift: {L['lifted'] or 'none'}, shelf push {L['shelfPush']} lb")
        for c, h in L['headline'].items():
            print(f'  {c:7}', h)
        print('  steps  ', L['steps'])
        print('  sharing', {k: (v['kept'], v['neighbors'], v['personKept']) for k, v in L['sharing'].items()})
        print('  piers  ', L['piers'])
        for g in ('variant', 'fix'):
            for n, h in L[g].items():
                a, p = h['all'], h['person']
                print(f"  {n:15} joist {a['centerJoist']:.2f} worst {a['worstJoist']:.2f} person {p['worstJoist']:.2f} | subfloor {a['subfloor']:.2f} | rail {a['rail']:.2f} deck {a['deck']:.2f} side {a['sideLedger']:.2f} | leg {a['leg']:.0f} | sag {a['joistSag']:.2f} {a['deckSag']:.2f}")
        print('  fit    ', [(q['run'], q['x'], q['y'], round(q['load']), round(q['change'])) for q in L['fit']])


if __name__ == '__main__':
    main()
