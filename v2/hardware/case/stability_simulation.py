"""Does the clock stay on a monitor's top edge?  A rigid-body simulation in MuJoCo (pip install mujoco numpy).

    python stability_simulation.py hand     hand calculation for the desk, no simulation (1 second)
    python stability_simulation.py quick    two monitor shapes
    python stability_simulation.py standard every monitor shape, rubber with normal grip (friction 0.5)
    python stability_simulation.py poor     little grip (friction 0.3) and the monitor leaning 5 degrees forward
    python stability_simulation.py push     pushed back at the top, and pressed on the knob
    python stability_simulation.py loads    forces on the stand and the lip while 10 N push the clock back at its top
Results are printed as comma-separated lines.

AXES, fixed to the clock, in millimetres:  x to the right seen from the front,  y away from the viewer (0 = the clock's front face),
z up (0 = middle of the panels). The case is 334 wide, y 0 to 57, z -50 to 47.

THE CLOCK (one rigid body)
  The sliding base hangs under the case. Its flat underside (z = -53.6, with a rubber cord) lies on the monitor's top edge. Its lip hangs
  over the monitor's front edge. Behind, the folding stand turns about a hinge and its rubber cord leans on the monitor's back.
WHAT IS SIMPLIFIED
  All parts are rigid. The stand is fixed at one angle during a run: its saw teeth, the play in the hinge and the play in the rails
  (0.25 mm) are not modelled. The monitor is rigid and does not wobble. The cable is left out. Rubber is a fixed friction number.
"""
import csv, math, sys
from multiprocessing import Pool
import numpy as np

MASS = 0.951                       # kg, whole clock with knob
CG = (21.7, -2.8)                  # centre of gravity (y, z), base out and stand down, mm. x is taken as 0 (the model says -1)
G = 9.81
UNDERSIDE = -53.6                  # z of the rubber under the base, mm
HINGE = (46.4, -36.7)              # the stand's hinge (y, z)
# Points of the stand, as (toward the monitor, along the arm) from the hinge
CORD, CORD_R = (8.65, 67.2), 1.5   # rubber cord on the stand's cross bar: its middle and its radius
FACE, REAR, END = 9.65, .1, 71.9   # the stand's flat face toward the monitor, its other face, and its lower end, which is a square edge
BAR_TOP = 62.5                     # the cross bar reaches from here to END along the arm
TOP_CORD_Y = 10.5                  # rubber cord in the base's top, from the base's own front
LIP_BACK = 7.5                     # back of the lip, from the base's own front
TRAVEL = 35.5                      # how far the base's own front is ahead of its zero with the stop screws in the front threads
TOOTH = 4.5                        # degrees per saw tooth (80 teeth)
TOP, KNOB = (0, 28, 47), (108, 38, 70)   # where the clock is pulled

# Monitor shapes: thickness of the monitor at each depth below its top edge, both in mm
MONITORS = {
    'very thin 5, bulge 30':   [(0, 5), (60, 5), (100, 30), (200, 30)],
    'thin 8, bulge 45':        [(0, 8), (40, 8), (70, 45), (200, 45)],
    'thin 10, bulge 45':       [(0, 10), (35, 10), (60, 45), (200, 45)],
    'thin 15, bulge 50':       [(0, 15), (70, 15), (90, 50), (200, 50)],
    'slab 30':                 [(0, 30), (200, 30)],
    'slab 45':                 [(0, 45), (200, 45)],
    'slab 52':                 [(0, 52), (200, 52)],
    'slab 62':                 [(0, 62), (200, 62)],
    'thick 65':                [(0, 65), (200, 65)],
    'slope 10 to 60':          [(0, 10), (120, 60), (200, 60)],
    'curved 1000R, thin 10':   [(0, 10), (35, 10), (60, 45), (200, 45)],
    'curved 1500R, thin 10':   [(0, 10), (35, 10), (60, 45), (200, 45)],
}


def stand_point(angle, offset):
    """(y, z) of a point of the stand. angle 0 = straight down, + = swung back, - = swung toward the monitor."""
    t = math.radians(angle)
    return (HINGE[0] + offset[1] * math.sin(t) - offset[0] * math.cos(t),
            HINGE[1] - offset[1] * math.cos(t) - offset[0] * math.sin(t))


def first_touch(profile, lip_y, curve):
    """The angle at which the stand first touches the monitor's back, swinging in from behind, and what touches. None = out of reach."""
    depth = np.linspace(0, 160, 1601)
    thick = lambda d: np.interp(d, [a for a, _ in profile], [b for _, b in profile])
    back = np.vstack([np.c_[thick(depth) - lip_y + curve, UNDERSIDE - depth],
                      np.c_[np.linspace(-lip_y + curve, thick(0) - lip_y + curve, 200), np.full(200, UNDERSIDE)]])
    ring = np.linspace(0, 2 * math.pi, 48)
    rubber = [(CORD[0] + CORD_R * math.cos(a), CORD[1] + CORD_R * math.sin(a)) for a in ring]
    edge = [(o, END) for o in np.linspace(REAR, FACE, 20)] + [(FACE, l) for l in np.linspace(10, END, 120) if abs(l - CORD[1]) > 1.6]
    for angle in np.arange(85, -54.1, -.1):
        t = math.radians(angle)
        # the monitor's outline seen from the stand: (toward, along)
        y, z = back[:, 0] - HINGE[0], back[:, 1] - HINGE[1]
        toward, along = -y * math.cos(t) - z * math.sin(t), y * math.sin(t) - z * math.cos(t)
        if ((toward > REAR) & (toward < FACE) & (along > 0) & (along < END)).any():
            return angle + .1, 'plastic'
        for what, group in (('rubber', rubber), ('plastic', edge)):
            p = np.array([stand_point(angle, o) for o in group])
            d = UNDERSIDE - p[:, 1]
            if ((d > 0) & (p[:, 0] < thick(d) - lip_y + curve) & (p[:, 0] > curve - lip_y)).any():
                return angle + .1, what
    return None, None


def build(name, threads='rear', friction=.5, hard=.25, lean=0, past_touch=None):
    """threads: 'rear' = as built, 'front' = stop screws moved so that the base comes out 6 mm further.
    past_touch: how many degrees the stand is set past first touch. None = the next whole tooth, which the user gets by
    lifting the clock's back a little. lean: how far the monitor leans back (+) or forward (-), degrees."""
    import mujoco
    profile = MONITORS[name]
    out = TRAVEL - (0 if threads == 'front' else 6)
    lip_y = out - LIP_BACK                       # the monitor's front face is at y = -lip_y
    curved = 'curved' in name
    radius = 1500 if '1500' in name else 1000
    curve = 118 ** 2 / (2 * radius) if curved else 0
    touch, part = first_touch(profile, lip_y, curve)
    if touch is None:
        return None
    angle = math.floor(touch / TOOTH + 1e-9) * TOOTH if past_touch is None else touch - past_touch
    if angle < -54.1:
        angle += TOOTH
    clock, mon, assets = [], [], ''
    mm = lambda *v: ' '.join(f'{x / 1e3:.6f}' for x in v)
    fr = lambda m: f'friction="{m} .005 .0001"'
    hit = 'contype="1" conaffinity="2" mass="0"'
    def rod(group, a, b, r, m): clock.append(f'<geom name="{group}{len(clock)}" type="capsule" {hit} size="{r / 1e3}" fromto="{mm(*a, *b)}" {fr(m)}/>')
    def box(group, half, pos, m): clock.append(f'<geom name="{group}{len(clock)}" type="box" {hit} size="{mm(*half)}" pos="{mm(*pos)}" {fr(m)}/>')
    cord_y = TOP_CORD_Y - out
    rod('base', (-75, cord_y, UNDERSIDE + 1.5), (75, cord_y, UNDERSIDE + 1.5), 1.5, friction)     # rubber cord under the base
    box('base', (103, 18, 2.5), (0, 37.5 - out, UNDERSIDE + .6 + 2.5), hard)                      # underside of the base
    box('lip', (118, 2.25, 4.5), (0, 5.25 - out, -56.4 + 4.5), hard)                              # the lip
    c = stand_point(angle, CORD)
    rod('stand_rubber', (-49, *c), (49, *c), CORD_R, friction)
    def beam(half_x, x, top):        # a square beam along the stand, from `top` to END
        y, z = stand_point(angle, ((FACE + REAR) / 2, (top + END) / 2))
        clock.append(f'<geom name="stand_plastic{len(clock)}" type="box" {hit} size="{mm(half_x, (FACE - REAR) / 2, (END - top) / 2)}" pos="{mm(x, y, z)}" euler="{180 + angle:.3f} 0 0" {fr(hard)}/>')
    beam(61.4, 0, BAR_TOP)
    for x in (-61.1, 61.1):
        beam(5.3, x, 5)
    bow = lambda x: -(x * x - 118 * 118) / (2 * radius)
    edges = np.linspace(-200, 200, 21)
    strips = [(edges[i], edges[i + 1], bow(edges[i]), bow(edges[i + 1])) for i in range(20)] if curved else [(-300, 300, 0, 0)]
    for k in range(len(profile) - 1):
        (z0, t0), (z1, t1) = profile[k], profile[k + 1]
        for j, (x0, x1, o0, o1) in enumerate(strips):
            v = ' '.join(mm(x, -lip_y + o + y, UNDERSIDE - z) for x, o in ((x0, o0), (x1, o1)) for y, z in ((0, z0), (t0, z0), (0, z1), (t1, z1)))
            assets += f'<mesh name="m{k}_{j}" vertex="{v}"/>'
            # MuJoCo uses the larger of two friction numbers, so the clock's own number counts
            mon.append(f'<geom type="mesh" mesh="m{k}_{j}" contype="2" conaffinity="1" {fr(.01)}/>')
    th = math.radians(lean)
    model = mujoco.MjModel.from_xml_string(f'''<mujoco><option timestep="0.0005" integrator="implicitfast" cone="elliptic" impratio="5"
 gravity="0 {G * math.sin(th):.5f} {-G * math.cos(th):.5f}"/><default><geom solref="0.004 1" solimp="0.9 0.98 0.0003"/></default>
<asset>{assets}</asset><worldbody><body name="monitor"><joint name="sx" type="slide" axis="1 0 0"/><joint name="sy" type="slide" axis="0 1 0"/>
<inertial pos="0 0 0" mass="5" diaginertia="0.1 0.1 0.1"/>{''.join(mon)}</body><body name="clock"><freejoint/>
<body name="core" pos="{mm(0, *CG)}"><inertial pos="0 0 0" mass="{MASS}" diaginertia="0.0095 0.0091 0.0010"/></body>{''.join(clock)}</body></worldbody>
<equality><joint joint1="sx" polycoef="0 0 0 0 0" solref="0.002 1"/><joint joint1="sy" polycoef="0 0 0 0 0" solref="0.002 1"/></equality></mujoco>''')
    return dict(model=model, part=part, touch=touch, angle=angle, cord_y=cord_y / 1e3)


def loads(M, D, b, R0):
    """What the monitor does to the clock now: N on the stand (front to back), N m that its two hinges hold together, N on the lip."""
    import mujoco
    push, moment, lip, c, hinge = 0, 0, 0, np.zeros(6), np.array([0, *HINGE]) / 1e3
    for i in range(D.ncon):
        k = D.contact[i]
        names = (M.geom(k.geom1).name or '') + (M.geom(k.geom2).name or '')
        mujoco.mj_contactForce(M, D, i, c)
        f = k.frame.reshape(3, 3).T @ c[:3]
        if M.geom_bodyid[k.geom1] == b: f = -f
        f = R0.T @ f
        if 'stand' in names:
            push += f[1]; moment += np.cross(R0.T @ (k.pos - D.xpos[b]) - hinge, f)[0]
        if 'lip' in names: lip += f[1]
    return push, moment, lip


def run(setup, direction=(0, 0, 0), at=TOP, newtons=0, hold=1.5, seconds=2.1, shake=None):
    """Let the clock settle for 0.7 s, then pull for `hold` seconds. shake = (mm, hertz, axis 0 or 1) moves the monitor."""
    import mujoco
    M, D = setup['model'], mujoco.MjData(setup['model'])
    b, dt, direction = M.body('clock').id, M.opt.timestep, np.array(direction, float)
    M.eq_data[:, 0] = 0
    ph, cy, u = math.radians(max(0, (setup['touch'] - setup['angle']) * 2.6)), setup['cord_y'], UNDERSIDE / 1e3
    D.qpos[2:9] = [0, cy - cy * math.cos(ph) + u * math.sin(ph), u - cy * math.sin(ph) - u * math.cos(ph) + 3e-4, math.cos(ph / 2), math.sin(ph / 2), 0, 0]
    def step(f, t=None):
        D.qfrc_applied[:] = 0
        mujoco.mj_kinematics(M, D); mujoco.mj_comPos(M, D)
        if f:
            mujoco.mj_applyFT(M, D, direction * f, np.zeros(3), D.xpos[b] + D.xmat[b].reshape(3, 3) @ (np.array(at) / 1e3), b, D.qfrc_applied)
        if shake and t is not None:
            M.eq_data[shake[2], 0] = shake[0] / 1e3 * math.sin(2 * math.pi * shake[1] * t) * min(1, t * 2)
        mujoco.mj_step(M, D)
    for _ in range(int(.7 / dt)):
        step(0)
    start, R0 = D.qpos[2:5].copy(), D.xmat[b].reshape(3, 3).copy()
    if np.linalg.norm(start) > .05:
        return dict(off=True)
    push, moment, lip = loads(M, D, b, R0)
    moved = 0
    for i in range(int(seconds / dt)):
        t = i * dt
        step(newtons * min(1, t / .1) if t < hold else 0, t)
        R = R0.T @ D.xmat[b].reshape(3, 3)
        turned = math.degrees(math.acos(max(-1, min(1, (np.trace(R) - 1) / 2))))
        slid = np.linalg.norm(D.qpos[2:5] - np.r_[D.qpos[:2], 0] - start) * 1e3
        moved = max(moved, slid, turned)
        if turned > 25 or slid > 60:
            return dict(off=True)
    under = loads(M, D, b, D.xmat[b].reshape(3, 3)) if hold > seconds else (0, 0, 0)
    return dict(off=False, under=under, lean=-math.degrees(math.asin(R0[1, 2])), moved=moved, push=push, moment=moment)


def holds_up_to(setup, direction, at, high=24):
    """The largest steady pull in newtons (1.5 s) that does not take the clock off, to within 0.3 N."""
    if not run(setup, direction, at, high)['off']: return f'>{high}'
    low = 0
    while high - low > .3:
        middle = (low + high) / 2
        if run(setup, direction, at, middle)['off']: high = middle
        else: low = middle
    return f'{low:.1f}'


PULLS = {'pull_toward_viewer_at_top_N': ((0, -1, 0), TOP), 'pull_toward_viewer_at_knob_N': ((0, -1, 0), KNOB), 'push_sideways_at_knob_N': ((1, 0, 0), KNOB),
         'push_back_at_top_N': ((0, 1, 0), TOP), 'press_on_knob_N': ((0, 0, -1), KNOB)}


def case(job):
    label, options, pulls, shakes = job
    row = dict(monitor=options['name'], case=label)
    setup = build(**options)
    if setup is None: return dict(row, result='out of reach')
    r = run(setup, seconds=.3)
    if r['off']: return dict(row, result='falls')
    wedged = abs(r['push']) > 100       # the stand was set tighter than the gap: nobody can push it that far, so the row means nothing
    row.update(result='wedged, ignore' if wedged else 'stays', touches_first=setup['part'], stand_angle_deg=f"{-setup['angle']:.1f}", clock_leans_forward_deg=f"{r['lean']:.1f}", stand_push_N=f"{abs(r['push']):.1f}", hinge_moment_Nm=f"{abs(r['moment']):.2f}")
    if wedged: return row
    for p in pulls: row[p] = holds_up_to(setup, *PULLS[p])
    for mm_, hz, axis in shakes:
        q = run(setup, seconds=2.5, shake=(mm_, hz, axis))
        row[f"shake_{'xy'[axis]}_{mm_}mm_{hz}Hz_moved"] = 'off' if q['off'] else f"{q['moved']:.1f}"
    return row


def shoved(job):
    """Loads while 10 N push the clock back at its top: the strength tests start from these."""
    label, options = job
    setup = build(**options)
    row = dict(monitor=options['name'], case=label)
    if setup is None: return dict(row, result='out of reach')
    r = run(setup, (0, 1, 0), TOP, 10, hold=9, seconds=.8)
    if r['off']: return dict(row, result='off')
    return dict(row, result='stays', stand_push_N=f"{abs(r['under'][0]):.0f}", hinge_moment_Nm=f"{abs(r['under'][1]):.2f}", lip_N=f"{abs(r['under'][2]):.0f}")


def hand():
    """On the desk: the pull at the top that lifts one side. Moments about the edge that stays down."""
    W, high = MASS * G, 104      # desk to the case's top, mm
    for name, cg, front, back in (('base in, stand folded', 24.1, 2.3, 53.7), ('base pulled out 26.5 mm', 22.1, -24.3, 53.7)):
        print(f'{name}: toward you {W * (cg - front) / high:.2f} N, backward {W * (back - cg) / high:.2f} N')


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'hand'
    hand()
    if what == 'hand': sys.exit()
    P, S = list(PULLS), ((5, 3, 1), (2, 6, 1), (5, 3, 0))
    jobs = []
    normal = lambda m, **k: dict(name=m, **k)
    if what == 'quick': jobs = [('as built', normal(m), P[:2], ()) for m in ('slab 30', 'thin 10, bulge 45')]
    if what == 'standard':
        for m in MONITORS:
            t = 'front' if m in ('slab 62', 'thick 65') else 'rear'
            for label, past in (('just touching', .1), ('next whole tooth', None), ('a full tooth past touching', 4.4)):
                jobs.append((f'{label}, stop screws in the {t} threads', normal(m, threads=t, past_touch=past), P[:3], S))
    if what == 'poor':
        for m in MONITORS:
            t = 'front' if m in ('slab 62', 'thick 65') else 'rear'
            jobs += [(f'{label}, friction 0.3, leaning 5 degrees forward, {t} threads', normal(m, threads=t, friction=.3, hard=.15, lean=-5, past_touch=past), P[:2], ()) for label, past in (('just touching', .1), ('half a tooth past', 2.2))]
    if what == 'push': jobs = [('half a tooth past', normal(m, past_touch=2.2), P[3:], ()) for m in ('slab 30', 'thin 10, bulge 45')]
    if what == 'loads':
        jobs = [(l, normal(m, threads='front' if m in ('slab 62', 'thick 65') else 'rear', past_touch=p)) for m in MONITORS for l, p in (('just touching', .1), ('next whole tooth', None))]
    keys = ['monitor', 'case', 'result', 'touches_first', 'stand_angle_deg', 'clock_leans_forward_deg', 'stand_push_N', 'hinge_moment_Nm', 'lip_N'] + P + [f"shake_{'xy'[a]}_{m}mm_{h}Hz_moved" for m, h, a in S]
    with Pool() as pool:
        rows = list(pool.imap(shoved if what == 'loads' else case, jobs))
    w = csv.DictWriter(sys.stdout, [k for k in keys if any(k in r for r in rows)], restval=''); w.writeheader(); w.writerows(rows)
