"""10 design + camera concepts for the detective's office, shown on phones in one image.

A tiny software renderer: the room and its furniture are boxes and quads in 3D, lit by
point lights (desk lamp, neon through the blinds), painted back to front straight into a
270x600 pixel buffer, then graded with the same post-processing as the street.

    python3 tools/concepts/make_office_concepts.py OUT_DIR
"""
import math
import os
import sys
import textwrap

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(__file__))
import make_phone_concepts as m  # noqa: E402

W, H = 270, 600
C = m.C


# ------------------------------------------------------------------ geometry
class Quad:
    __slots__ = ("pts", "col", "n", "emit", "layer", "mask", "light_k", "extra")

    def __init__(self, pts, col, n=None, emit=False, layer=1, mask=0, light_k=1.0):
        self.pts = [np.asarray(p, float) for p in pts]
        if n is None:
            a, b, c = self.pts[0], self.pts[1], self.pts[2]
            n = np.cross(b - a, c - a)
            n = n / (np.linalg.norm(n) + 1e-9)
        self.n = np.asarray(n, float)
        self.col = C(col)
        self.emit = emit
        self.layer = layer      # 0 = room shell (drawn first), 1 = things in the room
        self.mask = mask        # 1 marks "outside, seen through the window"
        self.light_k = light_k
        self.extra = None


class Sprite:
    """A billboard (the detective), drawn in depth order."""
    def __init__(self, pos, height, img):
        self.pos = np.asarray(pos, float)
        self.height = height
        self.img = img
        self.layer = 1


def quad_grid(p0, p1, p3, nu, nv, col, n, **kw):
    """Split the parallelogram p0-p1-(p1+p3-p0)-p3 into nu x nv quads (for smooth lighting)."""
    p0, p1, p3 = map(lambda p: np.asarray(p, float), (p0, p1, p3))
    u, v = p1 - p0, p3 - p0
    out = []
    for i in range(nu):
        for j in range(nv):
            a = p0 + u * i / nu + v * j / nv
            out.append(Quad([a, a + u / nu, a + u / nu + v / nv, a + v / nv], col, n, **kw))
    return out


def box(x0, y0, z0, x1, y1, z1, col, faces="xXyYzZ", top=None, front=None, **kw):
    """Axis-aligned box. faces: x=-x side, X=+x side, y=bottom, Y=top, z=front(-z), Z=back(+z)."""
    q = []
    P = lambda x, y, z: (x, y, z)  # noqa: E731
    col = C(col)
    if "z" in faces:
        q.append(Quad([P(x0, y0, z0), P(x1, y0, z0), P(x1, y1, z0), P(x0, y1, z0)], front if front is not None else col, (0, 0, -1), **kw))
    if "Z" in faces:
        q.append(Quad([P(x1, y0, z1), P(x0, y0, z1), P(x0, y1, z1), P(x1, y1, z1)], col, (0, 0, 1), **kw))
    if "x" in faces:
        q.append(Quad([P(x0, y0, z1), P(x0, y0, z0), P(x0, y1, z0), P(x0, y1, z1)], col * 0.9, (-1, 0, 0), **kw))
    if "X" in faces:
        q.append(Quad([P(x1, y0, z0), P(x1, y0, z1), P(x1, y1, z1), P(x1, y1, z0)], col * 0.9, (1, 0, 0), **kw))
    if "Y" in faces:
        q.append(Quad([P(x0, y1, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1)], top if top is not None else col * 1.1, (0, 1, 0), **kw))
    if "y" in faces:
        q.append(Quad([P(x0, y0, z1), P(x1, y0, z1), P(x1, y0, z0), P(x0, y0, z0)], col * 0.6, (0, -1, 0), **kw))
    return q


# ------------------------------------------------------------------ camera
class Camera:
    def __init__(self, pos, target, fov=60, ortho=None, roll=0.0, center=(0.5, 0.5)):
        self.pos = np.asarray(pos, float)
        f = np.asarray(target, float) - self.pos
        f /= np.linalg.norm(f)
        up = np.array([0, 1.0, 0]) if abs(f[1]) < 0.98 else np.array([0, 0, 1.0])
        r = np.cross(up, f)
        r /= np.linalg.norm(r)
        u = np.cross(f, r)
        if roll:
            c, s = math.cos(roll), math.sin(roll)
            r, u = r * c + u * s, -r * s + u * c
        self.R = np.stack([r, u, f])
        self.ortho = ortho          # world units per screen height, or None for perspective
        self.focal = (H / 2) / math.tan(math.radians(fov) / 2) * (W / H if False else 1)
        self.cx, self.cy = W * center[0], H * center[1]

    def to_cam(self, p):
        return self.R @ (np.asarray(p) - self.pos)

    def project(self, pc):
        if self.ortho:
            s = H / self.ortho
            return np.array([self.cx + pc[0] * s, self.cy - pc[1] * s])
        return np.array([self.cx + self.focal * pc[0] / pc[2], self.cy - self.focal * pc[1] / pc[2]])


NEAR = 0.05


def clip_near(pts):
    out = []
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        ina, inb = a[2] >= NEAR, b[2] >= NEAR
        if ina:
            out.append(a)
        if ina != inb:
            t = (NEAR - a[2]) / (b[2] - a[2])
            out.append(a + (b - a) * t)
    return out


# ------------------------------------------------------------------ lighting
class Light:
    def __init__(self, pos, col, power, radius):
        self.pos, self.col, self.power, self.radius = np.asarray(pos, float), C(col) / 255, power, radius


def shade(q, lights, ambient):
    if q.emit:
        return q.col, q.col
    p = sum(q.pts) / len(q.pts)
    L = ambient.copy()
    for li in lights:
        d = li.pos - p
        dist = np.linalg.norm(d) + 1e-6
        ndl = max(0.0, float(np.dot(q.n, d / dist)))
        ndl = 0.25 + 0.75 * ndl if ndl > 0 else 0.12   # a little wrap so shapes don't go flat black
        att = li.power / (1 + (dist / li.radius) ** 2)
        L = L + li.col * att * ndl
    return q.col * L * q.light_k, None


# ------------------------------------------------------------------ the office
def office(d):
    """d: design dict. Room is x 0..RW, y 0..RH, z 0..RD (back wall at z=RD)."""
    RW, RH, RD = d.get("size", (6.0, 3.2, 5.0))
    rng = np.random.default_rng(d.get("seed", 1))
    q = []
    wall, floor_c, ceil = C(d["wall"]), C(d["floor"]), C(d["ceiling"])
    # floor boards
    boards = 14
    for i in range(boards):
        x0, x1 = RW * i / boards, RW * (i + 1) / boards
        tone = floor_c * (0.85 + 0.3 * rng.random())
        q += quad_grid((x0, 0, 0), (x1, 0, 0), (x0, 0, RD), 1, 10, tone, (0, 1, 0), layer=0)
    # ceiling
    if d.get("ceiling_on", True):
        q += quad_grid((0, RH, RD), (RW, RH, RD), (0, RH, 0), 8, 8, ceil, (0, -1, 0), layer=0)
    # back wall with window hole
    wx0, wx1, wy0, wy1 = d["window"]
    def wall_rect(x0, y0, x1, y1, nu, nv):
        return quad_grid((x0, y0, RD), (x1, y0, RD), (x0, y1, RD), nu, nv, wall, (0, 0, -1), layer=0)
    q += wall_rect(0, 0, wx0, RH, 4, 10) + wall_rect(wx1, 0, RW, RH, 4, 10)
    q += wall_rect(wx0, 0, wx1, wy0, 4, 3) + wall_rect(wx0, wy1, wx1, RH, 4, 2)
    # wainscot / skirting
    q += box(0, 0, RD - 0.03, RW, 0.12, RD, wall * 0.45, faces="zY", layer=0)
    # side walls
    for x, nx in ((0, 1), (RW, -1)):
        side = wall * (0.92 if nx > 0 else 0.85)
        p0 = (x, 0, 0) if nx > 0 else (x, 0, RD)
        p1 = (x, 0, RD) if nx > 0 else (x, 0, 0)
        q += quad_grid(p0, p1, (p0[0], RH, p0[2]), 10, 10, side, (nx, 0, 0), layer=0)
    # wallpaper stripes on the back wall
    if d.get("wallpaper"):
        for i in range(int(RW * 4)):
            x = i / 4 + 0.02
            if wx0 - 0.05 < x < wx1 + 0.05:
                continue
            q.append(Quad([(x, 0.12, RD - 0.005), (x + 0.03, 0.12, RD - 0.005), (x + 0.03, RH, RD - 0.005), (x, RH, RD - 0.005)],
                          wall * 0.75, (0, 0, -1)))
    # outside, seen through the window: wet street + neon, far behind the wall
    out_z = RD + 1.5
    q.append(Quad([(wx0 - 2, wy0 - 0.3, out_z), (wx1 + 2, wy0 - 0.3, out_z), (wx1 + 2, wy1 + 0.6, out_z), (wx0 - 2, wy1 + 0.6, out_z)],
                  d["outside"], (0, 0, -1), emit=True, mask=1, layer=0))
    for i in range(10):     # lit windows across the street
        x = wx0 - 2 + rng.random() * (wx1 - wx0 + 4)
        y = wy0 + rng.random() * (wy1 - wy0)
        c = C(d["neon1"]) * 0.6 if rng.random() < 0.5 else C(d["neon2"]) * 0.5
        q.append(Quad([(x, y, out_z - 0.1), (x + 0.25, y, out_z - 0.1), (x + 0.25, y + 0.3, out_z - 0.1), (x, y + 0.3, out_z - 0.1)],
                      c, (0, 0, -1), emit=True, mask=1, layer=0))
    sx = (wx0 + wx1) / 2 + d.get("sign_dx", 0.4)
    for k in range(6):      # vertical neon sign across the street
        y = wy0 - 0.4 + k * 0.42
        q.append(Quad([(sx, y, out_z - 0.2), (sx + 0.35, y, out_z - 0.2), (sx + 0.35, y + 0.3, out_z - 0.2), (sx, y + 0.3, out_z - 0.2)],
                      C(d["neon1"]) * 1.3, (0, 0, -1), emit=True, mask=1, layer=0))
    # window frame + venetian blinds
    frame = C("#2a2026")
    q += box(wx0 - 0.08, wy0 - 0.12, RD - 0.12, wx1 + 0.08, wy0, RD, frame * 1.4)        # sill
    q += box(wx0 - 0.08, wy1, RD - 0.06, wx1 + 0.08, wy1 + 0.08, RD, frame)
    q += box(wx0 - 0.08, wy0, RD - 0.06, wx0, wy1, RD, frame)
    q += box(wx1, wy0, RD - 0.06, wx1 + 0.08, wy1, RD, frame)
    q += box((wx0 + wx1) / 2 - 0.03, wy0, RD - 0.05, (wx0 + wx1) / 2 + 0.03, wy1, RD - 0.01, frame)
    slats = d.get("slats", 14)
    open_ = d.get("blinds_open", 0.55)
    blind_top = wy1 - (wy1 - wy0) * d.get("blinds_down", 1.0)
    gap = (wy1 - wy0) / slats
    for k in range(slats):
        y = wy1 - (k + 1) * gap
        if y < blind_top - 1e-6 and d.get("blinds_down", 1.0) < 1:
            continue
        th = gap * (1 - open_)
        q.append(Quad([(wx0, y, RD - 0.09), (wx1, y, RD - 0.09), (wx1, y + th, RD - 0.11), (wx0, y + th, RD - 0.11)],
                      C(d.get("blind", "#b8a890")), (0, 0.3, -1)))
    # neon light through the blinds: stripes on the floor (and a light in the room)
    neon_pos = np.array([(wx0 + wx1) / 2 + 0.6, wy1 + 1.4, RD + 2.5])
    stripes = []
    for k in range(slats):
        y_hi = wy1 - k * gap - gap * (1 - open_) * 0
        y_lo = y_hi - gap * open_
        if d.get("blinds_down", 1.0) < 1 and y_lo < blind_top:
            y_lo = wy0 if k == slats - 1 else y_lo
        corners = []
        for (x, y) in ((wx0, y_lo), (wx1, y_lo), (wx1, y_hi), (wx0, y_hi)):
            p = np.array([x, y, RD])
            dvec = p - neon_pos
            if dvec[1] >= -1e-3:
                break
            t = -p[1] / dvec[1]
            hit = p + dvec * t
            corners.append(hit)
        if len(corners) == 4 and all(0 <= c[2] <= RD + 0.01 for c in corners):
            corners = [np.array([min(max(c[0], 0), RW), 0.004, max(c[2], 0)]) for c in corners]
            sq = Quad(corners[::-1], floor_c, (0, 1, 0))
            sq.extra = "stripe"
            stripes.append(sq)
    q += stripes
    # ---------------- furniture ----------------
    dx, dz = d.get("desk", (2.2, 2.4))
    wood, wood_top = C(d["wood"]), C(d["wood"]) * 1.25
    q += box(dx, 0.72, dz, dx + 1.7, 0.78, dz + 0.85, wood, top=wood_top)                        # desk top
    q += box(dx + 0.05, 0, dz + 0.05, dx + 0.55, 0.72, dz + 0.8, wood * 0.85, front=wood * 0.7)  # pedestal
    for k in range(3):
        y = 0.08 + k * 0.21
        q += box(dx + 0.08, y, dz + 0.03, dx + 0.52, y + 0.17, dz + 0.05, wood * 0.75, faces="zY")
        q += box(dx + 0.27, y + 0.08, dz + 0.0, dx + 0.33, y + 0.1, dz + 0.03, C("#c0a060"), faces="zY")
    q += box(dx + 1.6, 0, dz + 0.05, dx + 1.66, 0.72, dz + 0.1, wood * 0.8)                       # legs
    q += box(dx + 1.6, 0, dz + 0.75, dx + 1.66, 0.72, dz + 0.8, wood * 0.8)
    q += box(dx + 0.55, 0.3, dz + 0.78, dx + 1.66, 0.72, dz + 0.82, wood * 0.75, faces="zZ")      # modesty panel
    # on the desk
    top = 0.78
    q += box(dx + 0.15, top, dz + 0.35, dx + 0.28, top + 0.03, dz + 0.5, C("#8a8a90"))             # lamp base
    q += box(dx + 0.2, top, dz + 0.4, dx + 0.23, top + 0.38, dz + 0.44, C("#30362a"))
    q += box(dx + 0.08, top + 0.33, dz + 0.3, dx + 0.42, top + 0.45, dz + 0.52, C(d.get("lamp_shade", "#2a5a3a")), top=C(d.get("lamp_shade", "#2a5a3a")) * 1.2)
    q.append(Quad([(dx + 0.1, top + 0.33, dz + 0.32), (dx + 0.4, top + 0.33, dz + 0.32), (dx + 0.4, top + 0.33, dz + 0.5), (dx + 0.1, top + 0.33, dz + 0.5)],
                  C("#ffe0a0"), (0, -1, 0), emit=True))
    q += box(dx + 0.6, top, dz + 0.25, dx + 1.0, top + 0.12, dz + 0.55, C("#1e1e22"), top=C("#2a2a30"))   # typewriter
    q += box(dx + 0.62, top + 0.12, dz + 0.45, dx + 0.98, top + 0.2, dz + 0.55, C("#18181c"))
    q += box(dx + 0.66, top + 0.12, dz + 0.5, dx + 0.94, top + 0.34, dz + 0.51, C("#e8e0cc"))          # paper in it
    for i in range(5):                                                                                # papers + folders
        px, pz = dx + 1.05 + rng.random() * 0.45, dz + 0.1 + rng.random() * 0.55
        c = C("#d8d0b8") if i % 2 else C("#c8a060")
        a = rng.random() * 0.4 - 0.2
        w, h = 0.24, 0.3
        pts = [(px + math.cos(a) * sx_ * w - math.sin(a) * sz * h, top + 0.002 + i * 0.004, pz + math.sin(a) * sx_ * w + math.cos(a) * sz * h)
               for sx_, sz in ((0, 0), (1, 0), (1, 1), (0, 1))]
        q.append(Quad(pts, c, (0, 1, 0)))
    if d.get("bottle", True):
        q += box(dx + 1.35, top, dz + 0.65, dx + 1.43, top + 0.28, dz + 0.73, C("#6a3a10"), top=C("#b06a20"))  # whiskey bottle
        q += box(dx + 1.37, top + 0.28, dz + 0.67, dx + 1.41, top + 0.34, dz + 0.71, C("#202020"))
    q += box(dx + 1.2, top, dz + 0.6, dx + 1.27, top + 0.08, dz + 0.67, C("#c09050"), top=C("#e0b070"))    # glass
    q += box(dx + 0.3, top, dz + 0.62, dx + 0.52, top + 0.07, dz + 0.78, C("#101012"), top=C("#1a1a1e"))  # telephone
    q += box(dx + 0.28, top + 0.07, dz + 0.64, dx + 0.54, top + 0.11, dz + 0.7, C("#101012"))
    q += box(dx + 1.0, top, dz + 0.1, dx + 1.12, top + 0.02, dz + 0.2, C("#6a6a70"))                   # ashtray
    # chair behind the desk
    cx_, cz = dx + 0.95, dz + 1.15
    q += box(cx_ - 0.25, 0.45, cz - 0.25, cx_ + 0.25, 0.52, cz + 0.25, C("#3a1e1a"), top=C("#5a2e26"))
    q += box(cx_ - 0.25, 0.52, cz + 0.2, cx_ + 0.25, 1.2, cz + 0.27, C("#3a1e1a"), front=C("#5a2e26"))
    q += box(cx_ - 0.03, 0, cz - 0.03, cx_ + 0.03, 0.45, cz + 0.03, C("#202020"))
    # client chair
    if d.get("client_chair", True):
        kx, kz = dx + 0.9, dz - 0.7
        q += box(kx - 0.22, 0.42, kz - 0.22, kx + 0.22, 0.47, kz + 0.22, C("#2a2030"), top=C("#3a2a40"))
        q += box(kx - 0.22, 0.47, kz - 0.27, kx + 0.22, 0.95, kz - 0.22, C("#2a2030"))
        for lx in (kx - 0.2, kx + 0.17):
            for lz in (kz - 0.2, kz + 0.17):
                q += box(lx, 0, lz, lx + 0.03, 0.42, lz + 0.03, C("#1a1a1a"))
    # filing cabinets against the left wall
    fx = d.get("files_x", 0.05)
    for k in range(d.get("cabinets", 2) if not d.get("files_back") else 0):
        z0 = RD - 0.65 - k * 0.6
        q += box(fx, 0, z0, fx + 0.55, 1.35, z0 + 0.55, C("#4a5048"), faces="XYz", front=C("#4a5048"))
        for j in range(4):
            y = 0.06 + j * 0.32
            q += box(fx + 0.55, y, z0 + 0.04, fx + 0.57, y + 0.28, z0 + 0.51, C("#5a6058"), faces="XY")
            q += box(fx + 0.57, y + 0.2, z0 + 0.22, fx + 0.6, y + 0.23, z0 + 0.33, C("#a0a0a0"), faces="XY")
        if k == 0:
            q += box(fx + 0.1, 1.35, z0 + 0.1, fx + 0.4, 1.38, z0 + 0.45, C("#c8a060"))   # files on top
    if d.get("files_back"):          # cabinets against the back wall, under the corkboard
        for k in range(2):
            x0 = 0.6 + k * 0.58
            z0 = RD - 0.55
            q += box(x0, 0, z0, x0 + 0.55, 1.35, RD, C("#4a5048"), faces="xXYz", front=C("#4a5048"))
            for j in range(4):
                y = 0.06 + j * 0.32
                q += box(x0 + 0.04, y, z0 - 0.02, x0 + 0.51, y + 0.28, z0, C("#5a6058"), faces="zY")
                q += box(x0 + 0.22, y + 0.2, z0 - 0.05, x0 + 0.33, y + 0.23, z0 - 0.02, C("#a0a0a0"), faces="zY")
                q += box(x0 + 0.2, y + 0.1, z0 - 0.025, x0 + 0.35, y + 0.15, z0 - 0.02, C("#d8d0b8"), faces="z")
        q += box(0.7, 1.35, RD - 0.45, 1.05, 1.39, RD - 0.1, C("#c8a060"))
        q += box(1.3, 1.35, RD - 0.4, 1.55, 1.55, RD - 0.15, C("#3a3a40"), top=C("#5a5a60"))     # radio
    # classic detective's door on the left wall: frosted glass, gold lettering, transom
    if d.get("left_door") is not None:
        zc = d["left_door"]
        z0, z1 = zc - 0.5, zc + 0.5
        case = C("#3a2216")
        q += box(0.0, 0, z0 - 0.1, 0.07, 2.35, z0, case * 1.2, faces="XYz")
        q += box(0.0, 0, z1, 0.07, 2.35, z1 + 0.1, case * 1.2, faces="XYZ")
        q += box(0.0, 2.25, z0 - 0.12, 0.08, 2.35, z1 + 0.12, case * 1.3, faces="XYy")
        q += box(0.0, 2.05, z0, 0.06, 2.1, z1, case * 1.2, faces="Xy")                 # transom bar
        q.append(Quad([(0.03, 2.1, z0), (0.03, 2.1, z1), (0.03, 2.25, z1), (0.03, 2.25, z0)][::-1], C("#e0d0a0") * 0.55, (1, 0, 0), emit=True))
        door = C("#4a2c1c")
        q.append(Quad([(0.02, 0, z1), (0.02, 0, z0), (0.02, 2.05, z0), (0.02, 2.05, z1)][::-1], door, (1, 0, 0)))
        for (ya, yb) in ((0.15, 0.55), (0.62, 1.0)):                                   # lower panels
            q += box(0.02, ya, z0 + 0.12, 0.045, yb, z1 - 0.12, door * 1.15, faces="Xyz" "Y" "Z")
            q += box(0.045, ya + 0.04, z0 + 0.16, 0.05, yb - 0.04, z1 - 0.16, door * 0.85, faces="X")
        q.append(Quad([(0.035, 1.1, z1 - 0.1), (0.035, 1.1, z0 + 0.1), (0.035, 1.95, z0 + 0.1), (0.035, 1.95, z1 - 0.1)][::-1],
                      C("#d8d0b8") * 0.6, (1, 0, 0), emit=True))                         # frosted glass, lit from the hall
        for row, n_ in ((1.62, 9), (1.45, 12)):                                           # PRIVATE / INVESTIGATOR
            w_ = (z1 - z0 - 0.3) / n_
            for i in range(n_):
                z = z0 + 0.15 + i * w_
                h_ = 0.1 if row > 1.5 else 0.07
                q.append(Quad([(0.04, row, z + w_ * 0.8), (0.04, row, z), (0.04, row + h_, z), (0.04, row + h_, z + w_ * 0.8)][::-1],
                              C("#c89a30"), (1, 0, 0), emit=True))
        q.append(Quad([(0.04, 1.28, z1 - 0.3), (0.04, 1.28, z0 + 0.3), (0.04, 1.33, z0 + 0.3), (0.04, 1.33, z1 - 0.3)][::-1],
                      C("#c89a30") * 0.8, (1, 0, 0), emit=True))
        q += box(0.02, 1.0, z0 + 0.08, 0.09, 1.06, z0 + 0.14, C("#d0a850"), faces="XYz")  # brass knob
        q += box(0.02, 0.85, z0 + 0.35, 0.03, 0.88, z1 - 0.35, C("#b09040"), faces="X")    # mail slot
        q.append(Quad([(0.3, 0.004, z1), (0.3, 0.004, z0), (0.002, 0.004, z0), (0.002, 0.004, z1)][::-1], C("#e0c890") * 0.12, (0, 1, 0), emit=True))
    # a proper coat rack: fedora, trench coat, scarf, umbrella
    if d.get("rack_detail"):
        rx, rz = d["rack_detail"]
        wood = C("#3a2214")
        q += box(rx - 0.03, 0.06, rz - 0.03, rx + 0.03, 1.9, rz + 0.03, wood)
        for a_ in (0.3, 2.4, 4.5):                                                       # tripod feet
            ca, sa = math.cos(a_), math.sin(a_)
            q += box(rx + ca * 0.05 - 0.025, 0, rz + sa * 0.05 - 0.025, rx + ca * 0.25 + 0.025, 0.06, rz + sa * 0.25 + 0.025, wood * 0.9)
        q += box(rx - 0.06, 1.9, rz - 0.06, rx + 0.06, 1.96, rz + 0.06, wood * 1.2)
        for a_ in (0.0, 1.57, 3.14, 4.71):                                               # hooks
            ca, sa = math.cos(a_), math.sin(a_)
            q += box(rx + ca * 0.03 - 0.015, 1.78, rz + sa * 0.03 - 0.015, rx + ca * 0.16 + 0.015, 1.81, rz + sa * 0.16 + 0.015, C("#b09040"))
        hat = C("#1c1916")                                                               # fedora on top
        q += box(rx - 0.19, 1.96, rz - 0.19, rx + 0.19, 1.99, rz + 0.19, hat)
        q += box(rx - 0.11, 1.99, rz - 0.11, rx + 0.11, 2.12, rz + 0.11, hat, top=hat * 1.4)
        q += box(rx - 0.112, 1.99, rz - 0.112, rx + 0.112, 2.03, rz + 0.112, C("#7a1a2a"), faces="xXzZ")
        coat = C("#5a4a38")                                                              # trench coat on the wall side
        q += box(rx + 0.05, 0.75, rz - 0.2, rx + 0.2, 1.8, rz + 0.2, coat, top=coat * 1.1)
        q += box(rx + 0.2, 0.75, rz - 0.16, rx + 0.22, 1.7, rz + 0.16, coat * 0.85, faces="X")
        q += box(rx + 0.05, 1.25, rz - 0.21, rx + 0.21, 1.3, rz + 0.21, coat * 0.6, faces="xXzZ")   # belt
        q += box(rx + 0.02, 1.62, rz - 0.22, rx + 0.12, 1.8, rz + 0.22, coat * 1.15, faces="xzZY")  # collar
        sc = C("#9a1a24")                                                                # long scarf over a hook
        q += box(rx - 0.15, 0.95, rz - 0.06, rx - 0.11, 1.8, rz - 0.01, sc, faces="xXzZ")
        q += box(rx - 0.15, 1.05, rz + 0.02, rx - 0.11, 1.8, rz + 0.07, sc * 0.85, faces="xXzZ")
        for y in (1.05, 1.1, 1.15):
            q += box(rx - 0.155, y, rz - 0.065, rx - 0.105, y + 0.015, rz - 0.005, C("#d8c8a0"), faces="xXz")
        ux, uz = rx - 0.08, rz + 0.25                                                    # umbrella leaning on the rack
        for k in range(10):
            y = k * 0.09
            r_ = 0.06 * (1 - abs(k - 5) / 6)
            q += box(ux - r_ + k * 0.012, y, uz - r_, ux + r_ + k * 0.012, y + 0.09, uz + r_, C("#141418") * (1.2 if k % 2 else 1), faces="xXzZ")
        q += box(ux + 0.11, 0.9, uz - 0.01, ux + 0.13, 1.05, uz + 0.01, C("#5a3a20"))
        q += box(ux + 0.13, 1.03, uz - 0.01, ux + 0.2, 1.05, uz + 0.01, C("#5a3a20"))
        q += box(ux + 0.18, 0.97, uz - 0.01, ux + 0.2, 1.03, uz + 0.01, C("#5a3a20"))
        q.append(Quad([(ux + 0.2, 0.004, uz - 0.12), (ux - 0.15, 0.004, uz - 0.12), (ux - 0.15, 0.004, uz + 0.14), (ux + 0.2, 0.004, uz + 0.14)][::-1],
                      C("#6a7aa0") * 0.35, (0, 1, 0), emit=True))                         # rain puddle
    # cork board with red string on the back wall
    if d.get("corkboard", True):
        bx0, bx1, by0, by1 = d.get("cork", (0.5, 1.7, 1.3, 2.2))
        q += box(bx0, by0, RD - 0.04, bx1, by1, RD, C("#8a6a40"), faces="zY")
        pins = []
        for i in range(8):
            px, py = bx0 + 0.1 + rng.random() * (bx1 - bx0 - 0.3), by0 + 0.1 + rng.random() * (by1 - by0 - 0.3)
            c = C("#e8e0d0") if i % 3 else C("#d0b080")
            q.append(Quad([(px, py, RD - 0.045), (px + 0.18, py, RD - 0.045), (px + 0.18, py + 0.22, RD - 0.045), (px, py + 0.22, RD - 0.045)], c, (0, 0, -1)))
            pins.append((px + 0.09, py + 0.2))
        for i in range(len(pins) - 1):
            (ax, ay), (bx, by) = pins[i], pins[i + 1]
            n_ = 8
            for t in range(n_):
                x0 = ax + (bx - ax) * t / n_
                y0 = ay + (by - ay) * t / n_
                q.append(Quad([(x0, y0, RD - 0.05), (x0 + (bx - ax) / n_, y0 + (by - ay) / n_, RD - 0.05),
                               (x0 + (bx - ax) / n_, y0 + (by - ay) / n_ + 0.015, RD - 0.05), (x0, y0 + 0.015, RD - 0.05)],
                              C("#d01020"), (0, 0, -1), emit=True))
    # bookshelf on the right wall
    if d.get("shelf", True):
        sx0, sz0 = RW - 0.4, d.get("shelf_z", 1.0)
        q += box(sx0, 0, sz0, RW, 2.0, sz0 + 1.1, C(d["wood"]) * 0.7, faces="xY", front=None)
        for j in range(5):
            y = 0.05 + j * 0.39
            q += box(sx0, y, sz0, RW, y + 0.03, sz0 + 1.1, C(d["wood"]) * 0.9, faces="xY")
            z = sz0 + 0.03
            while z < sz0 + 1.05:
                bw = 0.04 + rng.random() * 0.06
                bh = 0.22 + rng.random() * 0.12
                bc = C(["#6a2020", "#203a5a", "#3a3a20", "#5a4a30", "#2a2a2a", "#702a50"][rng.integers(6)])
                if rng.random() < 0.85:
                    q += box(sx0 + 0.05, y + 0.03, z, sx0 + 0.32, y + 0.03 + bh, z + bw, bc, faces="xY")
                z += bw + 0.005
    # coat rack with hat and trench coat
    if d.get("coat_rack", True):
        rx, rz = d.get("rack", (0.45, 0.6))
        q += box(rx - 0.03, 0, rz - 0.03, rx + 0.03, 1.85, rz + 0.03, C("#2a1a10"))
        q += box(rx - 0.2, 0, rz - 0.2, rx + 0.2, 0.04, rz + 0.2, C("#2a1a10"))
        q += box(rx - 0.18, 0.9, rz - 0.12, rx + 0.18, 1.75, rz + 0.06, C("#4a3c30"), front=C("#55463a"))
        q += box(rx - 0.18, 1.8, rz - 0.18, rx + 0.18, 1.83, rz + 0.18, C("#1c1916"))
        q += box(rx - 0.1, 1.83, rz - 0.1, rx + 0.1, 1.95, rz + 0.1, C("#1c1916"))
        q += box(rx - 0.1, 1.83, rz - 0.1, rx + 0.1, 1.86, rz + 0.1, C("#7a1a2a"))
    # ceiling fan
    if d.get("fan", True):
        fx_, fz = RW / 2, RD / 2
        q += box(fx_ - 0.02, RH - 0.4, fz - 0.02, fx_ + 0.02, RH, fz + 0.02, C("#2a2a2a"))
        q += box(fx_ - 0.1, RH - 0.5, fz - 0.1, fx_ + 0.1, RH - 0.4, fz + 0.1, C("#3a3022"))
        a0 = d.get("fan_angle", 0.3)
        for k in range(4):
            a = a0 + k * math.pi / 2
            ca, sa = math.cos(a), math.sin(a)
            pts = [(fx_ + ca * r_ - sa * w_, RH - 0.45, fz + sa * r_ + ca * w_) for r_, w_ in ((0.1, -0.06), (0.75, -0.09), (0.75, 0.09), (0.1, 0.06))]
            q.append(Quad(pts, C("#4a3624"), (0, -1, 0)))
    # rug
    if d.get("rug", True):
        q.append(Quad([(dx - 0.5, 0.006, dz - 1.2), (dx + 2.2, 0.006, dz - 1.2), (dx + 2.2, 0.006, dz + 1.6), (dx - 0.5, 0.006, dz + 1.6)],
                      C(d.get("rug_col", "#4a1a24")), (0, 1, 0), layer=0))
    # radiator under the window
    q += box(wx0 + 0.1, 0.1, RD - 0.25, wx1 - 0.1, 0.75, RD - 0.05, C("#5a5a5a"), front=C("#6a6a6a"))
    for i in range(int((wx1 - wx0 - 0.2) / 0.08)):
        x = wx0 + 0.12 + i * 0.08
        q += box(x, 0.12, RD - 0.27, x + 0.04, 0.72, RD - 0.25, C("#7a7a7a"), faces="zY")
    # door in the front wall (only when that wall is shown)
    if d.get("front_wall") and d.get("door_x", 0) > RW:
        q += quad_grid((RW, 0, 0), (0, 0, 0), (RW, RH, 0), 10, 10, wall * 0.9, (0, 0, 1), layer=0)
    elif d.get("front_wall"):
        dx0 = d.get("door_x", RW - 1.6)
        for (a, b) in ((0, dx0), (dx0 + 0.95, RW)):
            q += quad_grid((b, 0, 0), (a, 0, 0), (b, RH, 0), 6, 10, wall * 0.9, (0, 0, 1), layer=0)
        q += quad_grid((dx0 + 0.95, 2.15, 0), (dx0, 2.15, 0), (dx0 + 0.95, RH, 0), 2, 2, wall * 0.9, (0, 0, 1), layer=0)
        q.append(Quad([(dx0 + 0.95, 0, 0.02), (dx0, 0, 0.02), (dx0, 2.15, 0.02), (dx0 + 0.95, 2.15, 0.02)], C("#3a2418"), (0, 0, 1)))
        q.append(Quad([(dx0 + 0.85, 1.1, 0.03), (dx0 + 0.1, 1.1, 0.03), (dx0 + 0.1, 2.0, 0.03), (dx0 + 0.85, 2.0, 0.03)], C("#d8d0b0") * 0.55, (0, 0, 1), emit=True))
        for i in range(9):                      # reversed lettering on frosted glass
            x = dx0 + 0.75 - i * 0.07
            q.append(Quad([(x, 1.6, 0.035), (x - 0.045, 1.6, 0.035), (x - 0.045, 1.7, 0.035), (x, 1.7, 0.035)], C("#141010"), (0, 0, 1), emit=True))
    extra_lights = []
    if d.get("extras"):
        # leather couch along the left wall for clients who need to sit down
        cz0, cz1 = d.get("couch", (1.0, 2.7))
        leather = C("#4a1e18")
        q += box(0.02, 0.1, cz0, 0.85, 0.45, cz1, leather, top=leather * 1.25)
        q += box(0.02, 0.45, cz0, 0.25, 1.0, cz1, leather * 0.9, faces="XYz")
        q += box(0.02, 0.1, cz0 - 0.12, 0.85, 0.7, cz0, leather * 0.95)
        q += box(0.02, 0.1, cz1, 0.85, 0.7, cz1 + 0.12, leather * 0.95)
        for z in (cz0 + 0.55, cz0 + 1.1):
            q += box(0.25, 0.45, z - 0.01, 0.85, 0.47, z + 0.01, leather * 0.6, faces="Y")
        for x, z in ((0.1, cz0), (0.75, cz0), (0.1, cz1), (0.75, cz1)):
            q += box(x, 0, z - 0.04, x + 0.06, 0.1, z + 0.02, C("#1a1010"))
        # framed pictures above it
        for z0, z1, y0, y1, c in ((cz0 + 0.1, cz0 + 0.7, 1.45, 1.95, "#c8b898"), (cz0 + 0.85, cz0 + 1.35, 1.35, 2.05, "#5a6a7a")):
            q += box(0.0, y0, z0, 0.04, y1, z1, C("#2a1a10"), faces="X")
            q.append(Quad([(0.045, y0 + 0.06, z0 + 0.06), (0.045, y0 + 0.06, z1 - 0.06), (0.045, y1 - 0.06, z1 - 0.06), (0.045, y1 - 0.06, z0 + 0.06)], C(c), (1, 0, 0)))
        # floor lamp in the corner
        lx, lz = d.get("floor_lamp", (0.35, 0.35))
        q += box(lx - 0.12, 0, lz - 0.12, lx + 0.12, 0.03, lz + 0.12, C("#222222"))
        q += box(lx - 0.02, 0.03, lz - 0.02, lx + 0.02, 1.5, lz + 0.02, C("#2a2a2a"))
        q += box(lx - 0.2, 1.5, lz - 0.2, lx + 0.2, 1.8, lz + 0.2, C("#c89a50"), top=C("#ffdca0"))
        q.append(Quad([(lx - 0.2, 1.5, lz - 0.2), (lx + 0.2, 1.5, lz - 0.2), (lx + 0.2, 1.5, lz + 0.2), (lx - 0.2, 1.5, lz + 0.2)], C("#ffe2a8"), (0, -1, 0), emit=True))
        extra_lights.append(Light((lx, 1.45, lz + 0.2), "#ffc070", 1.3, 1.6))
        # front wall: water cooler, safe, calendar, wall clock
        q += box(1.2, 0, 0.02, 1.55, 1.0, 0.35, C("#d8d8d0"), front=C("#e8e8e0"))
        q += box(1.24, 1.0, 0.06, 1.51, 1.45, 0.31, C("#4a7a9a"))
        q += box(1.62, 0, 0.02, 2.2, 0.7, 0.55, C("#2a2e2a"), faces="xXYZ")
        q += box(1.62, 0, 0.55, 2.2, 0.7, 0.57, C("#3a403a"), faces="Z")
        q += box(1.85, 0.3, 0.57, 1.97, 0.42, 0.6, C("#b0a070"), faces="Z")
        q.append(Quad([(2.95, 1.3, 0.01), (2.45, 1.3, 0.01), (2.45, 1.95, 0.01), (2.95, 1.95, 0.01)], C("#d8ccb0"), (0, 0, 1)))
        for r_ in range(4):
            for c_ in range(5):
                if (r_ * 5 + c_) % 3 == 0:
                    x = 2.9 - c_ * 0.09
                    y = 1.38 + r_ * 0.11
                    q.append(Quad([(x, y, 0.015), (x - 0.05, y, 0.015), (x - 0.05, y + 0.06, 0.015), (x, y + 0.06, 0.015)], C("#a02020"), (0, 0, 1)))
        for k in range(12):
            a_ = k / 12 * 2 * math.pi
            cxk, cyk = 0.8 + math.sin(a_) * 0.2, 2.3 + math.cos(a_) * 0.2
            q.append(Quad([(cxk + 0.03, cyk - 0.03, 0.015), (cxk - 0.03, cyk - 0.03, 0.015), (cxk - 0.03, cyk + 0.03, 0.015), (cxk + 0.03, cyk + 0.03, 0.015)], C("#e8e0c8"), (0, 0, 1)))
        q.append(Quad([(0.82, 2.29, 0.02), (0.78, 2.29, 0.02), (0.78, 2.46, 0.02), (0.82, 2.46, 0.02)], C("#111111"), (0, 0, 1)))
        q.append(Quad([(0.95, 2.28, 0.02), (0.79, 2.28, 0.02), (0.79, 2.32, 0.02), (0.95, 2.32, 0.02)], C("#111111"), (0, 0, 1)))
        # potted plant by the bookshelf
        px_, pz_ = RW - 0.35, 2.55
        q += box(px_ - 0.15, 0, pz_ - 0.15, px_ + 0.15, 0.35, pz_ + 0.15, C("#6a3a28"))
        for k in range(9):
            a_ = k * 0.7
            q.append(Quad([(px_, 0.35, pz_), (px_ + math.cos(a_) * 0.35, 0.8 + (k % 3) * 0.15, pz_ + math.sin(a_) * 0.35),
                           (px_ + math.cos(a_ + 0.25) * 0.35, 0.85 + (k % 3) * 0.15, pz_ + math.sin(a_ + 0.25) * 0.35), (px_, 0.4, pz_)],
                          C("#2a5a30") * (0.8 + 0.1 * (k % 3)), (0, 1, 0)))
    lights = extra_lights + [
        Light((dx + 0.25, top + 0.25, dz + 0.42), "#ffd090", d.get("lamp_power", 1.6), 1.3),
        Light(neon_pos, d["neon1"], d.get("neon_power", 2.2), 3.2),
        Light(neon_pos + np.array([-1.5, -1, 0]), d["neon2"], d.get("neon_power", 2.2) * 0.6, 3.0),
    ]
    if d.get("ceiling_light"):
        lights.append(Light((RW / 2, RH - 0.3, RD / 2), "#fff0d0", 1.2, 2.5))
    window_poly = [(wx0, wy0, RD), (wx1, wy0, RD), (wx1, wy1, RD), (wx0, wy1, RD)]
    return q, lights, neon_pos, window_poly, stripes, (RW, RH, RD)


# ------------------------------------------------------------------ render
def render(design, cam_cfg, seed):
    rng = np.random.default_rng(seed)
    quads, lights, neon_pos, window_poly, stripes, room = office(design)
    cam = Camera(**cam_cfg)
    if design.get("detective"):
        frame_ = Image.open(os.path.join(os.path.dirname(__file__), "..", "..", "app", "src", "main", "assets", "detective.png"))
        sx, sz = design["detective"]
        quads.append(Sprite((sx, 0, sz), 1.85, frame_.crop((0, 0, 32, 80))))
    base = Image.new("RGB", (W, H), (12, 8, 20))
    emis = Image.new("RGB", (W, H), (0, 0, 0))
    mask = Image.new("L", (W, H), 0)
    db, de, dm = ImageDraw.Draw(base), ImageDraw.Draw(emis), ImageDraw.Draw(mask)
    ambient = C(design.get("ambient", "#2a2236")) / 255
    items = []
    for q in quads:
        if isinstance(q, Sprite):
            pc = cam.to_cam(q.pos)
            if pc[2] < NEAR and not cam.ortho:
                continue
            items.append((q.layer, -pc[2], q, None))
            continue
        pcs = [cam.to_cam(p) for p in q.pts]
        if not cam.ortho:
            pcs = clip_near(pcs)
            if len(pcs) < 3:
                continue
        # back-face cull for one-sided room shell faces
        if q.layer == 0 and not q.mask:
            cpos = cam.pos if not cam.ortho else (sum(q.pts) / 4 - cam.R[2] * 100)
            if np.dot(q.n, cpos - q.pts[0]) < 0:
                continue
        depth = max(p[2] for p in pcs) if q.layer == 0 else sum(p[2] for p in pcs) / len(pcs)
        items.append((q.layer, -depth, q, pcs))
    items.sort(key=lambda t: (t[0], t[1]))
    for layer, _, q, pcs in items:
        if isinstance(q, Sprite):
            pc = cam.to_cam(q.pos)
            top = cam.to_cam(q.pos + np.array([0, q.height, 0]))
            a, b = cam.project(pc), cam.project(top)
            h = max(2, int(abs(a[1] - b[1])))
            w = max(1, int(h * 32 / 80))
            spr = q.img.resize((w, h), Image.NEAREST)
            # light the sprite with the room: dim it, tint toward the neon
            arr = np.asarray(spr).astype(float)
            arr[..., :3] *= 0.75
            spr = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
            base.paste(spr, (int(a[0] - w / 2), int(a[1] - h)), spr)
            emis.paste((0, 0, 0), (int(a[0] - w / 2), int(a[1] - h)), spr)
            mask.paste(0, (int(a[0] - w / 2), int(a[1] - h)), spr)
            continue
        pts2 = [tuple(cam.project(p)) for p in pcs]
        col, emit = shade(q, lights, ambient)
        if q.extra == "stripe":
            lit = col + C(design["neon1"]) * 0.32
            db.polygon(pts2, fill=tuple(int(v) for v in np.clip(lit, 0, 255)))
            de.polygon(pts2, fill=tuple(int(v) for v in np.clip(C(design["neon1"]) * 0.18, 0, 255)))
            dm.polygon(pts2, fill=0)
            continue
        c8 = tuple(int(v) for v in np.clip(col, 0, 255))
        db.polygon(pts2, fill=(0, 0, 0) if emit is not None else c8)
        de.polygon(pts2, fill=c8 if emit is not None else (0, 0, 0))
        dm.polygon(pts2, fill=255 if q.mask else 0)
    img = np.asarray(base, float) + np.asarray(emis, float) * 1.3
    msk = np.asarray(mask) > 0
    # haze: light shafts from the window, drawn over everything
    haze = Image.new("RGB", (W, H), (0, 0, 0))
    dh = ImageDraw.Draw(haze)
    win2 = [cam.to_cam(np.asarray(p, float)) for p in window_poly]
    if all(p[2] > NEAR for p in win2) or cam.ortho:
        for s in stripes:
            sp = [cam.to_cam(p) for p in s.pts]
            if not cam.ortho and any(p[2] < NEAR for p in sp):
                continue
            a2 = [cam.project(p) for p in sp]
            w2 = [cam.project(p) for p in win2]
            pts = np.array(a2 + w2)
            # convex hull of stripe + window corners
            hull = convex_hull(pts)
            dh.polygon([tuple(p) for p in hull], fill=tuple(int(v) for v in C(design["neon1"]) * 0.05))
    img += np.asarray(haze, float) * design.get("haze", 1.0)
    # rain running down the window glass
    if design.get("rain", 1.0):
        ys, xs = np.nonzero(msk)
        if len(xs):
            for _ in range(int(len(xs) * 0.02 * design.get("rain", 1.0))):
                i = rng.integers(len(xs))
                x, y = xs[i], ys[i]
                ln = rng.integers(3, 9)
                for k in range(ln):
                    if y + k < H and msk[y + k, x]:
                        img[y + k, x] = img[y + k, x] * 0.5 + np.array([200, 200, 230]) * 0.5
    # smoke from the ashtray
    if design.get("smoke", True):
        dxk, dzk = design.get("desk", (2.2, 2.4))
        p = cam.to_cam(np.array([dxk + 1.06, 0.82, dzk + 0.15]))
        if p[2] > NEAR or cam.ortho:
            sx, sy = cam.project(p)
            scale = 1 if cam.ortho else max(0.3, 3 / p[2])
            for k in range(int(60 * scale)):
                yy = int(sy - k)
                xx = int(sx + math.sin(k * 0.12) * 4 * scale + k * 0.1)
                if 0 <= xx < W and 0 <= yy < H:
                    img[yy, xx] = img[yy, xx] * 0.82 + np.array([170, 165, 180]) * 0.18
    if design.get("paint"):          # 2D overpaint hook (cutaway sections etc.)
        img = design["paint"](img, cam, rng)
    cfg = dict(exposure=design.get("exposure", 1.35), levels=26, vignette=design.get("vignette", True))
    P = {}
    return m.post(img, cfg, P, rng)


def convex_hull(pts):
    pts = sorted(map(tuple, pts))
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


# ------------------------------------------------------------------ the 10 concepts
BASE = dict(wall="#3a2a3e", floor="#4a3022", ceiling="#2a2030", wood="#5a3a24", outside="#1a0c24",
            neon1="#ff2aa0", neon2="#2ae0ff", window=(2.0, 4.2, 1.0, 2.6), detective=None)


def D(**kw):
    d = dict(BASE)
    d.update(kw)
    return d


CONCEPTS = [
    ("1. Dollhouse cutaway", "Flat side-on view, like the street. Walk left and right; the room is a stage.",
     D(seed=1, detective=(4.3, 3.7), ceiling_on=False, client_chair=False),
     dict(pos=(3.3, 6.0, -30), target=(3.3, 1.6, 0), ortho=6.6, center=(0.5, 0.5))),
    ("2. Wide one-point", "Classic centred perspective: the whole office at once, blinds in the middle.",
     D(seed=2, wallpaper=True, wall="#2e3240", detective=(4.3, 3.9)),
     dict(pos=(3.0, 1.7, 0.15), target=(3.0, 1.2, 5), fov=84)),
    ("3. Over the desk", "Close and low across the clutter: typewriter, bottle, ashtray smoke.",
     D(seed=3, lamp_power=2.2),
     dict(pos=(3.2, 1.15, 1.6), target=(3.0, 0.9, 3.0), fov=62)),
    ("4. Security camera", "High corner looking down, as if someone's watching him.",
     D(seed=4, wall="#2a3a3a", ceiling_on=False, detective=(3.2, 3.4)),
     dict(pos=(5.7, 3.05, 0.2), target=(2.5, 0.3, 3.4), fov=74)),
    ("5. Top-down plan", "Straight down through the ceiling fan, like a case map.",
     D(seed=5, ceiling_on=False, fan=False, detective=None, rug_col="#2a3a5a"),
     dict(pos=(3.05, 5.6, 2.85), target=(3.05, 0, 2.86), fov=60, roll=math.pi / 2)),
    ("6. Isometric diorama", "Tilted cutaway box: easy to read, great for clicking on clues.",
     D(seed=6, ceiling_on=False, wallpaper=True, wall="#40283a", detective=(1.4, 1.8)),
     dict(pos=(12, 9.5, -8.5), target=(3.2, 0.9, 2.4), ortho=6.4, center=(0.5, 0.52))),
    ("7. Worm's eye", "From the floor up: the fan, the bulb-less ceiling, the man looming.",
     D(seed=7, detective=(3.0, 1.6), fan_angle=0.7, ceiling_light=False, neon_power=2.8),
     dict(pos=(3.0, 0.15, 0.2), target=(3.0, 1.9, 3.0), fov=84)),
    ("8. Door POV", "Walking in as a client: frosted glass behind you, him at the window.",
     D(seed=8, front_wall=True, detective=(2.8, 4.4), wall="#3a2a2a", blinds_open=0.7),
     dict(pos=(5.2, 1.65, 0.5), target=(2.4, 1.2, 4.2), fov=78)),
    ("9. Dutch angle", "Tilted frame for tense scenes: interrogations, bad phone calls.",
     D(seed=9, wall="#2e2a40", detective=(1.4, 2.2), lamp_power=2.6, neon1="#ff3a60"),
     dict(pos=(4.6, 1.4, 0.2), target=(2.6, 1.1, 3.6), fov=66, roll=0.22)),
    ("10. Neon noon", "Blinds half up, pink neon flooding in, long shadows across the boards.",
     D(seed=10, blinds_down=0.55, blinds_open=0.35, neon_power=3.4, wall="#3a2440", detective=(2.6, 4.3), haze=2.0),
     dict(pos=(3.0, 1.9, 0.15), target=(3.0, 1.0, 5), fov=78)),
]


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    phones = []
    for i, (name, desc, design, cam) in enumerate(CONCEPTS):
        raw = Image.fromarray(render(design, cam, seed=300 + i))
        raw.resize((W * 4, H * 4), Image.NEAREST).save(os.path.join(out_dir, f"office-{i + 1:02d}.png"))
        phones.append(m.phone(raw.resize((W * 2, H * 2), Image.NEAREST), name, desc))
        print("rendered", name)
    pw, ph = phones[0].size
    cols, rows, pad, lab, title_h = 5, 2, 40, 120, 150
    sheet = Image.new("RGB", (cols * pw + (cols + 1) * pad, title_h + rows * (ph + lab) + (rows + 1) * pad), (12, 12, 14))
    d = ImageDraw.Draw(sheet)
    ft = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 64)
    fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
    fn = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 34)
    d.text((pad, 30), "CASEFILE  -  the detective's office, 10 ways", font=ft, fill=(230, 220, 200))
    d.text((pad + 4, 108), "Same Neon Chinatown palette as the street. Each one tries a different camera "
           "and a different take on the room. Full-size screens are in the same folder.", font=fs, fill=(150, 150, 150))
    for i, ph_img in enumerate(phones):
        c, r = i % cols, i // cols
        x = pad + c * (pw + pad)
        y = title_h + pad + r * (ph + lab + pad)
        sheet.paste(ph_img, (x, y), ph_img)
        d.text((x + 10, y + ph + 10), CONCEPTS[i][0], font=fn, fill=(235, 225, 205))
        d.multiline_text((x + 10, y + ph + 54), textwrap.fill(CONCEPTS[i][1], 44), font=fs, fill=(160, 160, 165), spacing=4)
    sheet.save(os.path.join(out_dir, "office-sheet.png"))
    print("sheet", sheet.size)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "office_concepts")
