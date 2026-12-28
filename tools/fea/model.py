"""Builds the shelf + floor frame for one layout from geometry.json, and its load vectors."""
import json
import os
import numpy as np
from frame import Frame, hat, lines, trib

HERE = os.path.dirname(os.path.abspath(__file__))
GEO = json.load(open(os.path.join(HERE, 'geometry.json')))
FL, MAT = GEO['floor'], GEO['material']
T, D = 1.5, 3.5                     # 2x4

# Panel values per foot of width, (strong axis, weak axis).
# AdvanTech 23/32" 24 o.c.: worked back from the bending, shear and L/360 rows of Huber's uniform load table
# (HUB 9118, based on ESR-1785) with APA's three-span formulas. Every span in the table gives the same answer.
SUBFLOOR = dict(t=0.75, EI=(384000, 155000), FbS=(1250, 710), Fs=(365, 365), Gt=93000)
# Any 24 o.c. OSB floor panel: APA D510 (2020) Table 9. Used as the low case.
GENERIC = dict(t=0.75, EI=(300000, 80500), FbS=(770, 385), Fs=(250, 250), Gt=93000)
# Shelf deck, 1/2" CDX 32/16, 3-ply: APA D510 Table 9.
CDX = dict(t=0.5, EI=(125000, 8100), FbS=(370, 92), Fs=(200, 345), Gt=27000, EA=(4.15e6, 3.6e6))

BASE = dict(
    h=4.0,               # target mesh, inches
    sub=1.0,             # subfloor bending stiffness multiplier
    panel='advantech',   # or 'generic'
    seam='hinge',        # T&G edges: 'hinge' shear only, 'fixed' fully continuous, 'gap' nothing passes
    k=20000.0,           # lb/in per screwed joint
    joistE=1.0, shelfE=1.0, deckE=1.0,
    joistEach=None,      # {joist index: E multiplier}
    joistJ=1.0,
    wall=1.0,            # share of wall + roof dead load standing on the joist tips
    legs=True,           # False: shelf legs replaced by nothing (used for unit load studies)
    fix=(),              # any of the names in FIXES
)
FIXES = {
    'runner': '2x4 on edge under each pair of south legs, front edge to back wall (legs cut 3.5" shorter)',
    'block': 'short 2x block under the subfloor beneath each south middle leg that misses a joist',
    'strongback': '2x6 on edge under the joists at midspan, screwed up into five joists',
    'blocking': 'solid 2x8 blocking between all joists at midspan',
    'sister': '2x8 sister on the joist under the center legs, beam to beam',
    'ledger': 'side ledgers run on to the next stud',
}
RIGID = 1e7


def rect(b, d):
    """A, I about the horizontal axis (depth d), I about the vertical axis, torsion constant."""
    s, l = min(b, d), max(b, d)
    return b * d, b * d ** 3 / 12, d * b ** 3 / 12, l * s ** 3 * (1 / 3 - 0.21 * s / l * (1 - (s / l) ** 4 / 12))


class ShedModel:
    def __init__(self, option, **over):
        self.p = {**BASE, **over}
        self.option, self.lay = option, GEO['layouts'][option]
        self.f = Frame()
        self.boards = {}                                   # id -> static info used by checks.py
        self.panels = []                                   # strip members with width, axis, panel id
        self.joints = []                                   # link members and ledger screws, for the joint list
        self._shelf_nodes()
        self._floor()
        self._shelves()
        self.f.assemble()

    # ---------- helpers
    def add_board(self, id, **info):
        self.boards[id] = {'members': [], **info}

    def run_member(self, board, nodes, sec, E, Efac=1.0, rel0='', rel1=''):
        """Chain of members through nodes, all one board. rel0/rel1 release the two ends."""
        A, Iv, Il, J = sec
        for n, (i, j) in enumerate(zip(nodes, nodes[1:])):
            q = self.f.member('board', i, j, E * A, E * Efac * Iv, E * Il, E / 16 * J,
                              rel0 if n == 0 else '', rel1 if n == len(nodes) - 2 else '', board=board)
            self.boards[board]['members'].append(q)

    def link(self, kind, i, j, L, k, rel_j='tlv', **info):
        """Stiff arm of length L whose end deflection under load has stiffness k; pinned at j."""
        EI = min(k, RIGID) * L ** 3 / 3
        q = self.f.member('link', i, j, min(k, RIGID) * L, EI, EI, EI, '', rel_j, **info)
        self.joints.append({'kind': kind, 'member': q, **info})
        return q

    # ---------- shelf geometry, read from the boxes
    def _shelf_nodes(self):
        W = self.lay['wood']
        mid = lambda w, a: (w[a + '0'] + w[a + '1']) / 2
        self.posts = [(i, w, mid(w, 'x'), mid(w, 'y')) for i, w in enumerate(W) if w['kind'] == 'post']
        self.side = [(i, w) for i, w in enumerate(W) if w['kind'] == 'ledger' and w['y1'] - w['y0'] > w['x1'] - w['x0']]
        s = {i for i, _ in self.side}
        self.long = [(i, w) for i, w in enumerate(W) if w['kind'] in ('rail', 'ledger') and i not in s]
        self.decks = [(i, w) for i, w in enumerate(W) if w['kind'] == 'deck']

    # ---------- floor
    def _floor(self):
        p, f, h = self.p, self.f, self.p['h']
        z = self.zf = -GEO['laminate'] - FL['thickness'] / 2
        half = FL['joistT'] / 2
        lx, hx, ly, hy = FL['x0'] + half, FL['x1'] - half, FL['y0'] + half, FL['y1'] - half
        seamsY = sorted({q['y0'] for q in FL['panels']} - {FL['y0']})
        # Butt joints are drawn 3/4" off the joist centers; as built they can only be nailed on them.
        snap = lambda x: min(FL['joists'], key=lambda j: abs(j - x))
        butt = [(snap(q['x0']), q['y0'], q['y1']) for q in FL['panels'] if q['x0'] > FL['x0'] + 1]
        joistMid = sum(FL['beamY']) / 2
        self.gx = gx = lines([*FL['joists'], *(x for *_, x, _ in self.posts), *FL['supports']], h, lx, hx)
        self.gy = gy = lines([*FL['beamY'], *seamsY, joistMid, *(y for *_, y in self.posts)], h, ly, hy)
        N = self.fn = np.array([[f.node('F', x, y, z) for y in gy] for x in gx])
        for n in N.flat:
            f.fix(n, 'xyZ')
        wx, wy = trib(gx, FL['x0'], FL['x1']), trib(gy, FL['y0'], FL['y1'])
        s = self.sub = SUBFLOOR if p['panel'] == 'advantech' else GENERIC
        GJ = s['Gt'] * s['t'] ** 2 / 6 * p['sub']
        near = lambda a, b: abs(a - b) < 1e-3
        for b, y in enumerate(gy):                          # east-west strips, strong axis
            seam = any(near(y, q) for q in seamsY)
            for a in range(len(gx) - 1):
                rel, width = ['', ''], wy[b]
                for e, x in ((0, gx[a]), (1, gx[a + 1])):
                    hit = [1 for (bx, y0, y1) in butt if near(bx, x) and y0 - 1e-3 <= y <= y1 + 1e-3]
                    if hit and not seam:
                        rel[e] = 'v'
                    elif hit:
                        width = wy[b] / 2                   # one of the two rows is cut here
                if p['seam'] == 'fixed':
                    rel, width = ['', ''], wy[b]
                q = f.member('strip', N[a, b], N[a + 1, b], 1e6, p['sub'] * s['EI'][0] / 12 * width, 1e6, GJ * width, *rel)
                self.panels.append((q, 'sub', 0, wy[b] if width == wy[b] else width, a, b))
        for a, x in enumerate(gx):                          # north-south strips, weak axis
            for b in range(len(gy) - 1):
                r0 = 'tv' if any(near(gy[b], q) for q in seamsY) else ''
                r1 = 'tv' if any(near(gy[b + 1], q) for q in seamsY) else ''
                if p['seam'] == 'gap' and r0:
                    continue
                if p['seam'] == 'fixed':
                    r0 = r1 = ''
                q = f.member('strip', N[a, b], N[a, b + 1], 1e6, p['sub'] * s['EI'][1] / 12 * wx[a], 1e6, GJ * wx[a], r0, r1)
                self.panels.append((q, 'sub', 1, wx[a], a, b))

        E = MAT['E_base_psi'] * MAT['Ci_E']
        sec = rect(FL['joistT'], FL['joistH'])
        self.jx = [int(np.argmin(abs(gx - x))) for x in FL['joists']]
        centerX = np.mean([x for i, w, x, y in self.posts if w['run'] == 'S'])
        self.center = int(np.argmin([abs(x - centerX) for x in FL['joists']]))
        for n, a in enumerate(self.jx):
            e = p['joistE'] * (p['joistEach'] or {}).get(n, 1.0)
            self.add_board(f'j{n}', kind='joist', name=f'Joist {n + 1} from the west', b=FL['joistT'], d=FL['joistH'],
                           pt=True, axis='y', at=gy, x=FL['joists'][n])
            nodes = N[a]
            if 'sister' in p['fix'] and n == self.center:
                A, Iv, Il, J = sec
                self.boards[f'j{n}']['sister'] = True
                for b in range(len(gy) - 1):
                    k = 2.0 if FL['beamY'][0] - 1e-3 <= gy[b] < FL['beamY'][1] - 1e-3 else 1.0
                    self.boards[f'j{n}']['members'].append(
                        f.member('board', nodes[b], nodes[b + 1], E * A, E * e * k * Iv, E * Il, E / 16 * J, board=f'j{n}'))
            else:
                self.run_member(f'j{n}', nodes, (sec[0], sec[1], sec[2], sec[3] * p['joistJ']), E, e)
        for side, b in (('south', 0), ('north', len(gy) - 1)):
            self.add_board(f'rim-{side}', kind='rim', name=f'{side.title()} rim joist', b=FL['rimT'], d=FL['joistH'],
                           pt=True, axis='x', at=gx)
            self.run_member(f'rim-{side}', N[:, b], sec, E, p['joistE'])

        # Beams: supports from below, joists sit on top. Blocks over the beams keep the joists from rolling.
        bw, bh = sum(FL['beamPlies']), FL['beamH']
        zb = z - FL['joistH'] / 2 - bh / 2
        self.beam_links = []
        for side, y in zip(('south', 'north'), FL['beamY']):
            b = int(np.argmin(abs(gy - y)))
            xs = lines([*FL['joists'], *FL['supports']], 99, lx, hx)
            nodes = [f.node('B', x, y, zb) for x in xs]
            id = f'beam-{side}'
            self.add_board(id, kind='beam', name=f'{side.title()} floor beam', b=bw, d=bh, pt=True, axis='x', at=xs)
            self.run_member(id, nodes, rect(bw, bh), E, p['joistE'])
            for x, n in zip(xs, nodes):
                f.fix(n, 'xyXZ' + ('z' if any(near(x, s) for s in FL['supports']) else ''))
            for n, a in enumerate(self.jx):
                f.fix(N[a, b], 'Y')
                i = nodes[int(np.argmin(abs(xs - FL['joists'][n])))]
                q = f.member('link', i, N[a, b], RIGID * 8, 1e6, 1e6, 1e6, 'lv', 'lvt', board=f'j{n}')
                self.beam_links.append((q, n, side))

        ym = int(np.argmin(abs(gy - joistMid)))
        if 'blocking' in p['fix']:
            for n in range(len(self.jx) - 1):
                seg = N[self.jx[n]:self.jx[n + 1] + 1, ym]
                for i, j in zip(seg, seg[1:]):              # toe-nailed ends: a tenth of solid 2x8 stiffness
                    f.member('fix', i, j, 1, 0.1 * E * sec[1], 1, 1)
        if 'strongback' in p['fix']:
            A, Iv, Il, J = rect(1.5, 5.5)
            five = [n for n in range(self.center - 2, self.center + 3)]
            zs = z - FL['joistH'] / 2 - 2.75
            nodes = [f.node('SB', FL['joists'][n], joistMid, zs) for n in five]
            self.add_board('strongback', kind='strongback', name='Strongback', b=1.5, d=5.5, pt=False, axis='x', at=np.array([FL['joists'][n] for n in five]))
            self.run_member('strongback', nodes, (A, Iv, Il, J), MAT['E_base_psi'])
            for q, n in zip(nodes, five):
                f.fix(q, 'xyXZ')
                f.member('link', q, N[self.jx[n], ym], RIGID, 1e6, 1e6, 1e6, 'lv', 'lvt')
        south = [(x, y) for _, w, x, y in self.posts if w['run'] == 'S']
        self.runner, self.runner_nodes = [], {}             # rests on the laminate: pushes, never pulls
        if 'runner' in p['fix']:
            A, Iv, Il, J = rect(T, D)
            e = MAT['E_base_psi'] * p['shelfE']
            for x in sorted({x for x, _ in south}):
                a = int(np.argmin(abs(gx - x)))
                bs = [b for b in range(len(gy)) if 0 <= gy[b] <= max(y for _, y in south) + 2.1]
                nd = [f.node('R', x, gy[b], -0.4) for b in bs]
                for b, n in zip(bs, nd):
                    self.runner_nodes[a, b] = n
                    for d in 'xyYZ':
                        f.spring(n, d, 1e4)
                    self.runner.append((a, f.member('foot', N[a, b], n, 2e5, 1e4, 1e4, 1e4, 'lv', 'lv', foot=True)))
                for i, j in zip(nd, nd[1:]):
                    f.member('fix', i, j, e * A, e * Iv, e * Il, e / 16 * J)
        if 'block' in p['fix']:
            for x, y in south:
                near_j = min(abs(x - j) for j in FL['joists'])
                if near_j < 1.5 or y > 40:
                    continue
                b, a = int(np.argmin(abs(gy - y))), int(np.argmin(abs(gx - x)))
                lo, hi = max(j for j in self.jx if j < a), min(j for j in self.jx if j > a)
                for q in range(lo, hi):
                    f.member('fix', N[q, b], N[q + 1, b], 1, T * D ** 3 / 12 * E, 1, 1, 'tv' if q == lo else '', 'tv' if q == hi - 1 else '')

    # ---------- shelves
    def _shelves(self):
        p, f, W = self.p, self.f, self.lay['wood']
        E = MAT['E_base_psi'] * p['shelfE']
        k = p['k']
        near = lambda a, b, t=1e-3: abs(a - b) < t
        studsFor = {'S': GEO['studs']['south'], 'N': GEO['studs']['north']}

        shelves = {}
        for i, w in self.long:
            shelves.setdefault((w['run'], round(w['z0'], 3)), []).append((i, w))
        yc = lambda w: (w['y0'] + w['y1']) / 2
        self.shelf = {}
        post_nodes = {i: {0.0} for i, *_ in self.posts}
        side_nodes = {i: set() for i, _ in self.side}
        joins = []
        for (run, z0), boards in shelves.items():
            top = max(w['z1'] for _, w in boards)
            zc = (z0 + top) / 2
            decks = [(i, w) for i, w in self.decks if w['run'] == run and near(w['z0'], top)]
            level = sorted({z for r, z in shelves if r == run}).index(z0) + 1
            sides = [(i, w) for i, w in self.side if w['run'] == run and near(w['z1'], z0)]
            x0, x1 = min(w['x0'] for _, w in decks), max(w['x1'] for _, w in decks)
            y0, y1 = decks[0][1]['y0'], decks[0][1]['y1']
            sx = [(w['x0'] + w['x1']) / 2 for _, w in sides]
            lo, hi = [min([x0, *[s for s in sx if near(s, x0, 2)]], key=lambda v: -v),
                      max([x1, *[s for s in sx if near(s, x1, 2)]], key=lambda v: -v)]
            lo = next((s for s in sx if near(s, x0, 2)), x0)
            hi = next((s for s in sx if near(s, x1, 2)), x1)
            studs = [s for s in studsFor[run] if lo - 1e-6 <= s <= hi + 1e-6]
            seams = [w['x0'] for _, w in decks if w['x0'] > x0 + 1]
            px = [x for i, w, x, y in self.posts if w['run'] == run]
            gx = lines([*px, *studs, *[s + e for s in seams for e in (-1, 1)]], p['h'], lo, hi)
            gx = np.array([x for x in gx if not any(near(x, s, 0.99) for s in seams)])
            rows = sorted({round(yc(w), 3) for _, w in boards})
            wallY = min(rows) if run == 'S' else max(rows)
            gy = lines(rows, p['h'], min(rows) if run == 'S' else y0, max(rows) if run == 'N' else y1)
            tag = f'{run}{level}'
            N = np.array([[f.node(tag, x, y, zc) for y in gy] for x in gx])
            self.shelf[run, level] = dict(gx=gx, gy=gy, N=N, z=zc, top=top + CDX['t'], y0=y0, y1=y1, x0=x0, x1=x1)

            # Deck strips. Face grain runs front to back, so the strong axis is y. Pieces do not touch each other.
            s, wy = CDX, trib(gy, y0, y1)
            for i, w in decks:
                self.add_board(f'w{i}', kind='deck', name=f'Shelf {level} deck', run=run, level=level)
            piece = lambda x: next(i for i, w in decks if w['x0'] - 1e-6 <= x <= w['x1'] + 1e-6)
            wx = np.zeros(len(gx))
            for i, w in decks:
                sel = [a for a, x in enumerate(gx) if piece(x) == i]
                wx[sel] = trib(gx[sel], w['x0'], w['x1'])
            GJ = s['Gt'] * s['t'] ** 2 / 6 * p['deckE']
            for a in range(len(gx)):
                for b in range(len(gy)):
                    if a + 1 < len(gx) and piece(gx[a]) == piece(gx[a + 1]):
                        L = gx[a + 1] - gx[a]
                        q = f.member('strip', N[a, b], N[a + 1, b], s['EA'][1] / 12 * wy[b], p['deckE'] * s['EI'][1] / 12 * wy[b],
                                     s['Gt'] * wy[b] * L ** 2 / 6, GJ * wy[b])
                        self.panels.append((q, f'w{piece(gx[a])}', 1, wy[b], a, b))
                    if b + 1 < len(gy):
                        L = gy[b + 1] - gy[b]
                        q = f.member('strip', N[a, b], N[a, b + 1], s['EA'][0] / 12 * wx[a], p['deckE'] * s['EI'][0] / 12 * wx[a],
                                     s['Gt'] * wx[a] * L ** 2 / 6, GJ * wx[a])
                        self.panels.append((q, f'w{piece(gx[a])}', 0, wx[a], a, b))

            for i, w in boards:
                b = int(np.argmin(abs(gy - yc(w))))
                sel = [a for a, x in enumerate(gx) if w['x0'] - 1e-6 <= x <= w['x1'] + 1e-6]
                back = near(yc(w), wallY)
                name = ('Back ledger' if back else ('Front rail' if (b >= len(gy) - 3) == (run == 'S') or run == 'N' else 'Middle rail'))
                self.add_board(f'w{i}', kind=w['kind'], name=f'{name}, shelf {level}', b=w['y1'] - w['y0'], d=w['z1'] - w['z0'],
                               pt=False, axis='x', at=gx[sel], run=run, level=level, ripped=back and w['z1'] - w['z0'] < 2, back=back)
                # Boards that butt over the same post or stud share a node but not a moment.
                cut = lambda x: any(o is not w and near(yc(o), yc(w)) and near(x, e, 0.01) for _, o in boards for e in (o['x0'], o['x1']))
                self.run_member(f'w{i}', list(N[sel, b]), rect(w['y1'] - w['y0'], w['z1'] - w['z0']), E, 1.0,
                                'lv' if cut(gx[sel[0]]) else '', 'lv' if cut(gx[sel[-1]]) else '')
                if back:
                    for a in sel:
                        if any(near(gx[a], s) for s in studs):
                            self.ledger_screw(N[a, b], f'w{i}', 'x', gx[a], k)
                else:
                    for pi, pw, x, y in self.posts:
                        if pw['run'] != run or not (w['x0'] - 1e-6 <= x <= w['x1'] + 1e-6):
                            continue
                        a = int(np.argmin(abs(gx - x)))
                        if near(pw['z1'], w['z0']) and near(y, yc(w)):
                            joins.append(('top', pi, z0, N[a, b], zc - z0, x, y, f'w{i}'))
                            post_nodes[pi].add(round(z0, 3))
                        elif near(pw['y0'], w['y1']) or near(pw['y1'], w['y0']):
                            zp = zc - 0.02                  # clear of the deck nodes the arm passes
                            joins.append(('side', pi, zp, N[a, b], abs(y - yc(w)), x, y, f'w{i}'))
                            post_nodes[pi].add(round(zp, 3))
                for si, sw in sides:                        # board ends standing on a side ledger
                    s = (sw['x0'] + sw['x1']) / 2
                    if w['x0'] - 1e-6 <= s <= w['x1'] + 1e-6:
                        a = int(np.argmin(abs(gx - s)))
                        joins.append(('rest', si, (sw['z0'] + sw['z1']) / 2, N[a, b], zc - (sw['z0'] + sw['z1']) / 2, s, yc(w), f'w{i}'))
                        side_nodes[si].add(round(yc(w), 3))

        levels = {r: len({z for q, z in shelves if q == r}) for r in ('S', 'N')}
        for i, w, *_ in self.posts:
            if len(post_nodes[i]) != levels[w['run']] + 1:
                raise ValueError(f'post w{i} does not carry a rail at every shelf')

        self.side_grid = {}
        for i, w in self.side:
            x, z = (w['x0'] + w['x1']) / 2, (w['z0'] + w['z1']) / 2
            studs = [s for s in GEO['studs']['side'] if w['y0'] - 1e-6 <= s <= w['y1'] + 1e-6]
            y0, y1 = w['y0'], w['y1']
            if 'ledger' in p['fix']:                        # carry the ledger on to the next stud
                y0, y1 = (y0, min(s for s in GEO['studs']['side'] if s > w['y1']) + 0.75) if w['run'] == 'S' else \
                         (max(s for s in GEO['studs']['side'] if s < w['y0']) - 0.75, y1)
                studs = [s for s in GEO['studs']['side'] if y0 <= s <= y1]
            gy = lines([*side_nodes[i], *studs], 8, min([*side_nodes[i], *studs]), max([*side_nodes[i], *studs]))
            nodes = [f.node(f'L{i}', x, y, z) for y in gy]
            self.add_board(f'w{i}', kind='ledger', name=f'{"West" if x < 90 else "East"} side ledger', b=T, d=D, pt=False,
                           axis='y', at=gy, run=w['run'], x=x, side=True)
            self.run_member(f'w{i}', nodes, rect(T, D), E)
            self.side_grid[i] = dict(zip(gy, nodes))
            for y, n in zip(gy, nodes):
                if any(near(y, s) for s in studs):
                    self.ledger_screw(n, f'w{i}', 'y', y, k)

        self.post_grid = {}
        for i, w, x, y in self.posts:
            zs = lines([*post_nodes[i], w['z1']], 12, 0, w['z1'])
            nodes = [f.node(f'P{i}', x, y, z) for z in zs]
            self.add_board(f'w{i}', kind='post', name='Leg', b=T, d=D, pt=False, axis='z', at=zs, run=w['run'], x=x, y=y,
                           braced=sorted(post_nodes[i]))
            A, Iv, Il, J = w and (T * D, D * T ** 3 / 12, T * D ** 3 / 12, rect(T, D)[3])
            self.run_member(f'w{i}', nodes, (A, Iv, Il, J), E)
            self.post_grid[i] = {round(z, 3): n for z, n in zip(zs, nodes)}
            # Foot on the laminate: pushes, never pulls, and friction holds it sideways. The faint springs only hold a leg that has lifted.
            at = int(np.argmin(abs(self.gx - x))), int(np.argmin(abs(self.gy - y)))
            fn = self.runner_nodes.get(at, self.fn[at])
            f.spring(nodes[0], 'x', 50.0), f.spring(nodes[0], 'y', 50.0), f.spring(nodes[0], 'Z', 50.0)
            q = f.member('foot', fn, nodes[0], 5e5, 1e4, 1e4, 1e4, '', 'lv', foot=True, board=f'w{i}')
            self.boards[f'w{i}']['foot'] = q

        for kind, host, z, node, L, x, y, board in joins:
            if kind == 'rest':
                n = self.side_grid[host][round(y, 3)] if round(y, 3) in self.side_grid[host] else self.side_grid[host][min(self.side_grid[host], key=lambda v: abs(v - y))]
                kk = RIGID
            else:
                n, kk = self.post_grid[host][round(z, 3)], (k if kind == 'side' else RIGID)
            if any(j['kind'] == kind and j['node'] == node for j in self.joints if 'node' in j):
                next(j for j in self.joints if j.get('node') == node)['boards'].append(board)
                continue                                    # two rail ends on one post share one link
            self.link(kind, n, node, L, kk, node=node, host=f'w{host}', boards=[board], x=x, y=y, z=z)

    def ledger_screw(self, node, board, along, at, k):
        f = self.f
        for d in 'xyz':
            f.spring(node, d, k)
        f.fix(node, 'X' if along == 'x' else 'Y')          # screw couple keeps the ledger from rolling off the wall
        self.joints.append({'kind': 'screw', 'node': node, 'boards': [board], 'along': along, 'at': at})

    # ---------- loads. Each returns a load vector; forces are pounds, down is negative.
    def patch(self, P, where, x, y, sx, sy, axis='z', tilt=None):
        """P spread over an sx by sy patch centered at x, y on the floor or a shelf.

        tilt=(ex, ey) moves the center of pressure without ever pulling up (linear, then triangular).
        """
        g = dict(gx=self.gx, gy=self.gy, N=self.fn) if where == 'floor' else self.shelf[where]

        def dens(c, s, e):
            if abs(e) < 1e-9:
                return None
            L = 3 * (s / 2 - abs(e)) if abs(e) > s / 6 else None
            if L is None:
                return lambda t: 1 + 12 * e * (t - c) / s ** 2
            return lambda t: np.maximum(0, 1 - ((c + s / 2 - t) if e > 0 else (t - c + s / 2)) / L)
        ex, ey = tilt or (0, 0)
        wx = hat(g['gx'], x - sx / 2, x + sx / 2, dens(x, sx, ex))
        wy = hat(g['gy'], y - sy / 2, y + sy / 2, dens(y, sy, ey))
        v = self.f.vec()
        for a in np.nonzero(wx)[0]:
            for b in np.nonzero(wy)[0]:
                v[self.f.dof(g['N'][a, b], axis)] += P * wx[a] * wy[b]
        return v

    def tubs(self, weight, g=(0, 0), dead=1.0, only=None):
        """weight(tub) -> lb. g: sideways push as a share of weight, layout x and y, on the shelf tubs only."""
        s, v, groups = GEO['slot'], self.f.vec(), {}
        for t in self.lay['tubs']:
            w = weight(t)
            if w and (only is None or only(t)):
                q = groups.setdefault((t['run'], t['level'], t['cx'], t['cy']), [0, 0])
                q[0] += w
                q[1] += w * (t['k'] + 0.5) * s['h']
        for (run, level, x, y), (w, wz) in groups.items():
            where = (run, level) if level else 'floor'
            if not level or g == (0, 0):
                v += self.patch(-w * dead, where, x, y, s['w'], s['l'])
                continue
            h = wz / w
            lim = 0.49                                     # past this a tub stack is already tipping
            e = [np.clip(c * h / dead, -lim * d, lim * d) for c, d in zip(g, (s['w'], s['l']))]
            v += self.patch(-w * dead, where, x, y, s['w'], s['l'], tilt=e)
            for c, a in zip(g, 'xy'):
                if c:                                      # layout +y is PyNite -Z
                    v += self.patch(w * c * (1 if a == 'x' else -1), where, x, y, s['w'], s['l'], axis=a)
        return v

    def shelf_dead(self, g=(0, 0), dead=1.0):
        v, plf = self.f.vec(), 1.3 / 12                    # 2x4, same weight as the hand check
        for (run, level), s in self.shelf.items():
            wx, wy = hat(s['gx'], s['x0'], s['x1']), hat(s['gy'], s['y0'], s['y1'])
            P = self.lay['deck']['psf'] / 144 * (s['x1'] - s['x0']) * (s['y1'] - s['y0'])
            for a in range(len(wx)):
                for b in range(len(wy)):
                    q = P * wx[a] * wy[b]
                    n = s['N'][a, b]
                    v[self.f.dof(n, 'z')] -= q * dead
                    v[self.f.dof(n, 'x')] += q * g[0]
                    v[self.f.dof(n, 'y')] -= q * g[1]
        for id, b in self.boards.items():
            if id[0] != 'w' or b['kind'] == 'deck':
                continue
            for q in b['members']:
                m = self.f.members[q]
                L = np.linalg.norm(self.f.T[q][0, :3]) and self.f.m.members[f'M{q}'].L()
                for n in (m['i'], m['j']):
                    w = plf * L / 2 * b['b'] * b['d'] / (T * D)
                    v[self.f.dof(n, 'z')] -= w * dead
                    v[self.f.dof(n, 'x')] += w * g[0]
                    v[self.f.dof(n, 'y')] -= w * g[1]
        return v

    def floor_dead(self):
        psf = GEO['loads']['deadLoad_psf']
        lx, ly = FL['x1'] - FL['x0'], FL['y1'] - FL['y0']
        return self.patch(-psf / 144 * lx * ly, 'floor', FL['x0'] + lx / 2, FL['y0'] + ly / 2, lx, ly)

    def walls(self, roof_psf, wall=True):
        """Wall and roof line loads at the wall centerlines. North/south walls carry the trusses."""
        d = FL['wallDepth'] / 2
        lx, ly = FL['x1'] - FL['x0'], FL['y1'] - FL['y0']
        plf = (GEO['loads']['wallHeight_in'] / 12 * GEO['loads']['wallWeight_psf'] if wall else 0)
        eave, gable = GEO['loads']['roofTributary_in'] / 12 * roof_psf, 2 * roof_psf   # gable: 1' overhang + half a 2' bay
        v = self.f.vec()
        for y in (FL['y0'] + d, FL['y1'] - d):
            v += self.patch(-(plf + eave) / 12 * lx, 'floor', FL['x0'] + lx / 2, y, lx, 1)
        for x in (FL['x0'] + d, FL['x1'] - d):
            v += self.patch(-(plf + gable) / 12 * (ly - 4 * d), 'floor', x, FL['y0'] + ly / 2, 1, ly - 4 * d)
        return v

    def person(self, x, y, lb=200):
        return self.patch(-lb, 'floor', x, y, 12, 12)      # two feet on about a square foot
