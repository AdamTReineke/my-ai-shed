"""Thin layer over PyNite: named nodes, orthotropic panel strips, one-way feet, many load vectors.

PyNite supplies the elements, releases, springs and global stiffness matrix. The reduced matrix is
factored once per contact state so hundreds of load vectors (a person at each floor position) are
cheap. validate.py checks this route against PyNite's own analyze().

Layout axes (x east, y north, z up) map to PyNite (X, Y up, Z) = (x, z, -y).
Degrees of freedom per node, layout names: ux, uz (up), -uy, then rotations about the same axes.
"""
import numpy as np
from Pynite import FEModel3D, Analysis
from scipy.sparse import csc_matrix
from scipy.sparse.linalg import splu

# Local end-force slots for horizontal members: strong (vertical) bending is Fy/Mz, lateral is Fz/My.
AX, VY, VZ, TQ, MY, MZ = range(6)


class Frame:
    def __init__(self):
        self.m = FEModel3D()
        self.m.add_material('unit', 1.0, 1.0, 0.0, 0.0)   # sections below carry EA, EI and GJ directly
        self.nodes, self.members, self.feet, self.sections = {}, [], [], {}
        self.m.add_load_combo('C', {'C': 1.0})

    def node(self, level, x, y, z):
        key = (level, round(x, 3), round(y, 3), round(z, 3))
        if key not in self.nodes:
            name = f'N{len(self.nodes)}'
            self.m.add_node(name, x, z, -y)
            self.nodes[key] = name
        return self.nodes[key]

    def member(self, group, i, j, EA, EIv, EIl, GJ, rel_i='', rel_j='', foot=False, **info):
        """rel_*: letters of released end moments: t torsion, l lateral, v vertical."""
        key = tuple(float(f'{v:.6g}') for v in (EA, EIl, EIv, GJ))
        if key not in self.sections:
            self.sections[key] = f'S{len(self.sections)}'
            self.m.add_section(self.sections[key], *key)
        name = f'M{len(self.members)}'
        self.m.add_member(name, i, j, 'unit', self.sections[key], comp_only=foot)
        if rel_i or rel_j:
            self.m.def_releases(name, Rxi='t' in rel_i, Ryi='l' in rel_i, Rzi='v' in rel_i,
                                Rxj='t' in rel_j, Ryj='l' in rel_j, Rzj='v' in rel_j)
        if foot:
            self.feet.append(len(self.members))
        self.members.append({'group': group, 'i': i, 'j': j, **info})
        return len(self.members) - 1

    def fix(self, node, dofs):
        """dofs: any of x y z (translations) and X Y Z (rotations), layout axes. Adds to what is there."""
        n = self.m.nodes[node]
        for c, a in {'x': 'DX', 'z': 'DY', 'y': 'DZ', 'X': 'RX', 'Z': 'RY', 'Y': 'RZ'}.items():
            if c in dofs:
                setattr(n, f'support_{a}', True)

    def spring(self, node, dof, k):
        self.m.def_support_spring(node, {'x': 'DX', 'z': 'DY', 'y': 'DZ', 'X': 'RX', 'Z': 'RY', 'Y': 'RZ'}[dof], k)

    # ---------- solve
    def assemble(self):
        m = self.m
        Analysis._prepare_model(m)
        self.id = {n: m.nodes[n].ID for n in m.nodes}
        self.ndof = 6 * len(self.id)
        fixed = np.zeros(self.ndof, bool)
        self.springs = []
        for name, i in self.id.items():
            n = m.nodes[name]
            for k, d in enumerate(('DX', 'DY', 'DZ', 'RX', 'RY', 'RZ')):
                fixed[6 * i + k] = getattr(n, f'support_{d}')
                s = getattr(n, f'spring_{d}')
                if s[0] is not None:
                    self.springs.append((6 * i + k, float(s[0])))
        self.fixed, self.free = np.where(fixed)[0], np.where(~fixed)[0]
        mem = list(m.members.values())
        # PyNite splits a member at any node lying on its line, joining things that only pass each other.
        split = [n for n, e in m.members.items() if len(e.sub_members) != 1]
        if split:
            q = self.members[int(split[0][1:])]
            raise ValueError(f'{len(split)} members run through unrelated nodes, first: {q}')
        self.k = np.array([e.ke() for e in mem], float).reshape(-1, 12, 12)
        self.T = np.array([e.T() for e in mem], float)
        ij = np.array([[self.id[q['i']], self.id[q['j']]] for q in self.members])
        self.dofs = (6 * ij[:, :, None] + np.arange(6)).reshape(-1, 12)
        self.Kfull = csc_matrix(m.Ke('C', check_stability=False, sparse=True))
        self.lu = {}

    def _factor(self, off):
        if off not in self.lu:
            K = self.Kfull.tolil(copy=True) if off else self.Kfull
            for e in off:                              # take a lifted foot out of the structure
                d = self.dofs[e]
                K[np.ix_(d, d)] = K[np.ix_(d, d)].toarray() - self.T[e].T @ self.k[e] @ self.T[e]
            K = csc_matrix(K)
            self.lu[off] = (K, splu(K[self.free][:, self.free]))
        return self.lu[off]

    def solve(self, P):
        """P: (ndof, n). Returns D, member end forces (n_members, 12, n) and the lifted feet per column."""
        P = P.reshape(self.ndof, -1)
        D, off = np.zeros_like(P), [()] * P.shape[1]
        todo = list(range(P.shape[1]))
        for _ in range(40):
            for state in {off[c] for c in todo}:
                cols = [c for c in todo if off[c] == state]
                K, lu = self._factor(state)
                b = P[np.ix_(self.free, cols)]
                d = lu.solve(b)
                D[np.ix_(self.free, cols)] = d + lu.solve(b - K[self.free][:, self.free] @ d)   # one refinement step
            nxt = []
            for c in todo:
                lifted = tuple(e for e in self.feet if self._foot_gap(e, D[:, c]) > 1e-9)
                if lifted != off[c]:
                    off[c] = lifted
                    nxt.append(c)
            todo = nxt
            if not todo:
                break
        else:
            raise RuntimeError('foot contact did not settle')
        F = np.einsum('eij,ejk,ekc->eic', self.k, self.T, D[self.dofs], optimize=True)
        for c, o in enumerate(off):
            F[list(o), :, c] = 0
        return D, F, off

    def joint_balance(self, D, F, P):
        """Largest out-of-balance force at any free node, from member end forces alone, over the largest load sum."""
        P = P.reshape(self.ndof, -1)
        g = np.einsum('eji,ejc->eic', self.T, F)
        tot = np.zeros_like(P)
        np.add.at(tot, self.dofs.reshape(-1), g.reshape(-1, P.shape[1]))
        for d, k in self.springs:
            tot[d] += k * D[d]
        r = np.abs(tot - P)[self.free]
        return float(r.max() / np.abs(P).sum(0).max())

    def _foot_gap(self, e, d):
        i, j = self.dofs[e][1], self.dofs[e][7]        # foot is vertical: i on the floor, j on the leg
        return d[j] - d[i]

    def reactions(self, D, P):
        P = P.reshape(self.ndof, -1)
        R = {}
        r = self.Kfull @ D - P
        out = np.zeros_like(P)
        out[self.fixed] = r[self.fixed]
        for dof, k in self.springs:
            out[dof] -= k * D[dof]
        return out

    # ---------- loads
    def vec(self):
        return np.zeros(self.ndof)

    def dof(self, node, axis):
        return 6 * self.id[node] + {'x': 0, 'z': 1, 'y': 2}[axis]


def hat(grid, a, b, density=None, n=400):
    """Consistent nodal shares of a line load over [a, b] on a sorted 1D grid. Sums to 1.

    density(t) gives a non-uniform pressure over the patch. Load beyond the grid goes to the end node.
    """
    t = a + (np.arange(n) + 0.5) / n * (b - a)
    p = np.ones(n) if density is None else np.asarray(density(t), float)
    p = p / p.sum()
    tc = np.clip(t, grid[0], grid[-1])
    k = np.clip(np.searchsorted(grid, tc, side='right') - 1, 0, len(grid) - 2)
    f = (tc - grid[k]) / (grid[k + 1] - grid[k])
    return np.bincount(k, p * (1 - f), len(grid)) + np.bincount(k + 1, p * f, len(grid))


def lines(points, h, lo, hi):
    """Grid lines through every required point, filled in to spacing h or less."""
    pts = sorted({round(p, 3) for p in points if lo - 1e-6 <= p <= hi + 1e-6} | {round(lo, 3), round(hi, 3)})
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = max(1, int(np.ceil((b - a) / h - 1e-6)))
        out += [a + (b - a) * i / n for i in range(1, n + 1)]
    return np.round(np.array(out), 3)


def trib(grid, lo=None, hi=None):
    """Tributary width of each grid line."""
    mid = (grid[1:] + grid[:-1]) / 2
    lo, hi = grid[0] if lo is None else lo, grid[-1] if hi is None else hi
    return np.diff(np.concatenate([[lo], mid, [hi]]))
