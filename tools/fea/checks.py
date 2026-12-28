"""Load cases, NDS/APA checks per board, and joint forces."""
import numpy as np
from model import ShedModel, GEO, FL, MAT, CDX, T, D
from frame import VY, VZ, AX, TQ, MY, MZ

# ---------- allowable stresses, psi. constants.js where it has them; the rest from the 2018 NDS
# Supplement Table 4A row for Hem-Fir No. 2 (Fc-perp, Ft, Emin and the 2x4 size factors).
FCP, FT, EMIN = 405.0, 525.0, 470000.0
CF4_B, CF4_C, CFU4 = 1.5, 1.15, 1.1
FCP_OSB = 360.0                        # APA D510 bearing on the panel face
CREEP_WET, CREEP_DRY, CREEP_PANEL = 2.0, 1.5, 2.0   # NDS 3.5.2 (floor lumber installed wet); APA Table 7 Cc = 1/2
SDS = 1.25                             # top of seismic category D, FEMA P-2192 map legend
FP = 0.3 * SDS                         # ASCE 7-16 eq. 13.3-3 minimum, which governs at floor level
GH, GV = 0.7 * FP, 0.7 * 0.2 * SDS     # ASD level, sideways and vertical
PERSON = 200


def fb_allow(b):
    """Allowable bending: (about the strong axis, about the weak axis)."""
    if b['kind'] in ('joist', 'rim', 'beam'):
        cr = MAT['Cr'] if b['kind'] == 'joist' else 1.0
        F = MAT['Fb_base_psi'] * MAT['CF'][str(b['d'])] * MAT['Ci_Fb'] * cr
        return F, F
    if b['kind'] == 'strongback':
        return MAT['Fb_base_psi'] * MAT['CF']['5.5'], MAT['Fb_base_psi'] * MAT['CF']['5.5']
    F = (500 if b.get('ripped') else MAT['Fb_base_psi']) * CF4_B   # a ripped 2x4 loses its grade: use No. 3
    return F * (CFU4 if b['b'] > b['d'] else 1), F * (CFU4 if b['d'] > b['b'] else 1)


def column(b, CD, E=1.0):
    """Adjusted compression strength of a leg (NDS 3.7.1) and the two Euler stresses."""
    Fc = MAT['Fc_base_psi'] * CF4_C * CD
    z = b['braced']
    le = max(q - p for p, q in zip(z, z[1:]))
    FcE = [0.822 * EMIN * E / (le / d) ** 2 for d in (D, T)]
    r = min(FcE) / Fc
    c = 0.8
    a = (1 + r) / (2 * c)
    return Fc * (a - (a * a - r / c) ** 0.5), FcE


class Cases:
    """Solves every load case for one model and reduces it to per-board numbers."""

    def __init__(self, m, snow=True, persons=True, seismic=True, tub_lb=None, shelf_lb=None, top_lb=None):
        self.m, f = m, m.f
        self.cases = {}
        base = tub_lb or GEO['tubLb']
        top = len(m.lay['levels']) - 1
        W = lambda t: (top_lb if top_lb is not None and t['level'] == top else shelf_lb if shelf_lb is not None and t['level'] else base)
        mid = {r: n / 2 for r, n in m.lay['bays'].items()}
        near = lambda t: t['run'] == 'S' and abs(t['bay'] + 0.5 - mid['S']) < 1 or t['run'] == 'N' and t['bay'] == m.lay['bays']['N'] - 1
        self.dead = m.floor_dead() + m.shelf_dead() + (m.walls(10) * m.p['wall'])
        self.full = m.tubs(W)
        zero = f.vec()
        tw = m.tubs
        cols = [('all', 'All tubs', self.full, zero, 1.0, None),
                ('alt-a', 'Tubs in every other bay, starting at the west wall', tw(W, only=lambda t: t['bay'] % 2 == 0), zero, 1.0, None),
                ('alt-b', 'Tubs in the other bays', tw(W, only=lambda t: t['bay'] % 2 == 1), zero, 1.0, None),
                ('center', 'Tubs in the center bays only', tw(W, only=near), zero, 1.0, None),
                ('heavy', '60 lb tubs beside the center legs, 40 lb elsewhere',
                 tw(lambda t: W(t) * (1.5 if t['run'] == 'S' and abs(t['cx'] - 90) < 24 else 1)), zero, 1.0, None)]
        if persons:
            self.spots = self.person_spots()
            for x, y in self.spots:
                cols.append(('person', 'All tubs plus a 200 lb person, worst position', self.full, m.person(x, y, PERSON), 1.0, (x, y)))
        if snow:
            cols.append(('snow', 'All tubs plus roof snow', self.full, m.walls(20, wall=False), 1.15, None))
        LT = np.stack([self.dead + c[2] for c in cols], 1)
        TOT = LT + np.stack([c[3] for c in cols], 1)
        CD = [c[4] for c in cols]
        names = [(c[0], c[1], c[5]) for c in cols]
        if seismic:
            q = []
            for key, label, g in (('eq-e', 'Earthquake push east', (1, 0)), ('eq-w', 'Earthquake push west', (-1, 0)),
                                  ('eq-n', 'Earthquake push north', (0, 1)), ('eq-s', 'Earthquake push south', (0, -1))):
                g = tuple(GH * c for c in g)
                floorwall = m.floor_dead() + m.walls(10) * m.p['wall']
                for dead in (1 + GV, 0.6 - GV):
                    q.append(floorwall * dead + m.shelf_dead(g, dead) + m.tubs(W, g, dead))
                    names.append((key, label, None))
                    CD.append(1.6)
            TOT = np.concatenate([TOT, np.stack(q, 1)], 1)
            LT = np.concatenate([LT, np.stack(q, 1)], 1)
        self.names, self.CD, self.TOT = names, np.array(CD), TOT
        self.D, self.F, self.off = f.solve(TOT)
        same = np.abs(TOT - LT).max(0) == 0
        self.Dlt = self.D.copy()
        if (~same).any():
            self.Dlt[:, ~same] = f.solve(LT[:, ~same])[0]
        R = f.reactions(self.D, TOT)
        self.balance = float(np.abs(R[1::6].sum(0) + TOT[1::6].sum(0)).max() / np.abs(TOT[1::6].sum(0)).max())
        self.joint_balance = f.joint_balance(self.D, self.F, TOT)
        if max(self.balance, self.joint_balance) > 1e-6:
            raise RuntimeError(f'out of balance: reactions {self.balance:.1e}, joints {self.joint_balance:.1e}')
        self.keys = list(dict.fromkeys(n[0] for n in names))
        self.sel = {k: [i for i, n in enumerate(names) if n[0] == k] for k in self.keys}
        self.gravity = [i for i, n in enumerate(names) if not n[0].startswith('eq')]
        self.quake = [i for i, n in enumerate(names) if n[0].startswith('eq')]
        self.uz = lambda node: self.D[f.id[node] * 6 + 1]
        self.panel_setup()

    def person_spots(self):
        a = self.m.lay['aisle']
        xs = np.arange(6, 177, 8.0)
        out = [(x, y) for x in xs for y in np.linspace(a['y0'] + 6, a['y1'] - 6, 5)]
        north = max(w['x1'] for w in self.m.lay['wood'] if w['run'] == 'N') + 6
        return out + [(x, y) for x in xs if x > north for y in (103, 112, 121, 128)]

    # ---------- boards
    def moments(self, b):
        """Sagging-positive strong moments at each end of each member: (2n, cases)."""
        F = self.F[b['members']]
        return np.concatenate([-F[:, MZ], F[:, 6 + MZ]])

    def board(self, id):
        b, F = self.m.boards[id], self.F[self.m.boards[id]['members']]
        CD, r = self.CD, {}
        A, S1, S2 = b['b'] * b['d'], b['b'] * b['d'] ** 2 / 6, b['d'] * b['b'] ** 2 / 6
        if b['kind'] == 'post':
            S1, S2 = T * D * D / 6, D * T * T / 6                # y sway (deep way), x sway
            my, mx = [np.maximum(abs(F[:, k]), abs(F[:, 6 + k])) for k in (MY, MZ)]
            P = np.maximum(F[:, AX], 0)
            Fc, FcE = column(b, CD.max(), self.m.p['shelfE'])
            Fcs = np.array([column(b, c)[0] for c in CD])
            Fb = MAT['Fb_base_psi'] * CF4_B * CD
            fc = P / A
            u = (fc / Fcs) ** 2 + my / S1 / (Fb * (1 - np.minimum(fc / FcE[0], 0.95))) + mx / S2 / (Fb * (1 - np.minimum(fc / FcE[1], 0.95)))
            r['leg'] = u.max(0)
            foot = self.F[b['foot']][AX]
            r['bearing'] = np.maximum(foot, 0) / A / FCP_OSB
            V = np.maximum(abs(F[:, VY]), abs(F[:, VZ])).max(0)
            r['shear'] = 1.5 * V / A / (MAT['Fv_base_psi'] * CD)
            return {'ratios': r, 'P': np.maximum(foot, 0), 'M': np.maximum(my, mx).max(0), 'V': V}
        F1, F2 = fb_allow(b)
        M1 = np.maximum(abs(F[:, MZ]), abs(F[:, 6 + MZ]))
        M2 = np.maximum(abs(F[:, MY]), abs(F[:, 6 + MY]))
        ax = abs(F[:, AX]) / A / (FT * (1 if b['pt'] else CF4_B))
        s = 2.0 if b.get('sister') else 1.0                      # a full-length same-size sister takes half
        if b['kind'] in ('joist', 'rim', 'beam', 'strongback'):  # floor boards are modelled for vertical load only
            M2, ax = M2 * 0, ax * 0
        r['bending'] = ((M1 / S1 / F1 / s + M2 / S2 / F2 + ax) / CD).max(0)
        V = np.maximum(abs(F[:, VY]), abs(F[:, 6 + VY])).max(0)
        Fv = MAT['Fv_base_psi'] * (MAT['Ci_Fv'] if b['pt'] else 1)
        r['shear'] = 1.5 * V / A / Fv / CD / s
        out = {'ratios': r, 'M': M1.max(0), 'V': V}
        bear = self.bearing(id, b)
        if bear is not None:
            r['bearing'], out['R'] = bear
        sag = self.sag(id, b)
        if sag is not None:
            out['sag'], out['sagLimit'], out['sagSpan'] = sag
        return out

    def bearing(self, id, b):
        m, best = self.m, None

        def take(P, area):
            nonlocal best
            P = np.maximum(P, 0)
            q = (P / area / FCP, P)
            best = q if best is None else tuple(np.maximum(x, y) for x, y in zip(best, q))
        if b['kind'] == 'joist':
            for q, n, side in m.beam_links:
                if f'j{n}' == id:
                    take(self.F[q][AX], T * sum(FL['beamPlies']))
        elif b['kind'] == 'beam':
            R = self.beam_reactions(id)
            for v in R.values():
                take(v, sum(FL['beamPlies']) * 5.0)              # 5" long saddle, model/dimensions.scad
        else:
            for j in m.joints:
                if j['kind'] == 'rest' and (id == j['host'] or id in j['boards']):
                    take(self.F[j['member']][AX], T * T)
                if j['kind'] == 'top' and id in j['boards']:
                    n = len(j['boards'])
                    take(self.F[j['member']][AX] / n * (1.0 if n == 1 else 1.15), T * D / n)
        return best

    def beam_reactions(self, id):
        m, R = self.m, {}
        f, b = m.f, m.boards[id]
        for x in FL['supports']:
            k = int(np.argmin(abs(b['at'] - x)))
            tot = 0
            if k > 0:
                tot = tot + self.F[b['members'][k - 1]][6 + VY]
            if k < len(b['members']):
                tot = tot + self.F[b['members'][k]][VY]
            R[x] = tot
        return R

    def sag(self, id, b):
        m = self.m
        f = m.f
        nodes = [f.members[q]['i'] for q in b['members']] + [f.members[b['members'][-1]]['j']]
        ids = np.array([f.id[n] for n in nodes]) * 6 + 1
        at = np.asarray(b['at'])
        if b['kind'] == 'joist':
            sup, creep, lim = FL['beamY'], CREEP_WET, 240
        elif b['kind'] == 'beam':
            sup, creep, lim = FL['supports'], CREEP_WET, 240
        elif b['kind'] == 'rail':
            on = [j for j in m.joints if j['kind'] != 'screw' and id in j['boards']]
            sup = sorted({j['x'] for j in on} | ({at[-1]} if b['run'] == 'N' and at[-1] - max(j['x'] for j in on) > 6 else set()))
            creep, lim = CREEP_DRY, 240
        else:
            return None
        lt, tot = self.Dlt[ids], self.D[ids]
        d = creep * lt + (tot - lt)
        best, bl, bs = np.zeros(d.shape[1]), sup[1] - sup[0], None
        ratio = np.zeros(d.shape[1])
        span = np.zeros(d.shape[1])
        for a, c in zip(sup, sup[1:]):
            i, j = int(np.argmin(abs(at - a))), int(np.argmin(abs(at - c)))
            t = ((at[i:j + 1] - at[i]) / (at[j] - at[i]))[:, None]
            s = (-(d[i:j + 1] - (d[i] * (1 - t) + d[j] * t))).max(0)
            better = s / (c - a) > ratio
            ratio, span = np.where(better, s / (c - a), ratio), np.where(better, c - a, span)
            best = np.where(better, s, best)
        return best, span / lim, span

    # ---------- panels. Moments and shears are averaged over a 12" width, the width APA values are given for.
    def panel_setup(self):
        P = self.m.panels
        self.pq = np.array([p[0] for p in P])
        self.pw = np.array([p[3] for p in P])
        groups, self.avg = {}, [None] * len(P)
        for n, (q, board, axis, w, a, b) in enumerate(P):
            f = self.m.f
            ni, nj = f.m.nodes[f.members[q]['i']], f.m.nodes[f.members[q]['j']]
            ew = abs(ni.X - nj.X) > 1e-6
            groups.setdefault((board, ew, a if ew else b), []).append((-ni.Z if ew else ni.X, n))
        for g in groups.values():
            g.sort()
            c, ns = np.array([x for x, _ in g]), np.array([n for _, n in g])
            hi = np.cumsum(self.pw[ns])                       # strip edges, measured across the panel
            lo = hi - self.pw[ns]
            for k, n in enumerate(ns):
                m = (lo[k] + hi[k]) / 2
                a, b = m - 6, m + 6
                if a < 0:
                    a, b = 0, min(12, hi[-1])                 # keep a full foot at a panel edge
                elif b > hi[-1]:
                    a, b = max(0, hi[-1] - 12), hi[-1]
                part = np.clip(np.minimum(hi, b) - np.maximum(lo, a), 0, None)
                keep = part > 1e-9
                self.avg[n] = (ns[keep], (part / self.pw[ns])[keep][:, None], part.sum())
        self.pboard = np.array([p[1] for p in P])
        self.paxis = np.array([p[2] for p in P])

    def panel(self, id):
        s = self.m.sub if id == 'sub' else CDX
        idx = np.nonzero(self.pboard == id)[0]
        F = self.F[self.pq]
        out = {'bending': np.zeros(len(self.CD)), 'shear': np.zeros(len(self.CD))}
        peak = np.zeros(len(self.CD))
        M0, V0 = np.zeros(len(self.CD)), np.zeros(len(self.CD))
        for n in idx:
            (g, share, w), ax = self.avg[n], self.paxis[n]
            M = np.maximum(abs((share * F[g, MZ]).sum(0)), abs((share * F[g, 6 + MZ]).sum(0))) / w * 12
            V = abs((share * F[g, VY]).sum(0)) / w * 12
            out['bending'] = np.maximum(out['bending'], M / s['FbS'][ax] / self.CD)
            out['shear'] = np.maximum(out['shear'], V / s['Fs'][ax] / self.CD)
            peak = np.maximum(peak, abs(F[n, VY]) / self.pw[n] * 12 / s['Fs'][ax] / self.CD)
            M0, V0 = np.maximum(M0, M), np.maximum(V0, V)
        return {'ratios': out, 'M': M0, 'V': V0, 'peak': peak, **dict(zip(('sag', 'sagLimit', 'sagSpan'), self.panel_sag(id)))}

    def panel_sag(self, id):
        m = self.m
        ids = lambda N: np.vectorize(m.f.id.get)(N) * 6 + 1
        dz = lambda N: CREEP_PANEL * self.Dlt[ids(N)] + (self.D[ids(N)] - self.Dlt[ids(N)])
        if id == 'sub':
            at, sup, d, lim = m.gx, FL['joists'], dz(m.fn), 240
        else:
            b = m.boards[id]
            s = m.shelf[b['run'], b['level']]
            w = m.lay['wood'][int(id[1:])]
            keep = (s['gx'] >= w['x0'] - 1e-6) & (s['gx'] <= w['x1'] + 1e-6)
            d = dz(s['N'][keep]).transpose(1, 0, 2)
            at, lim = s['gy'], 180
            sup = sorted({round((q['y0'] + q['y1']) / 2, 3) for q in m.lay['wood'] if q['run'] == b['run'] and q['kind'] in ('rail', 'ledger')
                          and q['x1'] - q['x0'] > q['y1'] - q['y0'] and abs(max(q['z1'] for q in [q]) - w['z0']) < 1e-3})
        ratio = np.zeros(len(self.CD)); best = ratio.copy(); span = ratio.copy()
        for a, c in zip(sup, sup[1:]):
            i, j = int(np.argmin(abs(at - a))), int(np.argmin(abs(at - c)))
            t = ((at[i:j + 1] - at[i]) / (at[j] - at[i]))[:, None, None]
            s = (-(d[i:j + 1] - (d[i] * (1 - t) + d[j] * t))).max((0, 1))
            better = s / (c - a) > ratio
            ratio, span, best = np.where(better, s / (c - a), ratio), np.where(better, c - a, span), np.where(better, s, best)
        return best, span / lim, span

    # ---------- everything, reduced to the worst column of each case
    def results(self):
        res = {}
        for id, b in self.m.boards.items():
            r = self.panel(id) if b['kind'] == 'deck' else self.board(id)
            res[id] = self.reduce(r)
        res['sub'] = self.reduce(self.panel('sub'))
        return res

    def reduce(self, r):
        ks = list(r['ratios'])
        R = np.stack([r['ratios'][k] for k in ks])
        u, by = R.max(0), R.argmax(0)
        out = {}
        for key in self.keys:
            c = max(self.sel[key], key=lambda i: u[i])
            q = {'u': u[c], 'by': ks[by[c]], **{k: R[i, c] for i, k in enumerate(ks)}}
            for k in ('M', 'V', 'P', 'R', 'peak'):
                if k in r:
                    q[k] = r[k][c]
            if 'sag' in r and not key.startswith('eq'):
                s = max(self.sel[key], key=lambda i: r['sag'][i] / max(r['sagLimit'][i], 1e-9))
                q['sag'], q['sagU'] = r['sag'][s], r['sag'][s] / max(r['sagLimit'][s], 1e-9)
                q['sagLimit'] = r['sagLimit'][s]
            if self.names[c][2]:
                q['at'] = self.names[c][2]
            out[key] = q
        return out

    # ---------- joints
    def joints(self):
        """Forces at every joint: worst gravity column and worst earthquake column, in pounds."""
        m, f, out = self.m, self.m.f, []
        for j in m.joints:
            if j['kind'] == 'screw':
                i = f.id[j['node']] * 6
                k = m.p['k']
                dx, dz, dy = (k * self.D[i + n] for n in (0, 1, 2))
                RM = f.reactions(self.D, self.TOT)[i + (3 if j['along'] == 'x' else 5)] if not hasattr(self, '_R') else self._R[i + (3 if j['along'] == 'x' else 5)]
                if not hasattr(self, '_R'):
                    self._R = f.reactions(self.D, self.TOT)
                down, along, out_ = -dz, dx if j['along'] == 'x' else dy, dy if j['along'] == 'x' else dx
                pull = abs(RM) / 2.33 + abs(out_)                 # couple over 2/3 of a 3.5" ledger
                row = dict(kind='ledger to stud', boards=j['boards'], at=j['at'])
                shear = np.hypot(down, along)
            else:
                F = self.F[j['member']]
                if j['kind'] == 'side':
                    down, along, pull, name = abs(F[VY]), abs(F[VZ]), abs(F[AX]), 'rail to leg'
                else:
                    down, along, pull = F[AX], np.hypot(F[VY], F[VZ]), np.maximum(-F[AX], 0)
                    name = 'flat rail on leg' if j['kind'] == 'top' else 'on side ledger'
                shear = np.hypot(down, along) if j['kind'] == 'side' else along
                row = dict(kind=name, boards=j['boards'] + [j['host']], at=j['x'], y=j['y'])
            for tag, cols in (('gravity', self.gravity), ('quake', self.quake)):
                if cols:
                    row[tag] = dict(down=float(np.max(down[cols])), along=float(np.max(abs(along[cols]))),
                                    shear=float(np.max(shear[cols])), pull=float(np.max(pull[cols])))
            if j['kind'] == 'side' and len(j['boards']) > 1:
                ends = []
                for q in j['boards']:
                    b = m.boards[q]
                    e = 0 if abs(b['at'][0] - j['x']) < 0.01 else -1
                    ends.append(abs(self.F[b['members'][e]][VY + (0 if e == 0 else 6)][self.gravity]).max())
                row['perEnd'] = float(max(ends))
            out.append(row)
        return out


def screw_Z(dia_root, Fyb, ts, p, G=0.43):
    """NDS 12.3.1 single-shear yield limit for a wood screw under 1/4", both pieces Hem-Fir. Pounds, CD = 1."""
    Fe = 16600 * G ** 1.84
    KD = 2.2 if dia_root <= 0.17 else 10 * dia_root + 0.5
    d, lm, ls = dia_root, p, ts
    Rt = lm / ls
    k1 = ((1 + 2 * (1 + Rt + Rt ** 2) + Rt ** 2) ** 0.5 - (1 + Rt)) / 2
    k2 = -1 + (2 * 2 + 2 * Fyb * 3 * d ** 2 / (3 * Fe * lm ** 2)) ** 0.5
    k3 = -1 + (2 * 2 + 2 * Fyb * 3 * d ** 2 / (3 * Fe * ls ** 2)) ** 0.5
    return min(d * lm * Fe, d * ls * Fe, k1 * d * ls * Fe, k2 * d * lm * Fe / 3, k3 * d * ls * Fe / 3,
               d * d * (2 * Fe * Fyb / (3 * 2)) ** 0.5) / KD


def screw_W(dia, G=0.43):
    """NDS 12.2-2 wood screw withdrawal, lb per inch of thread, CD = 1."""
    return 2850 * G * G * dia
