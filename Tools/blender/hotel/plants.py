"""
Room 1202 plants (docs/art/golden-hotel-room.md): potted indoor plants and the balcony planting. Generated meshes with
the wind weights the foliage shader reads (FoliageWind.hlsl), painted into vertex colors as in
environment/desert_plants.py:
    R = main bend (0 at the base, rising to 1 at the tips)   G = branch sway (per branch, with a phase)
    B = leaf flutter (leaves and blade tips)                  pots, soil and pebbles: 0
One asset per run (hero.export saves the .blend):
    blender -b --factory-startup --python plants.py -- fig [preview]      SM_Plant_FiddleLeafFig
    blender -b --factory-startup --python plants.py -- snake [preview]    SM_Plant_SnakePlant
    blender -b --factory-startup --python plants.py -- grass [preview]    SM_Plant_PlanterGrass
Blender metres, Z up, origin at the floor under the pot centre (planter grass: at the soil surface centre; the long
axis is X, the front row of succulents is at -Y).
  SM_Plant_FiddleLeafFig: a standard-form Ficus lyrata, ~1.75 m, clear trunk, crown of big violin-shaped leaves on a
    leader and three branches, in a 0.45 m matte limestone floor pot (HotelStone) with soil and a few pebbles.
  SM_Plant_SnakePlant: Sansevieria 'Laurentii', ~0.75 m, three rhizome clumps of stiff channelled banded leaves with
    gold margins, in a 0.28 m dark steel cylinder pot (HotelDarkMetal).
  SM_Plant_PlanterGrass: fountain grass (arching blades and bottlebrush plumes), Mexican feather grass (strand cards)
    and a front row of echeveria rosettes, for a 1.6 x 0.4 m balcony planter (no pot).
Textures (T_Plant_<Species><Part>_BaseColor.png, alpha where cut out) are generated here into the staging Textures
folder. LODs: hero.export's decimation is swapped (for this call only) for prebuilt LOD meshes generated from the same
seeds with fewer leaves and segments: decimating alpha cards and leaf grids wrecks them.
"""
import sys, os, math, random, types
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender")
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender\hotel")
import importlib, bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
import hardsurface as hs, soft, hero
importlib.reload(hs); importlib.reload(soft); importlib.reload(hero)

_args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STAGE = globals().get("STAGE", _args[0] if _args else "fig")
PREVIEW = globals().get("PREVIEW", "preview" in _args)
ASSETS = {"fig": "SM_Plant_FiddleLeafFig", "snake": "SM_Plant_SnakePlant", "grass": "SM_Plant_PlanterGrass"}
ASSET = ASSETS.get(STAGE, STAGE)
TEXDIR = rf"C:\Dev\moon-hopper\SourceArt\_staging\Assets\_Project\Art\Models\Foliage\{ASSET}\Textures"
SHOTS = r"C:\Dev\moon-hopper\Screenshots\agents"

if bpy.app.background:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
COLL = hs.collection(ASSET) if hasattr(hs, "collection") else bpy.context.scene.collection
for o in list(COLL.objects): bpy.data.objects.remove(o, do_unlink=True)

ZERO = (0.0, 0.0, 0.0, 1.0)


def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))


# ---------------------------------------------------------------- textures

def save(name, arr):
    """arr: (h, w, 4) display (sRGB) values, row 0 = bottom (v = 0)."""
    os.makedirs(TEXDIR, exist_ok=True)
    h, w = arr.shape[:2]
    img = bpy.data.images.get(name) or bpy.data.images.new(name, w, h, alpha=True)
    if img.size[0] != w or img.size[1] != h: img.scale(w, h)
    img.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
    img.filepath_raw = os.path.join(TEXDIR, name + ".png")
    img.file_format = 'PNG'
    img.save()
    return img


def noise(rng, h, w, cell):
    """Smooth value noise in 0..1 (bilinear upsampled random grid)."""
    gh, gw = h // cell + 2, w // cell + 2
    g = rng.random((gh, gw))
    y = np.arange(h) / cell; x = np.arange(w) / cell
    y0 = y.astype(int); x0 = x.astype(int); fy = (y - y0)[:, None]; fx = (x - x0)[None, :]
    fy = fy * fy * (3 - 2 * fy); fx = fx * fx * (3 - 2 * fx)
    a = g[y0][:, x0]; b = g[y0][:, x0 + 1]; c = g[y0 + 1][:, x0]; d = g[y0 + 1][:, x0 + 1]
    return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy


def tex_fig_leaf():
    """4 leaf variants side by side (each 512 x 1024: u = -1..1 across, v = 0 base .. 1 apex). Violin-shaped blade,
    pale midrib, ~10 lateral veins a side curving to the margin, puckered between veins; the 4th is a young leaf."""
    rng = np.random.default_rng(11)
    H, T = 1024, 512
    out = np.zeros((H, T * 4, 4), np.float32)
    vv, uu = np.mgrid[0:H, 0:T].astype(np.float32)
    v = vv / (H - 1); u = uu / (T - 1) * 2 - 1
    shades = [(0.13, 0.25, 0.075), (0.15, 0.27, 0.08), (0.115, 0.22, 0.07), (0.27, 0.42, 0.12)]
    for k in range(4):
        vp = np.clip((v - 0.025) / 0.95, 0, 1)
        hw = 0.95 * np.clip(np.sin(np.pi * vp ** 2.1), 0, 1) ** 0.42 * (1 - 0.16 * np.exp(-((vp - 0.36) / 0.14) ** 2))
        hw *= 1 + 0.022 * np.sin(vp * 33 + k * 2.1) + 0.012 * np.sin(vp * 87 + k)      # wavy margin
        au = np.abs(u)
        a = np.clip((hw - au) * 110, 0, 1) * (v > 0.02)
        a *= 1 - np.exp(-(u / 0.035) ** 2) * np.clip((vp - 0.975) * 60, 0, 1)           # notch at the apex
        rel = au / np.maximum(hw, 1e-3)                                                     # 0 midrib .. 1 margin
        base = np.array(shades[k], np.float32)
        col = np.broadcast_to(base, (H, T, 3)).copy()
        col *= (1 + 0.18 * vp - 0.1 * rel)[..., None]                                      # lighter upper blade
        n1 = noise(rng, H, T, 24); n2 = noise(rng, H, T, 6)
        col *= (0.9 + 0.14 * n1 + 0.06 * n2)[..., None]
        # lateral veins: curves leaving the midrib forwards, bending towards the apex at the margin
        phase = (vp - 0.26 * au ** 0.75 - 0.08 * rel ** 3) * 9.0 + 0.25 * k
        fr = phase - np.round(phase)
        width = 0.075 * (1 - 0.6 * rel) + 0.012
        lat = 0.6 * np.exp(-(fr / width) ** 2) * np.clip((0.93 - rel) * 8, 0, 1) * np.clip((vp - 0.05) * 20, 0, 1) * np.clip((0.95 - vp) * 20, 0, 1)
        pucker = 0.5 - 0.5 * np.cos(2 * np.pi * fr)                                       # 0 on a vein, 1 between
        col *= (1.04 - 0.1 * pucker * (1 - rel * 0.5))[..., None]
        vein = np.array((0.36, 0.47, 0.19), np.float32) if k < 3 else np.array((0.50, 0.62, 0.24), np.float32)
        col = col * (1 - 0.55 * lat[..., None]) + vein * 0.55 * lat[..., None]
        # fine reticulation
        ret = np.abs(np.sin(uu * 0.9 + n2 * 9) * np.sin(vv * 0.8 + n1 * 7))
        col *= (1 - 0.04 * (ret > 0.92))[..., None]
        mid = np.exp(-(u / (0.03 * (1.25 - vp))) ** 2) * (v > 0.02)
        midc = np.array((0.64, 0.68, 0.36), np.float32)
        col = col * (1 - 0.85 * mid[..., None]) + midc * 0.85 * mid[..., None]
        edge = np.exp(-((hw - au) / 0.012) ** 2)                                          # thin pale margin
        col = col * (1 - 0.25 * edge[..., None]) + np.array((0.4, 0.5, 0.2)) * 0.25 * edge[..., None]
        col[a < 0.01] = base                                                               # no dark fringe in mips
        out[:, k * T:(k + 1) * T, :3] = col
        out[:, k * T:(k + 1) * T, 3] = a
    return save("T_Plant_FigLeaf_BaseColor", out)


def tex_fig_stem():
    rng = np.random.default_rng(12)
    H, W = 512, 256
    vv, uu = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = noise(rng, H, W, 32); n2 = noise(rng, H, W, 4)
    s = 0.82 + 0.18 * n1 + 0.08 * np.sin(uu / W * 2 * np.pi * 9 + n1 * 4) * 0.5
    col = np.stack([0.36 * s, 0.33 * s, 0.28 * s], -1)
    rings = np.exp(-(((vv / H * 6 + 0.06 * np.sin(uu / W * 2 * np.pi + n1 * 3)) % 1 - 0.5) / 0.012) ** 2)
    col *= (1 - 0.35 * rings)[..., None]
    dots = (n2 > 0.93).astype(np.float32)                                                  # lenticels
    col = col * (1 - 0.4 * dots[..., None]) + np.array((0.62, 0.58, 0.5)) * 0.4 * dots[..., None]
    return save("T_Plant_FigStem_BaseColor", np.concatenate([col, np.ones((H, W, 1))], -1))


def tex_snake_leaf():
    """2 variants (each 256 x 1024): dark green with irregular grey-green zigzag cross bands, gold margins
    ('Laurentii'), a pale sheath at the base and a dry point at the tip."""
    rng = np.random.default_rng(21)
    H, T = 1024, 256
    out = np.zeros((H, T * 2, 4), np.float32)
    vv, uu = np.mgrid[0:H, 0:T].astype(np.float32)
    v = vv / (H - 1); u = uu / (T - 1) * 2 - 1
    for k in range(2):
        n1 = noise(rng, H, T, 40); n2 = noise(rng, H, T, 8); n3 = noise(rng, H, T, 3)
        dark = np.array((0.10, 0.20, 0.10)); band = np.array((0.40, 0.50, 0.37))
        zig = 0.25 * np.abs(((u * 3.5 + n1 * 1.2) % 2) - 1) + 0.12 * np.sin(u * 4 + k * 2)     # V-shaped cross bands
        n4 = noise(rng, H, T, 90)
        f = np.sin(2 * np.pi * (v * (30 + 4 * k) + zig * (0.7 + 0.6 * n1) + 0.3 * n4 + 0.1 * n2))
        bw = np.clip((f - 0.35 - 0.5 * (n3 - 0.5) - 0.4 * (n2 - 0.5)) * 2.2, 0, 1) * (0.35 + 0.65 * n4)
        col = dark * (1 - bw[..., None]) + band * bw[..., None]
        col *= (0.9 + 0.12 * n3)[..., None]
        au = np.abs(u)
        gold = np.clip((au - 0.89) * 30, 0, 1)
        line = np.exp(-((au - 0.87) / 0.02) ** 2)                                            # dark line inside the margin
        col *= (1 - 0.4 * line)[..., None]
        goldc = np.array((0.74, 0.70, 0.36)) * (0.9 + 0.1 * n2)[..., None]
        col = col * (1 - gold[..., None]) + goldc * gold[..., None]
        sheath = np.clip((0.07 - v) * 18, 0, 1)
        col = col * (1 - sheath[..., None]) + np.array((0.62, 0.58, 0.44)) * sheath[..., None]
        tip = np.clip((v - 0.975) * 50, 0, 1)
        col = col * (1 - tip[..., None]) + np.array((0.42, 0.33, 0.20)) * tip[..., None]
        out[:, k * T:(k + 1) * T, :3] = col
        out[:, k * T:(k + 1) * T, 3] = 1
    return save("T_Plant_SnakeLeaf_BaseColor", out)


def _splat(acc, wacc, alpha, xs, ys, cols, wid, a):
    """Draw anti-aliased horizontal-width points (xs, ys in px) into accumulators."""
    H, W = alpha.shape
    for o in (-2, -1, 0, 1, 2):
        ix = np.floor(xs).astype(int) + o
        w = np.clip(wid / 2 + 0.5 - np.abs(xs - (ix + 0.5)), 0, 1) * a
        ok = (ix >= 0) & (ix < W) & (ys >= 0) & (ys < H) & (w > 0)
        yy, xx, ww = ys[ok], ix[ok], w[ok]
        np.maximum.at(alpha, (yy, xx), ww)
        np.add.at(wacc, (yy, xx), ww)
        for c in range(3): np.add.at(acc[..., c], (yy, xx), ww * cols[ok, c])


def tex_terrace_grass():
    """Atlas 1024 x 1024: u 0-0.5 feather-grass strand card, u 0.5-0.75 a fountain-grass blade, u 0.75-1 a
    fountain-grass bottlebrush plume (v 0.08-1)."""
    rng = np.random.default_rng(31)
    H, W = 1024, 1024
    alpha = np.zeros((H, W), np.float32); acc = np.zeros((H, W, 3), np.float32); wacc = np.zeros((H, W), np.float32)
    rows = np.arange(H)
    # A: feather grass (Stipa tenuissima): ~220 hair-fine strands from a narrow base, green below, blond silky above
    for i in range(240):
        top = rng.uniform(0.55, 0.995)
        tx = np.clip(rng.normal(0.5, 0.2), 0.04, 0.96); bx = 0.5 + (tx - 0.5) * rng.uniform(0.3, 0.6)
        ph = rng.uniform(0, 6.3); wob = rng.uniform(0.005, 0.025)
        r = rows[rows <= top * (H - 1)]
        s = r / (top * (H - 1))
        x = bx + (tx - bx) * s ** 1.4 + wob * np.sin(s * 6 + ph)
        green = np.array((0.30, 0.38, 0.17)) * rng.uniform(0.85, 1.15)
        blond = np.array((0.82, 0.74, 0.54)) * rng.uniform(0.9, 1.08)
        k = np.clip((s - 0.35) / 0.45, 0, 1)[:, None]
        cols = green * (1 - k) + blond * k
        wid = 1.0 + 1.6 * np.clip((s - 0.55) / 0.3, 0, 1)                                    # silky awns are fuzzier
        a = 0.95 - 0.35 * np.clip((s - 0.6) / 0.4, 0, 1)
        _splat(acc, wacc, alpha, x * 511, r, cols, wid, a)
    # B: a fountain-grass blade (geometry tapers too): soft edges, midrib, tip yellowing
    vv, uu = np.mgrid[0:H, 0:256].astype(np.float32)
    v = vv / (H - 1); u = uu / 255 * 2 - 1
    hw = 0.8 * np.minimum(1, (1 - v) / 0.12) ** 0.7
    ab = np.clip((hw - np.abs(u)) * 12, 0, 1)
    bc = np.array((0.24, 0.36, 0.13)) * (1 - v[..., None]) * 0.25 + np.array((0.30, 0.42, 0.16)) * (0.75 + 0.25 * v[..., None])
    bc = bc * (0.9 + 0.1 * np.sin(u * 22))[..., None]
    bc = bc * (1 - 0.0) + 0.0
    mid = np.exp(-(u / 0.1) ** 2)[..., None]
    bc = bc * (1 - 0.3 * mid) + np.array((0.5, 0.58, 0.3)) * 0.3 * mid
    tipk = np.clip((v - 0.85) / 0.15, 0, 1)[..., None]
    bc = bc * (1 - tipk) + np.array((0.55, 0.5, 0.3)) * tipk
    # C: bottlebrush plume: bristles radiating from an axis, buff with a rosy tint
    N, S = 1400, 14
    pv = rng.uniform(0.1, 0.98, N)
    env = np.sin(np.pi * np.clip((pv - 0.08) / 0.92, 0, 1)) ** 0.55
    side = rng.choice([-1, 1], N)
    ang = rng.uniform(0.25, 1.2, N)                                                           # from the axis, pointing up
    ln = rng.uniform(0.6, 1.0, N) * env * 118
    t = np.linspace(0, 1, S)
    xs = 896 + side[:, None] * np.sin(ang)[:, None] * ln[:, None] * t[None, :] + rng.normal(0, 3, N)[:, None]
    ys = pv[:, None] * (H - 1) + np.cos(ang)[:, None] * ln[:, None] * t[None, :] * 0.9
    pc = np.array((0.80, 0.70, 0.60)) * rng.uniform(0.85, 1.1, (N, 1)) + np.array((0.06, -0.03, 0.0)) * rng.random((N, 1))
    tt = np.broadcast_to(t[None, :], (N, S))
    cols = np.repeat(pc, S, 0) * (0.8 + 0.25 * tt.reshape(-1, 1))
    _splat(acc, wacc, alpha, xs.ravel(), np.round(ys.ravel()).astype(int), cols, 1.4, 0.9)
    yax = np.arange(int(0.06 * H), int(0.99 * H))
    _splat(acc, wacc, alpha, np.full(len(yax), 896.0), yax, np.tile([0.55, 0.5, 0.36], (len(yax), 1)), 3.0, 1.0)
    col = acc / np.maximum(wacc, 1e-4)[..., None]
    col[wacc < 1e-4] = (0.45, 0.48, 0.28)
    col[:, 512:768] = bc
    alpha[:, 512:768] = ab
    return save("T_Plant_TerraceGrass_BaseColor", np.concatenate([col, alpha[..., None]], -1))


def tex_terrace_succulent():
    rng = np.random.default_rng(41)
    H, W = 512, 256
    vv, uu = np.mgrid[0:H, 0:W].astype(np.float32)
    v = vv / (H - 1); u = uu / (W - 1) * 2 - 1
    n1 = noise(rng, H, W, 20)
    base = np.array((0.62, 0.68, 0.55)); mid = np.array((0.55, 0.64, 0.58)); tip = np.array((0.74, 0.47, 0.45))
    k1 = np.clip(v / 0.4, 0, 1)[..., None]; k2 = np.clip((v - 0.82) / 0.18, 0, 1)[..., None] ** 1.5
    col = base * (1 - k1) + mid * k1
    col = col * (1 - k2) + tip * k2
    edge = np.clip((np.abs(u) - 0.75) * 4, 0, 1)[..., None] * np.clip((v - 0.4) * 3, 0, 1)[..., None]
    col = col * (1 - 0.5 * edge) + tip * 0.5 * edge                                           # blushed margins
    col *= (0.93 + 0.1 * n1)[..., None]
    return save("T_Plant_TerraceSucculent_BaseColor", np.concatenate([col, np.ones((H, W, 1))], -1))


# ---------------------------------------------------------------- materials

def plant_mat(name, img, alpha, rough=0.6, spec=0.5):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; t.name = "Tex"
    nt.links.new(t.outputs[0], p.inputs["Base Color"])
    if alpha:
        nt.links.new(t.outputs[1], p.inputs["Alpha"])
        try: m.surface_render_method = 'DITHERED'
        except Exception: pass
    p.inputs["Roughness"].default_value = rough
    try: p.inputs["Specular IOR Level"].default_value = spec
    except Exception: pass
    return m


def pot_mats():
    return {"HotelStone": hs.material("HotelStone", hs.srgb("#D9D2C3"), roughness=0.75),
            "HotelDarkMetal": hs.material("HotelDarkMetal", hs.srgb("#22262A"), metallic=1.0, roughness=0.5),
            "HotelOak": hs.material("HotelOak", hs.srgb("#9C7650"), roughness=0.55),
            "Soil": hs.material("Soil", hs.srgb("#3B2C22"), roughness=0.95)}


# ---------------------------------------------------------------- mesh builder

class Builder:
    def __init__(self, name, mats, hard=(), closed=()):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.col = self.bm.loops.layers.color.new("Col")
        self.name, self.mats, self.hard, self.closed = name, mats, set(hard), set(closed)    # hard: slot indices UV'd at real scale, wind 0

    def face(self, verts, uvs, cols, mat):
        try: f = self.bm.faces.new(verts)
        except ValueError: return None
        f.material_index = mat; f.smooth = True
        for l, t, c in zip(f.loops, uvs, cols):
            l[self.uv].uv = t; l[self.col] = c
        return f

    def sheet(self, grid, mat):
        """grid[i][j] = (co or BMVert, uv, rgba); i along, j across. Faces face the side cross along direction."""
        vs = [[(g[0] if isinstance(g[0], bmesh.types.BMVert) else self.bm.verts.new(g[0])) for g in row] for row in grid]
        for i in range(len(grid) - 1):
            for j in range(len(grid[i]) - 1):
                idx = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                self.face([vs[a][b] for a, b in idx], [grid[a][b][1] for a, b in idx], [grid[a][b][2] for a, b in idx], mat)
        return vs

    def tube(self, pts, radii, sides, cols, mat, vscale=0.3):
        """A tapered tube along points (parallel-transported frame, so it doesn't twist)."""
        d0 = (pts[1] - pts[0]).normalized()
        a = d0.orthogonal().normalized()
        rings, arc, L = [], [], 0.0
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            a = (a - d * a.dot(d)).normalized(); b = d.cross(a)
            if i: L += (pts[i] - pts[i - 1]).length
            arc.append(L)
            rings.append([self.bm.verts.new(p + (a * math.cos(2 * math.pi * s / sides) + b * math.sin(2 * math.pi * s / sides)) * radii[i]) for s in range(sides)])
        for i in range(len(rings) - 1):
            for s in range(sides):
                s1 = (s + 1) % sides
                self.face((rings[i][s], rings[i][s1], rings[i + 1][s1], rings[i + 1][s]),
                          ((s / sides, arc[i] / vscale), ((s + 1) / sides, arc[i] / vscale), ((s + 1) / sides, arc[i + 1] / vscale), (s / sides, arc[i + 1] / vscale)),
                          (cols[i], cols[i], cols[i + 1], cols[i + 1]), mat)

    def lathe(self, prof, segs, mats, jitter=None):
        """Revolve (r, z) points about Z; mats[i] is the slot of the band between points i and i+1. r = 0 is a pole.
        Profile order outer-bottom -> up -> lip -> inner wall down -> soil inward keeps normals outward."""
        rings = []
        for i, (r, z) in enumerate(prof):
            if r < 1e-6:
                rings.append([self.bm.verts.new((0, 0, z + (jitter(0, 0) if jitter and i > 0 and mats[i - 1] == "soil" else 0)))])
            else:
                ring = []
                for s in range(segs):
                    a = 2 * math.pi * s / segs
                    dz = jitter(r, a) if (jitter and i > 0 and mats[i - 1] == "soil") else 0.0
                    ring.append(self.bm.verts.new((r * math.cos(a), r * math.sin(a), z + dz)))
                rings.append(ring)
        for i in range(len(rings) - 1):
            A, B, m = rings[i], rings[i + 1], mats[i]
            m = self.soil if m == "soil" else m
            for s in range(segs):
                s1 = (s + 1) % segs
                if len(A) == 1: vs = (A[0], B[s1], B[s])
                elif len(B) == 1: vs = (A[s], A[s1], B[0])
                else: vs = (A[s], A[s1], B[s1], B[s])
                self.face(vs, [(0, 0)] * len(vs), [ZERO] * len(vs), m)

    def pebble(self, center, size, rnd, mat):
        M = Matrix.Translation(center) @ Matrix.Rotation(rnd.uniform(0, 6.3), 4, 'Z') @ Matrix.Diagonal((size, size * rnd.uniform(0.6, 0.9), size * rnd.uniform(0.35, 0.55), 1))
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=1, radius=1.0, matrix=M)
        for f in {f for v in res['verts'] for f in v.link_faces}:
            f.material_index = mat; f.smooth = True

    def finish(self):
        """Real-scale box UVs and zero wind on the hard slots (pot, soil, pebbles); returns the object."""
        for f in self.bm.faces:
            if f.material_index not in self.hard: continue
            tile = soft.TILE.get(self.mats[f.material_index].name, 1.0)
            n = f.normal if f.normal.length > 0 else Vector((0, 0, 1))
            f.normal_update(); n = f.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            for l in f.loops:
                p = l.vert.co
                uvv = (p.y, p.z) if ax == 0 else (p.x, p.z) if ax == 1 else (p.x, p.y)
                l[self.uv].uv = (uvv[0] / tile, uvv[1] / tile); l[self.col] = ZERO
        bmesh.ops.recalc_face_normals(self.bm, faces=[f for f in self.bm.faces if f.material_index in self.closed])
        me = bpy.data.meshes.new(self.name)
        self.bm.normal_update(); self.bm.to_mesh(me); self.bm.free()
        ob = bpy.data.objects.new(self.name, me)
        COLL.objects.link(ob)
        for m in self.mats: me.materials.append(m)
        return ob


def frame(d, roll=0.0):
    """side, normal for a blade pointing along d (normal mostly up)."""
    up = Vector((0, 0, 1))
    side = up.cross(d)
    if side.length < 1e-4: side = Vector((1, 0, 0))
    side.normalize(); n = d.cross(side).normalized()
    if roll:
        q = Matrix.Rotation(roll, 3, d); side = q @ side; n = q @ n
    return side, n


def polyline_at(pts, t):
    """Point and tangent at parameter t (0..1, by segment count) along a polyline."""
    x = clamp(t) * (len(pts) - 1)
    i = min(int(x), len(pts) - 2); f = x - i
    return pts[i].lerp(pts[i + 1], f), (pts[i + 1] - pts[i]).normalized()


def grow(p0, d0, length, segs, rnd, up=0.0, wander=0.0):
    pts, p, d = [p0.copy()], p0.copy(), d0.normalized()
    for i in range(segs):
        d = (d + Vector((0, 0, up / segs)) + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0)) * wander).normalized()
        p = p + d * length / segs
        pts.append(p.copy())
    return pts


# ---------------------------------------------------------------- SM_Plant_FiddleLeafFig

FIG_SOIL, FIG_TOP = 0.405, 1.70


def fig(lv, mats):
    R = [dict(across=4, along=(0, .1, .25, .45, .65, .83, 1), sides=8, bsides=6, pot=28, keep=1.0, pet=3),
         dict(across=2, along=(0, .3, .65, 1), sides=6, bsides=4, pot=20, keep=0.82, pet=3),
         dict(across=2, along=(0, .5, 1), sides=5, bsides=3, pot=14, keep=0.55, pet=0)][lv]
    LEAF, STEM, POT, SOIL = 0, 1, 2, 3
    b = Builder(f"Fig_LOD{lv}", [mats["M_Plant_FigLeaf"], mats["M_Plant_FigStem"], mats["HotelStone"], mats["Soil"]], hard=(POT, SOIL))
    b.soil = SOIL
    # Pot: a tapered, slightly bellied limestone floor pot, 0.45 m across the rim, 0.46 m tall, soil 5.5 cm down
    prof = [(0, 0), (0.150, 0), (0.163, 0.002), (0.170, 0.012), (0.186, 0.12), (0.203, 0.25), (0.217, 0.37), (0.224, 0.44),
            (0.226, 0.452), (0.221, 0.459), (0.212, 0.461), (0.204, 0.456), (0.201, 0.446), (0.197, 0.42), (0.195, FIG_SOIL),
            (0.15, FIG_SOIL + 0.004), (0.09, FIG_SOIL + 0.008), (0.035, FIG_SOIL + 0.012), (0, FIG_SOIL + 0.014)]
    pm = [POT] * 14 + ["soil"] * 4
    soil_rng = random.Random(5)
    bumps = [(soil_rng.uniform(0, 6.3), soil_rng.uniform(0.02, 0.18), soil_rng.uniform(-0.004, 0.004)) for _ in range(8)]
    def jit(r, a):
        z = 0.0
        for (ba, br, bh) in bumps:
            dx = r * math.cos(a) - br * math.cos(ba); dy = r * math.sin(a) - br * math.sin(ba)
            z += bh * math.exp(-(dx * dx + dy * dy) / 0.003)
        return z
    b.lathe(prof, R["pot"], pm, jitter=jit)
    rp = random.Random(9)
    for i in range(10 if lv < 2 else 0):
        a = rp.uniform(0, 6.3); r = rp.uniform(0.06, 0.17)
        b.pebble(Vector((r * math.cos(a), r * math.sin(a), FIG_SOIL + 0.01)), rp.uniform(0.012, 0.022), rp, POT)

    def rz(z): return clamp((z - FIG_SOIL) / (FIG_TOP - FIG_SOIL)) ** 1.6
    shoots = []
    rnd = random.Random(1)
    # Trunk and leader: one stem from the soil to the top, a slight S, flared at the root
    trunk = grow(Vector((0.004, 0.0, FIG_SOIL - 0.02)), Vector((0.04, 0.015, 1)), FIG_TOP - FIG_SOIL - 0.02, 18, rnd, up=0.02, wander=0.035)
    n = len(trunk)
    tr = [0.024 * (1 - i / (n - 1)) ** 0.75 + 0.004 + 0.014 * math.exp(-i * 1.6) for i in range(n)]
    shoots.append(dict(pts=trunk, ph=rnd.random(), t0=0.40, leaves=21, lmax=0.38, az=0.3))
    # Branches out of the trunk below the crown, rising at ~45 deg and curving up
    for k, (zt, az, ln) in enumerate(((0.36, 0.6, 0.52), (0.42, 2.7, 0.46), (0.5, 4.6, 0.42))):
        p0, _ = polyline_at(trunk, zt)
        az += rnd.uniform(-0.3, 0.3)
        d0 = Vector((math.cos(az), math.sin(az), 0.85))
        pts = grow(p0, d0, ln, 10, rnd, up=0.9, wander=0.06)
        shoots.append(dict(pts=pts, ph=rnd.random(), t0=0.28, leaves=15 - k, lmax=0.37, az=az, rad=0.012 - 0.001 * k))
    for si, sh in enumerate(shoots):
        pts = sh["pts"]; ph = sh["ph"]; n = len(pts)
        g = lambda t, ph=ph: t * (0.45 + 0.55 * ph)
        cols = [(rz(p.z), g(i / (n - 1)) if si else g(clamp((p.z - 0.95) / (FIG_TOP - 0.95))), 0.0, 1.0) for i, p in enumerate(pts)]
        if si == 0: radii = tr; sides = R["sides"]
        else: radii = [sh["rad"] * (1 - i / (n - 1)) ** 0.8 + 0.0035 for i in range(n)]; sides = R["bsides"]
        b.tube(pts, radii, sides, cols, STEM)
        # Leaves: spiral, densest and youngest at the tip
        lr = random.Random(100 + si)
        for i in range(sh["leaves"]):
            x = i / (sh["leaves"] - 1)
            t = sh["t0"] + (0.985 - sh["t0"]) * x ** 0.75
            keep_roll = lr.random()
            age = 1 - x                                         # 0 at the tip (young) .. 1 lowest (oldest)
            L = 0.11 + (sh["lmax"] - 0.11) * min(1, age * 2.4) ** 0.7 * lr.uniform(0.85, 1.08)
            az = sh["az"] + i * math.radians(137.5) + lr.uniform(-0.25, 0.25)
            el = math.radians(68 - 75 * min(1, age * 1.8) + lr.uniform(-10, 10))
            droop = 0.05 + 0.2 * age + lr.uniform(0, 0.08)
            fold = 0.32 - 0.2 * min(1, age * 2) + lr.uniform(-0.04, 0.04)
            roll = lr.uniform(-0.25, 0.25)
            tile = 3 if age < 0.22 else lr.randint(0, 2)
            petl = 0.015 + 0.03 * min(1, age * 2) * lr.uniform(0.8, 1.2)
            if keep_roll > R["keep"] and i != sh["leaves"] - 1: continue
            L *= (1 / R["keep"]) ** 0.2
            att, sdir = polyline_at(pts, t)
            out = Vector((math.cos(az), math.sin(az), 0))
            pe = 0.5 * el + math.radians(20)
            pd = (out * math.cos(pe) + Vector((0, 0, math.sin(pe)))).normalized()
            base = att + pd * petl
            rA = rz(att.z); gA = g(t) if si else g(clamp((att.z - 0.95) / (FIG_TOP - 0.95)))
            if R["pet"]:
                b.tube([att, att + pd * petl * 0.5 + Vector((0, 0, 0.004)), base], [0.005, 0.004, 0.0035], R["pet"], [(rA, gA, 0, 1)] * 3, STEM, 0.1)
            d = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
            side, nrm = frame(d, roll)
            hw = 0.33 * L
            us = [-1 + 2 * j / R["across"] for j in range(R["across"] + 1)]
            grid = []
            for v in R["along"]:
                row = []
                for uu in us:
                    z = fold * abs(uu) * hw - 0.12 * uu ** 4 * hw * age - droop * L * v * v + 0.012 * L * math.sin(v * 9 + az) * abs(uu)
                    p = base + side * (uu * hw) + d * (v * L) + nrm * z
                    row.append((p, ((tile + (uu + 1) / 2) / 4, v), (min(1, rA + 0.1 * v), min(1, gA + 0.06 * v), min(1, 0.85 * v ** 1.2 + 0.15 * abs(uu)), 1)))
                grid.append(row)
            b.sheet(grid, LEAF)
    return b.finish()


# ---------------------------------------------------------------- SM_Plant_SnakePlant

SNAKE_SOIL = 0.235


def snake(lv, mats):
    R = [dict(along=(0, .08, .2, .34, .48, .6, .7, .79, .87, .93, .97, 1), front=4, back=2, pot=28),
         dict(along=(0, .2, .45, .65, .82, .93, 1), front=2, back=2, pot=18),
         dict(along=(0, .4, .7, .9, 1), front=2, back=1, pot=12)][lv]
    LEAF, POT, SOIL = 0, 1, 2
    b = Builder(f"Snake_LOD{lv}", [mats["M_Plant_SnakeLeaf"], mats["HotelDarkMetal"], mats["Soil"]], hard=(POT, SOIL))
    b.soil = SOIL
    # Pot: a dark steel cylinder, 0.28 m across, 0.27 m tall, a rolled rim, soil 3.5 cm down
    prof = [(0, 0), (0.118, 0), (0.124, 0.003), (0.127, 0.012), (0.137, 0.25), (0.139, 0.262), (0.138, 0.269), (0.134, 0.271),
            (0.130, 0.267), (0.129, 0.255), (0.127, SNAKE_SOIL), (0.08, SNAKE_SOIL + 0.005), (0.03, SNAKE_SOIL + 0.008), (0, SNAKE_SOIL + 0.009)]
    pm = [POT] * 10 + ["soil"] * 3
    b.lathe(prof, R["pot"], pm, jitter=lambda r, a: 0.002 * math.sin(a * 5 + r * 60))
    rp = random.Random(4)
    for i in range(6 if lv < 2 else 0):
        a = rp.uniform(0, 6.3); r = rp.uniform(0.03, 0.11)
        b.pebble(Vector((r * math.cos(a), r * math.sin(a), SNAKE_SOIL + 0.006)), rp.uniform(0.008, 0.014), rp, POT)
    rnd = random.Random(3)
    # Rhizome clumps (radius, angle, leaves, height scale): the tallest in the middle, younger fans round it
    clumps = [(0.0, 0.0, 5, 1.0), (0.058, 0.5, 4, 0.8), (0.062, 2.6, 4, 0.9), (0.055, 4.5, 3, 0.68)]
    for (cr, ca, nl, sc) in clumps:
        cx, cy = cr * math.cos(ca), cr * math.sin(ca)
        fan = rnd.uniform(0, 6.3)
        for i in range(nl):
            L = sc * rnd.uniform(0.38, 0.5) * (1.0 if i < nl - 1 else 0.62)
            if cr == 0 and i == 0: L = 0.5
            hw = rnd.uniform(0.024, 0.033) * (0.85 + 0.2 * sc)
            facing = fan + i * (math.pi * 2 / nl) * 0.5 + rnd.uniform(-0.4, 0.4) + (ca if cr else 0)
            lean = math.radians(rnd.uniform(3, 10) + (7 if cr else 0)) * (1.0 if i else 0.4)
            leanaz = (ca if cr else facing) + rnd.uniform(-0.6, 0.6)
            twist = rnd.uniform(-0.7, 0.7); bow = rnd.uniform(0.0, 0.06)
            ch = rnd.uniform(0.12, 0.22); th = 0.004
            ph = rnd.random(); tile = rnd.randint(0, 1)
            taper = rnd.uniform(0.55, 0.7)
            base = Vector((cx + rnd.uniform(-0.012, 0.012), cy + rnd.uniform(-0.012, 0.012), SNAKE_SOIL - 0.012))
            lv_dir = Vector((math.cos(leanaz), math.sin(leanaz), 0))
            # front (concave, faces +Y) runs u 1 -> -1, back (convex, faces -Y) -1 -> 1: separate edge vertices so
            # each side keeps its own normals (shared edges shaded the margins dark)
            fu = [1 - 2 * j / R["front"] for j in range(R["front"] + 1)]
            bu = [-1 + 2 * j / R["back"] for j in range(R["back"] + 1)]
            front_rows, back_rows = [], []
            for s in R["along"]:
                c = base + Vector((0, 0, L * s)) + lv_dir * (math.sin(lean) * L * s + bow * L * s * s)
                ang = facing + twist * s
                X = Vector((math.cos(ang + math.pi / 2), math.sin(ang + math.pi / 2), 0)); Y = Vector((math.cos(ang), math.sin(ang), 0))
                if s < 0.42: w = hw * (0.45 + 0.55 * math.sin(math.pi * 0.5 * s / 0.42))
                elif s < taper: w = hw
                else: w = hw * max(0.0, math.cos(math.pi * 0.5 * (s - taper) / (1 - taper))) ** 0.75
                w *= 1 + 0.04 * math.sin(s * 23 + ph * 6)                           # slight wave in the margin
                w = max(w, 0.0006)
                chs = ch * (1.7 - 1.2 * s)                                           # deeper channel at the base
                col = (min(1, s ** 1.5 * L / 0.5), (0.3 + 0.7 * ph) * s * 0.6, 0.1 * s, 1)
                uvf = lambda uu: ((tile + (uu + 1) / 2) / 2, s)
                fr = [(c + X * (uu * w) - Y * (chs * w * (1 - uu * uu)), uvf(uu), col) for uu in fu]
                bk = [(c + X * (uu * w) - Y * ((chs * w + th * (1 - 0.6 * s)) * (1 - uu * uu)), uvf(uu), col) for uu in bu]
                front_rows.append(fr); back_rows.append(bk)
            b.sheet(front_rows, LEAF)
            b.sheet(back_rows, LEAF)
    return b.finish()


# ---------------------------------------------------------------- SM_Plant_PlanterGrass

def grass(lv, mats):
    R = [dict(blades=1.0, bsegs=5, csegs=4, cacross=2, plumes=1.0, rosette=1.0, ssegs=(0, .35, .75, 1)),
         dict(blades=0.45, bsegs=4, csegs=3, cacross=1, plumes=0.6, rosette=0.6, ssegs=(0, .5, 1)),
         dict(blades=0.25, bsegs=3, csegs=2, cacross=1, plumes=0.35, rosette=0.4, ssegs=(0, 1))][lv]
    GR, SU = 0, 1
    b = Builder(f"Grass_LOD{lv}", [mats["M_Plant_TerraceGrass"], mats["M_Plant_TerraceSucculent"]], closed=(SU,))
    UA, UB, UC = (0.0, 0.5), (0.5, 0.75), (0.75, 1.0)

    YSQ = 0.6                                       # squeeze the spread across the planter (0.35 m deep)

    def blade(base, az, el0, arch, L, hw, segs, ph, region, vr=(0, 1), bmul=1.0, wmul=None, scale_h=0.55):
        p = base.copy(); grid = []
        hor = Vector((math.cos(az), math.sin(az) * YSQ, 0))
        for k in range(segs + 1):
            s = k / segs
            el = el0 - arch * s ** 1.5
            d = hor * math.cos(el) + Vector((0, 0, math.sin(el)))
            if k:
                p = p + d * (L / segs)
                p.z = max(p.z, 0.015 + 0.04 * s)          # drooping tips rest above the soil, not in it
            side, nrm = frame(d.normalized(), 0.3 * math.sin(ph * 6 + s * 2))
            w = hw * (wmul(s) if wmul else (1 - 0.5 * s))
            r = min(1, s ** 1.3 * min(1.2, L / scale_h)); gch = (0.3 + 0.7 * ph) * s
            col = (r, gch, min(1, s * bmul), 1)
            v = vr[0] + (vr[1] - vr[0]) * s
            grid.append([(p - side * w, (region[0], v), col), (p + side * w, (region[1], v), col)])
        b.sheet(grid, GR)
        return p

    def card(base, az, el0, arch, L, w0, w1, segs, across, ph, region):
        hor = Vector((math.cos(az), math.sin(az) * YSQ, 0)); tan = Vector((-math.sin(az), math.cos(az), 0))
        p = base.copy(); grid = []
        for k in range(segs + 1):
            s = k / segs
            el = el0 - arch * s ** 1.4
            d = hor * math.cos(el) + Vector((0, 0, math.sin(el)))
            if k:
                p = p + d * (L / segs)
                p.z = max(p.z, 0.02 + 0.08 * s)
            w = w0 + (w1 - w0) * s ** 0.8
            r = min(1, s ** 1.3 * min(1.2, L / 0.45)); col = (r, (0.3 + 0.7 * ph) * s, s, 1)
            row = []
            for j in range(across + 1):
                uu = -1 + 2 * j / across
                q = p + tan * (uu * w) - hor * (0.3 * w * uu * uu * s)        # the fan curls round the clump
                row.append((q, (region[0] + (region[1] - region[0]) * (uu + 1) / 2, s), col))
            grid.append(row)
        b.sheet(grid, GR)

    kr = random.Random(77)
    pick = lambda frac: kr.random() < frac
    # Fountain grass (Pennisetum): fine arching blades and nodding bottlebrush plumes, the back row
    for ci, (cx, cy, sc) in enumerate(((-0.5, 0.06, 0.92), (-0.12, 0.07, 1.0), (0.25, 0.06, 0.9), (0.55, 0.05, 0.9))):
        rnd = random.Random(10 + ci)
        for i in range(50):
            r0 = rnd.uniform(0, 0.04); a0 = rnd.uniform(0, 6.3)
            base = Vector((cx + r0 * math.cos(a0), cy + r0 * math.sin(a0) * 0.7, -0.01))
            az = a0 + rnd.uniform(-0.4, 0.4)
            el0 = math.radians(rnd.uniform(64, 88)); arch = math.radians(rnd.uniform(35, 95))
            L = sc * rnd.uniform(0.3, 0.52); hw = rnd.uniform(0.0035, 0.0055)
            ph = rnd.random()
            if not pick(R["blades"]) and i > 3: continue
            hw *= (1 / R["blades"]) ** 0.35
            blade(base, az, el0, arch, L, hw, R["bsegs"], ph, UB, bmul=0.7)
        for i in range(8):
            a0 = rnd.uniform(0, 6.3)
            base = Vector((cx + 0.02 * math.cos(a0), cy + 0.015 * math.sin(a0), -0.01))
            el0 = math.radians(rnd.uniform(70, 86)); arch = math.radians(rnd.uniform(12, 35))
            L = sc * rnd.uniform(0.42, 0.58); ph = rnd.random(); pl = sc * rnd.uniform(0.12, 0.16)
            if not pick(R["plumes"]) and i > 1: continue
            tip = blade(base, a0, el0, arch, L * 0.82, 0.0015, max(2, R["bsegs"] - 2), ph, (0.62, 0.63), vr=(0.0, 0.8), bmul=0.5, wmul=lambda s: 1.0)
            # nodding plume: two crossed cards continuing the stalk
            el = el0 - arch * 1.1
            hor = Vector((math.cos(a0), math.sin(a0) * YSQ, 0)).normalized()
            for rot in (0.0, math.pi / 2):
                grid = []
                q = tip.copy()
                for k in range(4):
                    s = k / 3
                    e = el - math.radians(25) * s
                    d = (hor * math.cos(e) + Vector((0, 0, math.sin(e)))).normalized()
                    if k: q = q + d * (pl / 3)
                    side, nrm = frame(d, rot)
                    w = 0.022 * sc
                    col = (1.0, min(1, (0.3 + 0.7 * ph) + 0.1 * s), 0.6 + 0.2 * s, 1)
                    grid.append([(q - side * w, (UC[0], 0.06 + 0.94 * s), col), (q + side * w, (UC[1], 0.06 + 0.94 * s), col)])
                b.sheet(grid, GR)
    # Mexican feather grass (Stipa tenuissima): silky mounds of strand cards, between and in front
    for ci, (cx, cy, sc) in enumerate(((-0.62, -0.02, 0.72), (-0.31, -0.04, 1.0), (0.07, -0.04, 0.95), (0.42, -0.03, 0.9), (0.63, -0.04, 0.68),
                                       (-0.31, 0.11, 0.7), (0.42, 0.11, 0.7))):
        rnd = random.Random(20 + ci)
        ncards = 16
        for i in range(ncards):
            if not pick(max(0.45, R["blades"] + 0.1)) and i > 4: continue
            az = 2 * math.pi * i / ncards + rnd.uniform(-0.2, 0.2)
            outer = i % 2
            base = Vector((cx + 0.025 * math.cos(az), cy + 0.018 * math.sin(az), -0.01))
            L = sc * (rnd.uniform(0.28, 0.36) if outer else rnd.uniform(0.36, 0.44))
            el0 = math.radians(rnd.uniform(72, 84) if outer else rnd.uniform(80, 88))
            arch = math.radians(rnd.uniform(40, 62) if outer else rnd.uniform(20, 42))
            card(base, az, el0, arch, L, 0.075, sc * rnd.uniform(0.14, 0.19), R["csegs"], R["cacross"], rnd.random(), UA)
    # Echeveria rosettes along the front edge
    gold = math.radians(137.5)
    for ci, (cx, cy, rad) in enumerate(((-0.5, -0.12, 0.075), (-0.13, -0.125, 0.085), (0.27, -0.12, 0.07), (0.6, -0.13, 0.042))):
        rnd = random.Random(30 + ci)
        n = max(8, int((18 if rad > 0.06 else 12) * R["rosette"]))
        for i in range(n):
            t = i / n                                  # 0 outer .. 1 inner
            ang = i * gold * (1 if R["rosette"] == 1 else 1.0) + rnd.uniform(-0.05, 0.05)
            L = rad * (1.0 - 0.55 * t) * rnd.uniform(0.92, 1.05)
            Wd = L * 0.58; th = L * 0.2
            el = math.radians(12 + 62 * t ** 1.2)
            hor = Vector((math.cos(ang), math.sin(ang), 0)); side = Vector((-math.sin(ang), math.cos(ang), 0))
            base = Vector((cx, cy, 0.008 + 0.02 * t * rad / 0.08))
            rows_t, rows_b = [], []
            for s in R["ssegs"]:
                e = el + math.radians(28) * s * s                     # tips turn up
                d = (hor * math.cos(e) + Vector((0, 0, math.sin(e)))).normalized()
                nrm = d.cross(side).normalized()
                if nrm.z < 0: nrm = -nrm
                c = base + d * (L * s)
                w = Wd * 0.5 * (0.5 + 0.5 * math.sin(math.pi * min(1.0, 0.05 + s * 0.7))) * (1 if s < 1 else 0.3)
                col = (0.06 * s, 0.0, 0.03 * s, 1)
                ttop = th * (1 - s) * 0.9
                rows_t.append([(c - side * w + nrm * ttop * 0.6, (0, s), col), (c + nrm * ttop * 0.3, (0.5, s), col), (c + side * w + nrm * ttop * 0.6, (1, s), col)])
                rows_b.append([(c + side * w, (1, s), col), (c - side * w, (0, s), col)])
            tv = b.sheet(rows_t, SU)
            for i2, row in enumerate(rows_b):
                row[0] = (tv[i2][2], row[0][1], row[0][2]); row[1] = (tv[i2][0], row[1][1], row[1][2])
            b.sheet(rows_b, SU)
    return b.finish()


# ---------------------------------------------------------------- build, export, preview

def build_all():
    pm = pot_mats()
    if STAGE == "fig":
        mats = dict(pm, M_Plant_FigLeaf=plant_mat("M_Plant_FigLeaf", tex_fig_leaf(), True, rough=0.32, spec=0.6),
                    M_Plant_FigStem=plant_mat("M_Plant_FigStem", tex_fig_stem(), False, rough=0.7))
        fn = fig
    elif STAGE == "snake":
        mats = dict(pm, M_Plant_SnakeLeaf=plant_mat("M_Plant_SnakeLeaf", tex_snake_leaf(), False, rough=0.5, spec=0.5))
        fn = snake
    else:
        mats = dict(M_Plant_TerraceGrass=plant_mat("M_Plant_TerraceGrass", tex_terrace_grass(), True, rough=0.65),
                    M_Plant_TerraceSucculent=plant_mat("M_Plant_TerraceSucculent", tex_terrace_succulent(), False, rough=0.55))
        fn = grass
    return [fn(lv, mats) for lv in range(3)]


def bbox(ob):
    vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
    mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    mx = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    return mn, mx


def export(objs):
    lod0, lods = objs[0], {1: objs[1].data, 2: objs[2].data}
    for o in objs[1:]: bpy.data.objects.remove(o, do_unlink=True)

    def prebuilt(d):
        """Stands in for soft.freeze on hero.export's decimated copies: swap in the prebuilt LOD mesh."""
        i = int(d.name.rsplit("_LOD", 1)[1])
        old = d.data
        d.modifiers.clear()
        d.data = lods[i]; d.data.name = d.name
        if old.users == 0: bpy.data.meshes.remove(old)
        return d
    real = hero.soft
    hero.soft = types.SimpleNamespace(freeze=prebuilt)
    try:
        fbx, problems = hero.export([lod0], COLL, ASSET, cls="Foliage", staging=True)
    finally:
        hero.soft = real
    for i in range(3):
        o = bpy.data.objects[f"{ASSET}_LOD{i}"]
        mn, mx = bbox(o)
        print(f"bbox {o.name}: min {tuple(round(x, 3) for x in mn)} max {tuple(round(x, 3) for x in mx)} size {tuple(round(x, 3) for x in (mx - mn))} tris {sum(len(p.vertices) - 2 for p in o.data.polygons)}")
    return fbx


def preview():
    os.makedirs(SHOTS, exist_ok=True)
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try: sc.render.engine = eng; break
        except TypeError: pass
    try: sc.eevee.taa_render_samples = 64
    except Exception: pass
    sc.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.32, 0.30, 0.28, 1); bg.inputs[1].default_value = 0.6
    lods = [bpy.data.objects[f"{ASSET}_LOD{i}"] for i in range(3)]
    grass = STAGE == "grass"
    fz = -0.45 if grass else 0.0
    hs.box("PreviewFloor", (-8, -8, fz - 0.01), (8, 8, fz), mat=hs.material("PreviewFloor", hs.srgb("#8A6E52"), roughness=0.6))
    hs.box("PreviewWall", (-8, 0.9, fz), (8, 0.95, 3.5), mat=hs.material("PreviewWall", hs.srgb("#D8D4CC"), roughness=0.9))
    if grass:
        dm = hs.material("PreviewPlanter", hs.srgb("#2B2E31"), roughness=0.5, metallic=0.8)
        hs.box("PlanterF", (-0.82, -0.22, fz), (0.82, -0.2, 0.03), mat=dm); hs.box("PlanterB", (-0.82, 0.2, fz), (0.82, 0.22, 0.03), mat=dm)
        hs.box("PlanterL", (-0.82, -0.22, fz), (-0.8, 0.22, 0.03), mat=dm); hs.box("PlanterR", (0.8, -0.22, fz), (0.82, 0.22, 0.03), mat=dm)
        hs.box("PlanterSoil", (-0.8, -0.2, -0.05), (0.8, 0.2, 0.0), mat=hs.material("PreviewSoil", hs.srgb("#3B2C22"), roughness=0.95))
    sun = bpy.data.lights.new("Sun", 'SUN'); sun.energy = 4.0; sun.angle = math.radians(3); sun.color = (1.0, 0.86, 0.7)
    so = bpy.data.objects.new("Sun", sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(55), 0, math.radians(-35))
    ar = bpy.data.lights.new("Fill", 'AREA'); ar.energy = 300; ar.size = 3; ar.color = (0.85, 0.9, 1.0)
    ao = bpy.data.objects.new("Fill", ar); sc.collection.objects.link(ao); ao.location = (2.5, -2.5, 2.5)
    ao.rotation_euler = (Vector((0, 0, 0.8)) - ao.location).to_track_quat('-Z', 'Y').to_euler()
    cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("PreviewCam", cd); sc.collection.objects.link(cam); sc.camera = cam
    if STAGE == "fig":
        views = {"full": ((-1.7, -3.0, 1.25), (0, 0, 0.9), 38, (900, 1200)),
                 "crown": ((-0.55, -1.0, 1.55), (0, 0, 1.35), 40, (1200, 1000)),
                 "pot": ((0.5, -0.95, 0.75), (0, 0, 0.42), 45, (1200, 900)),
                 "top": ((0.3, -0.6, 2.6), (0, 0, 1.3), 40, (1000, 1000))}
        spread = 1.2
    elif STAGE == "snake":
        views = {"full": ((-0.9, -1.6, 0.75), (0, 0, 0.4), 40, (1000, 1200)),
                 "close": ((-0.32, -0.55, 0.58), (0, 0, 0.46), 45, (1200, 1000)),
                 "top": ((0.2, -0.45, 1.3), (0, 0, 0.4), 40, (1000, 1000))}
        spread = 0.6
    else:
        views = {"front": ((0, -2.6, 0.75), (0, 0, 0.18), 40, (1600, 800)),
                 "threequarter": ((-1.5, -1.7, 0.9), (0, 0, 0.15), 40, (1400, 900)),
                 "close": ((0.35, -0.8, 0.35), (0.25, 0, 0.12), 45, (1400, 900)),
                 "top": ((0, -0.8, 1.9), (0, 0, 0.0), 40, (1400, 900))}
        spread = 0
    for o in lods[1:]: o.hide_render = True
    def shoot(nm, loc, tgt, lens, res):
        cam.location = loc; cd.lens = lens
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.filepath = os.path.join(SHOTS, f"{ASSET}_{nm}.png")
        bpy.ops.render.render(write_still=True)
        print("preview:", sc.render.filepath)
    for nm, (loc, tgt, lens, res) in views.items(): shoot(nm, loc, tgt, lens, res)
    # LODs side by side (grass: stacked back along Y would hide; shown in turn instead)
    if spread:
        for i, o in enumerate(lods): o.hide_render = False; o.location.x = (i - 1) * spread
        loc, tgt, lens, res = views["full"]
        shoot("lods", (loc[0] * 1.6, loc[1] * 1.6, loc[2]), tgt, lens, (1600, 1000))
    else:
        for i in (1, 2):
            for j, o in enumerate(lods): o.hide_render = j != i
            loc, tgt, lens, res = views["threequarter"]
            shoot(f"LOD{i}", loc, tgt, lens, res)


objs = build_all()
for o in objs: print(o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), "tris")
fbx = export(objs)
tex = sorted(os.listdir(TEXDIR))
print("fbx:", fbx, "textures:", tex)
if PREVIEW: preview()
