"""Checks the solver against textbook answers before any shelf result is believed.

    tools/fea/.venv/bin/python tools/fea/validate.py        # prints the table, writes validation.json
"""
import os
for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):          # one core per worker process
    os.environ.setdefault(v, '1')
import json
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from frame import Frame, VY, MZ, lines, trib, hat
from model import ShedModel, SUBFLOOR, HERE
from checks import Cases

rows = []


def check(name, got, want, tol=0.01, unit=''):
    err = abs(got - want) / abs(want) if want else abs(got)
    rows.append(dict(name=name, model=float(got), exact=float(want), error=float(err), limit=tol, ok=bool(err <= tol), unit=unit))
    print(f'{"ok  " if err <= tol else "FAIL"} {name:66} {got:12.5g} {want:12.5g} {err * 100:7.3f}%')


def beam(length, supports, EI, load, n=36, hinge=None):
    """Horizontal beam with point supports; load(x grid) -> nodal forces down."""
    f, xs = Frame(), lines([*supports, *([hinge] if hinge else [])], length / n, 0, length)
    nd = [f.node('b', x, 0, 0) for x in xs]
    for k, (i, j) in enumerate(zip(nd, nd[1:])):
        at = lambda q: hinge is not None and abs(q - hinge) < 1e-6
        f.member('b', i, j, 1e7, EI, EI, 1e6, 'v' if at(xs[k]) else '', '')
    for x, a in zip(xs, nd):
        f.fix(a, 'yXZ' + ('x' if x == 0 else '') + ('z' if any(abs(x - s) < 1e-6 for s in supports) else ''))
    f.assemble()
    P = f.vec()
    for a, q in zip(nd, load(xs)):
        P[f.dof(a, 'z')] -= q
    D, F, _ = f.solve(P)
    R = f.reactions(D, P)
    z = np.array([D[f.id[a] * 6 + 1, 0] for a in nd])
    M = np.concatenate([[-F[0, MZ, 0]], F[:, 6 + MZ, 0]])
    return xs, -z, M, np.array([R[f.id[a] * 6 + 1, 0] for a in nd])


def plate(a, b, Dx, Dy, GJ, n, point=False, q=1.0):
    """Simply supported a x b plate as strips. Returns center deflection under q (or a center point load q)."""
    f = Frame()
    gx, gy = np.linspace(0, a, n + 1), np.linspace(0, b, n + 1)
    N = [[f.node('p', x, y, 0) for y in gy] for x in gx]
    wx, wy = trib(gx), trib(gy)
    for i in range(n + 1):
        for j in range(n + 1):
            if i < n:
                f.member('s', N[i][j], N[i + 1][j], 1e6, Dx * wy[j], 1e6, GJ * wy[j])
            if j < n:
                f.member('s', N[i][j], N[i][j + 1], 1e6, Dy * wx[i], 1e6, GJ * wx[i])
            f.fix(N[i][j], 'xyZ' + ('z' if i in (0, n) or j in (0, n) else ''))
    f.assemble()
    P = f.vec()
    for i in range(n + 1):
        for j in range(n + 1):
            P[f.dof(N[i][j], 'z')] -= 0 if point else q * wx[i] * wy[j]
    if point:
        P[f.dof(N[n // 2][n // 2], 'z')] -= q
    return -f.solve(P)[0][f.dof(N[n // 2][n // 2], 'z'), 0]


def navier(a, b, Dx, Dy, H, point=False, q=1.0, terms=399):
    m = np.arange(1, terms, 2)[:, None]
    n = np.arange(1, terms, 2)[None, :]
    k = np.pi ** 4 * (Dx * m ** 4 / a ** 4 + 2 * H * m ** 2 * n ** 2 / (a * a * b * b) + Dy * n ** 4 / b ** 4)
    s = np.sin(m * np.pi / 2) * np.sin(n * np.pi / 2)
    return float((4 * q / (a * b) / k).sum() if point else (16 * q / (np.pi ** 2 * m * n) / k * s).sum())


MESHES = [(opt, h) for opt in ('3+2', '2+2+1') for h in (8.0, 6.0, 4.0, 3.0, 2.0)]


def mesh_run(job):
    opt, h = job
    m = ShedModel(opt, h=h)
    c = Cases(m, persons=False)
    r = c.results()
    kind = lambda k: m.boards.get(k, {}).get('kind')
    top = lambda want, key: float(max(v['all'][key] for k, v in r.items() if kind(k) == want))
    mid, sub = r[f'j{m.center}']['all'], r['sub']['all']
    return dict(nodes=len(m.f.nodes), reactions=c.balance, joints=c.joint_balance,
                centerJoist=float(mid['bending']), centerJoistShear=float(mid['shear']), worstJoist=top('joist', 'u'),
                rail=top('rail', 'bending'), deck=top('deck', 'bending'), leg=top('post', 'P'),
                subfloorBending=float(sub['bending']), subfloorShear=float(sub['shear']), subfloorPeak=float(sub['peak']))


def main():
    meshes = ProcessPoolExecutor(min(len(MESHES), max(1, (os.cpu_count() or 2) // 2)))
    running = meshes.map(mesh_run, MESHES)                     # runs beside the textbook checks
    L, EI, w = 108.0, 1.235e6 * 47.63, 5.0
    udl = lambda xs: w * trib(xs)
    xs, z, M, R = beam(L, [0, L], EI, udl)
    check('Simple beam, even load: midspan sag', z.max(), 5 * w * L ** 4 / (384 * EI), unit='in')
    check('Simple beam, even load: midspan moment', M.max(), w * L ** 2 / 8, unit='in-lb')
    xs, z, M, R = beam(L, [0, L], EI, lambda xs: 200.0 * (abs(xs - L / 2) < 1e-6))
    check('Simple beam, 200 lb at midspan: sag', z.max(), 200 * L ** 3 / (48 * EI), unit='in')
    check('Simple beam, 200 lb at midspan: moment', M.max(), 200 * L / 4, unit='in-lb')
    xs, z, M, R = beam(168.0, [0, 84, 168], EI, udl)
    check('Two-span beam: center reaction', R.max(), 1.25 * w * 84, unit='lb')
    check('Two-span beam: moment over center support', -M.min(), w * 84 ** 2 / 8, unit='in-lb')
    c = 18.0
    xs, z, M, R = beam(L + 2 * c, [c, c + L], EI, udl)
    check('Joist with 18" overhangs: midspan moment', M[abs(xs - c - L / 2).argmin()], w * L ** 2 / 8 - w * c ** 2 / 2, unit='in-lb')
    check('Joist with 18" overhangs: moment over beam', -M.min(), w * c ** 2 / 2, unit='in-lb')
    xs, z, M, R = beam(168.0, [0, 84, 168], EI, udl, hinge=63.0)
    # A hinge at a in span L: end reaction w*a/2, so the support moment is w*L^2/2 - w*a*L/2
    check('Beam with a hinge (seam behavior): support moment', -M.min(), w * 84 ** 2 / 2 - w * 63 / 2 * 84, unit='in-lb')

    a, Ds = 48.0, 25000.0
    check('Square plate, even load: center sag (Timoshenko 0.00406)', plate(a, a, Ds, Ds, Ds, 16), 0.00406 * a ** 4 / Ds, 0.02, 'in')
    check('Square plate, center load: center sag (Timoshenko 0.0116)', plate(a, a, Ds, Ds, Ds, 16, True), 0.0116 * a ** 2 / Ds, 0.03, 'in')
    s = SUBFLOOR
    Dx, Dy, H = s['EI'][0] / 12, s['EI'][1] / 12, s['Gt'] * s['t'] ** 2 / 6
    for pt, nm in ((False, 'even load'), (True, 'center load')):
        check(f'Subfloor panel 64x48, {nm}: center sag (Navier series)', plate(64.0, 48.0, Dx, Dy, H, 16, pt), navier(64.0, 48.0, Dx, Dy, H, pt), 0.03, 'in')

    # One-way foot: a leg pulled up must carry nothing; pushed down it must carry the load.
    m = ShedModel('3+2')
    i, _, x, y = m.posts[1]
    top = m.post_grid[i][max(m.post_grid[i])]
    foot = m.boards[f'w{i}']['foot']
    for P0, nm in ((-300.0, 'pushed down'), (300.0, 'pulled up')):
        v = m.f.vec()
        v[m.f.dof(top, 'z')] = P0
        D, F, off = m.f.solve(v)
        if P0 < 0:
            rail = sum(abs(F[j['member'], VY, 0]) for j in m.joints if j.get('host') == f'w{i}')
            check('Leg pushed down 300 lb: foot + rails carry it', F[foot, 0, 0] + rail, 300.0)
        else:
            check('Leg pulled up 300 lb: force in its foot', F[foot, 0, 0], 0.0, 1e-6)

    # Whole model through PyNite's own analyze(), including its one-way member iteration.
    v = m.f.vec() + m.tubs(lambda t: 40) + m.floor_dead() + m.shelf_dead() + m.walls(10) + m.person(90, 75)
    D, F, _ = m.f.solve(v)
    ax = {0: 'FX', 1: 'FY', 2: 'FZ'}
    for n, k in m.f.id.items():
        for d in range(3):
            if v[6 * k + d]:
                m.f.m.add_node_load(n, ax[d], float(v[6 * k + d]), case='C')
    m.f.m.analyze(sparse=True, check_stability=False)
    alt = np.array([m.f.m.nodes[n].DY['C'] for n in m.f.id])
    mine = np.array([D[6 * k + 1, 0] for k in m.f.id.values()])
    check('Full 3 floor + 2 model: worst node sag vs PyNite analyze()', abs(mine).max(), abs(alt).max(), 1e-6, 'in')
    check('Full 3 floor + 2 model: largest difference at any node', abs(mine - alt).max(), 0.0, 1e-8, 'in')

    print('\nLoad balance and mesh refinement')
    mesh = {}
    for (opt, h), q in zip(MESHES, running):
        mesh.setdefault(opt, {})[h] = q
        print(opt, h, {k: float(f'{v:.3g}') for k, v in q.items()})
    meshes.shutdown()
    json.dump({'checks': rows, 'mesh': mesh}, open(os.path.join(HERE, 'validation.json'), 'w'), indent=1)
    if not all(r['ok'] for r in rows):
        raise SystemExit('VALIDATION FAILED')


if __name__ == '__main__':
    main()
