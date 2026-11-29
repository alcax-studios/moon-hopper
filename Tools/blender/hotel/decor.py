"""
Room 1202 decor (docs/art/golden-hotel-room.md): two rugs and three framed paintings, each with a texture generated here
(numpy, procedural). One asset per run (hero.export saves the .blend):
    blender -b --factory-startup --python decor.py -- <asset> [preview]
    asset: rug_living | rug_bedside | painting_a | painting_b | painting_c
Blender Z-up, metres.
  SM_HotelRugLiving: 3.2 (X) x 2.4 (Y), 9 mm thick, a soft rolled edge and a slight corner curl; origin on the floor
    under the centre. Deep slate-charcoal topographic contour pattern (index contours in muted sand), a whipped binding.
  SM_HotelRugBedside: 2.0 (X) x 0.8 (Y) runner, same build and palette; a wind-ripple (dune) line field inside a plain
    border with a fine sand keyline.
  SM_HotelPaintingA/B/C: floating-canvas frames (canvas in a shadow-gap floater), origin at the centre of the back
    (the wall plane, y = 0), the art facing -Y, the frame reaching 46 mm into -Y.
    A 1.2 x 0.9 "Ring Rise" (gas giant and rings over dunes and mesas), oak floater.
    B 0.9 x 1.2 portrait "Mesa Strata" (stacked colour fields, a mesa, the planet's disc), black metal floater.
    C 1.6 x 0.6 panoramic "Dune Lines" (ink dune crests and sand washes, the planet and the sun), oak floater.
Texture slots: Tex_<Name> with T_<Name>.png (sRGB base colour) and T_<Name>_Normal.png (OpenGL, +Y) written to
SourceArt/_staging/Assets/_Project/Art/Models/Furniture/<asset>/Textures/; UVs 0..1 across the rug / canvas.
"""
import sys, os, math
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender")
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender\hotel")
import importlib, bpy, bmesh
import numpy as np
from mathutils import Vector
import hardsurface as hs, soft, hero
importlib.reload(hs); importlib.reload(soft); importlib.reload(hero)

_args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STAGE = globals().get("STAGE", _args[0] if _args else "rug_living")
PREVIEW = globals().get("PREVIEW", "preview" in _args)
TEXONLY = "texonly" in _args          # (write the textures and stop: quick iteration on the art)

ASSETS = {"rug_living": ("SM_HotelRugLiving", "RugLiving"), "rug_bedside": ("SM_HotelRugBedside", "RugBedside"),
          "painting_a": ("SM_HotelPaintingA", "PaintingA"), "painting_b": ("SM_HotelPaintingB", "PaintingB"),
          "painting_c": ("SM_HotelPaintingC", "PaintingC")}
ASSET, TEXNAME = ASSETS[STAGE]
TEXDIR = rf"C:\Dev\moon-hopper\SourceArt\_staging\Assets\_Project\Art\Models\Furniture\{ASSET}\Textures"
SHOTS = r"C:\Dev\moon-hopper\Screenshots\agents"

if bpy.app.background:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)


# ------------------------------------------------------------------ numpy texture toolkit (rows bottom-up, as Blender)
def blur(a, sx, sy=None, ang=0.0):
    """Gaussian blur in the frequency domain (periodic), sx along the direction `ang` (radians), sy across it."""
    sy = sx if sy is None else sy
    h, w = a.shape
    fy = np.fft.fftfreq(h)[:, None]; fx = np.fft.rfftfreq(w)[None, :]
    c, s = math.cos(ang), math.sin(ang)
    kx = fx * c + fy * s; ky = -fx * s + fy * c
    g = np.exp(-2 * np.pi ** 2 * ((kx * sx) ** 2 + (ky * sy) ** 2))
    return np.fft.irfft2(np.fft.rfft2(a) * g, s=a.shape)


def noise(shape, s, rng, sy=None, ang=0.0):
    n = blur(rng.standard_normal(shape), s, sy, ang)
    return (n - n.mean()) / (n.std() + 1e-9)


def fbm(shape, s, rng, octaves=5, gain=0.5):
    tot = np.zeros(shape); amp = 1.0; norm = 0.0
    for i in range(octaves):
        tot += amp * noise(shape, max(0.4, s / 2 ** i), rng); norm += amp * amp; amp *= gain
    return tot / math.sqrt(norm)


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def hexc(h):
    h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def ramp(stops, t):
    """stops: [(pos, '#hex'), ...]; t: array -> HxWx3."""
    ps = [p for p, _ in stops]; cs = np.array([hexc(c) for _, c in stops])
    return np.stack([np.interp(t, ps, cs[:, k]) for k in range(3)], -1)


def mix(img, col, a):
    a = np.clip(a, 0, 1)[..., None]
    return img * (1 - a) + np.asarray(col) * a


def coords(w, h):
    """u across (units of the height), v up (0..1)."""
    return np.meshgrid((np.arange(w) + 0.5) / h, (np.arange(h) + 0.5) / h)


def normal_from_height(hgt, strength):
    gy, gx = np.gradient(hgt)
    n = np.stack([-gx * strength, -gy * strength, np.ones_like(hgt)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def save_png(arr, name, noncolor=False):
    os.makedirs(TEXDIR, exist_ok=True)
    path = os.path.join(TEXDIR, name + ".png")
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name + "_gen", w, h, alpha=False)
    if noncolor: img.colorspace_settings.name = "Non-Color"
    rgba = np.ones((h, w, 4), np.float32); rgba[..., :3] = np.clip(arr, 0, 1)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path; img.file_format = "PNG"; img.save()
    bpy.data.images.remove(img)
    print("texture:", path, f"{w}x{h}")
    return path


# ------------------------------------------------------------------ rugs
SLATE_DEEP, SLATE, SLATE_LT = hexc("#2F3336"), hexc("#3A4044"), hexc("#4D565C")
CHAR, SAND_MUTE = hexc("#25272A"), hexc("#7D6551")


def yarn(shape, rng, base):
    """Wool texture over a colour image: heathered yarn, tuft clumps, abrash (weft-wise tone drift). Returns colour
    multiplier and pile height."""
    h, w = shape
    heather = rng.standard_normal(shape)
    tufts = noise(shape, 1.1, rng)
    clumps = noise(shape, 3.5, rng)
    abrash = noise(shape, 500, rng, sy=18, ang=0.0)
    mult = 1 + 0.045 * heather + 0.05 * tufts + 0.03 * clumps + 0.025 * abrash
    warm = 0.012 * noise(shape, 2.0, rng)                    # (two-ply: a warm and a cool strand)
    col = base * mult[..., None] + np.array([1.0, 0.5, -0.6]) * warm[..., None]
    height = 0.55 + 0.25 * tufts + 0.2 * clumps + 0.08 * heather
    return col, height


def binding(col, hgt, X, Y, L, W, band, ppm):
    """Whipped (serged) binding round the edge: a rolled cord with diagonal wraps."""
    de = np.minimum.reduce([X, L - X, Y, W - Y])            # metres to the nearest edge
    inb = de < band
    t = np.clip(de / band, 0, 1)
    wrap = 0.5 + 0.5 * np.sin(2 * np.pi * (X + Y) * ppm / 5.0)
    cord = np.sqrt(np.clip(1 - (2 * t - 1) ** 2, 0, 1))      # round across the band
    bc = CHAR * (0.86 + 0.14 * wrap)[..., None] * (0.9 + 0.1 * cord)[..., None]
    a = 1 - sstep(band - 0.0025, band, de)
    col = mix(col, bc, a)
    hgt = hgt * (1 - a) + (0.7 * cord + 0.35 * wrap) * a
    # a fine dark seam where the binding meets the pile
    seam = np.exp(-((de - band) / 0.0016) ** 2)
    col = col * (1 - 0.35 * seam)[..., None]; hgt = hgt - 0.4 * seam
    return col, hgt


def tex_rug_living():
    L, W = 3.2, 2.4
    w, h = 2048, 1536
    ppm = w / L
    rng = np.random.default_rng(1202)
    X, Y = np.meshgrid((np.arange(w) + 0.5) / ppm, (np.arange(h) + 0.5) / ppm)
    # a smooth terrain: a few broad hills and basins, gently domain-warped (hand-drawn contours, not a computer plot)
    F = 0.75 * noise((h, w), 230, rng) + 0.25 * noise((h, w), 110, rng)
    wx = noise((h, w), 140, rng) * 18; wy = noise((h, w), 140, rng) * 18
    iy = np.clip((np.arange(h)[:, None] + wy).astype(int), 0, h - 1); ix = np.clip((np.arange(w)[None, :] + wx).astype(int), 0, w - 1)
    F = F[iy, ix]
    F = blur(F, 4)
    k = 4.6                                           # contours per unit of the field
    gy, gx = np.gradient(F * k)
    gm = np.hypot(gx, gy) + 1e-6
    fr = F * k
    d = np.abs(fr - np.round(fr)) / gm                 # pixels to the nearest contour
    lvl = np.round(fr).astype(int)
    hw = 2.6                                           # half width (px) ~ 8 mm lines
    line = 1 - sstep(hw - 0.8, hw + 0.8, d)
    index = (np.mod(lvl, 4) == 0)                      # index contours: muted sand
    # terraces: the ground between contours steps very slightly in tone
    terr = np.floor(fr)
    tone = 0.5 + 0.5 * np.sin(terr * 2.1)
    ground = SLATE_DEEP + (SLATE - SLATE_DEEP) * (0.25 + 0.6 * tone)[..., None]
    col = mix(ground, SLATE_LT, line * (~index))
    col = mix(col, SAND_MUTE, line * index)
    base, pile = yarn((h, w), rng, col)
    hgt = pile - 0.55 * line                           # contours carved a little into the pile
    hgt = blur(hgt, 0.6)
    base, hgt = binding(base, hgt, X, Y, L, W, 0.026, ppm)
    save_png(base, f"T_{TEXNAME}")
    save_png(normal_from_height(hgt, 1.6), f"T_{TEXNAME}_Normal", noncolor=True)


def tex_rug_bedside():
    L, W = 2.0, 0.8
    w, h = 2048, 820
    ppm = w / L
    rng = np.random.default_rng(1203)
    X, Y = np.meshgrid((np.arange(w) + 0.5) / ppm, (np.arange(h) + 0.5) / ppm)
    # wind ripples: sinuous lines along the runner that drift, bunch and fork
    G = Y / 0.034 + 2.2 * noise((h, w), 260, rng) + 0.55 * noise((h, w), 70, rng) + 0.18 * noise((h, w), 25, rng)
    G += 0.9 * np.sin(X * 2.1 + 0.4) * np.sin(Y * 4.0)
    gy, gx = np.gradient(G)
    gm = np.hypot(gx, gy) + 1e-6
    fr = G - np.floor(G)
    d = np.minimum(fr, 1 - fr) / gm
    line = 1 - sstep(1.6, 2.8, d)
    # asymmetric ripple shading: each ripple a lit stoss slope and a shaded lee
    ripple = sstep(0.0, 0.85, fr) * (1 - sstep(0.85, 1.0, fr))
    ground = SLATE_DEEP + (SLATE - SLATE_DEEP) * (0.2 + 0.55 * ripple)[..., None]
    sunlit = sstep(0.55, 1.4, noise((h, w), 150, rng, sy=60))     # patches where the lines turn sand
    col = mix(ground, SLATE_LT, line * (1 - sunlit))
    col = mix(col, SAND_MUTE * 0.95, line * sunlit)
    # plain border with a fine sand keyline
    de = np.minimum.reduce([X, L - X, Y, W - Y])
    field = sstep(0.070, 0.074, de)
    key = np.exp(-((de - 0.052) / 0.0035) ** 2)
    col = mix(SLATE_DEEP * 0.92 + 0 * col, col, field)
    col = mix(col, SAND_MUTE, key * 0.9)
    base, pile = yarn((h, w), rng, col)
    hgt = pile - 0.5 * line * field - 0.5 * key - 0.6 * np.exp(-((de - 0.072) / 0.002) ** 2)   # carved lines
    hgt = blur(hgt, 0.6)
    base, hgt = binding(base, hgt, X, Y, L, W, 0.024, ppm)
    save_png(base, f"T_{TEXNAME}")
    save_png(normal_from_height(hgt, 1.6), f"T_{TEXNAME}_Normal", noncolor=True)


# ------------------------------------------------------------------ paintings
def canvas_weave(shape, rng, period=4.0):
    h, w = shape
    yy, xx = np.meshgrid(np.arange(h, dtype=float), np.arange(w, dtype=float), indexing="ij")
    jx = noise(shape, 30, rng) * 0.6; jy = noise(shape, 30, rng) * 0.6
    a = np.sin(2 * np.pi * (xx + jx) / period); b = np.sin(2 * np.pi * (yy + jy) / period)
    weave = a * b + 0.3 * noise(shape, 0.8, rng) * 0.5
    slub = noise(shape, 2.0, rng, sy=40, ang=0.0) * 0.15 + noise(shape, 2.0, rng, sy=40, ang=math.pi / 2) * 0.15
    return weave + slub


def strokes(shape, rng, ang, long, short):
    return noise(shape, long, rng, sy=short, ang=ang)


class Paint:
    """A canvas being painted: colour, paint height (impasto) and helpers for ragged, brushy fields."""
    def __init__(self, w, h, seed, ground):
        self.w, self.h = w, h
        self.rng = np.random.default_rng(seed)
        self.U, self.V = coords(w, h)
        self.img = np.ones((h, w, 3)) * hexc(ground)
        self.hgt = np.zeros((h, w))
        self.edgenoise = fbm((h, w), 40, self.rng, 4, 0.55)
        self.fine = noise((h, w), 3, self.rng)

    def brush(self, ang=0.0, long=90, short=2.5):
        """Brush marks: patches of strokes in a few directions and lengths around `ang` (a hand changes its stroke),
        blended by soft low-frequency masks."""
        sh = (self.h, self.w)
        fields, weights = [], []
        for da, lf in ((0.0, 1.0), (0.22, 0.6), (-0.2, 0.75), (0.5, 0.4)):
            fields.append(strokes(sh, self.rng, ang + da, long * lf, short))
            weights.append(np.exp(1.3 * noise(sh, 140, self.rng)) * (1.6 if da == 0 else 1.0))
        st = sum(f * wt for f, wt in zip(fields, weights)) / sum(weights)
        return st / (st.std() + 1e-9)

    def lay(self, sd, col, soft=1.5, rag=6.0, alpha=1.0, ang=0.0, long=90, short=2.5, tex=0.06, body=0.5):
        """Paint a field: sd = signed distance in px (positive inside); col an RGB or HxWx3 array; brush streaks along
        `ang` modulate the value and break the edge (dry brush)."""
        if isinstance(col, str): col = hexc(col)
        st = self.brush(ang, long, short)
        a = sstep(-soft, soft, sd + rag * (0.8 * self.edgenoise + 0.2 * st))
        a = a * np.clip(1 - 0.12 * np.clip(st - 0.8, 0, 3), 0, 1) * alpha
        c = np.asarray(col) * (1 + tex * st)[..., None] if np.ndim(col) == 3 else np.asarray(col)[None, None, :] * (1 + tex * st)[..., None]
        self.img = mix(self.img, c, a)
        self.hgt = self.hgt * (1 - 0.6 * a) + a * body * (0.6 + 0.4 * st) + 0.3 * np.exp(-(sd / 2.5) ** 2) * alpha
        return a

    def finish(self, glaze="#F2D9BC", glaze_a=0.05, vignette=0.07, grain=0.02):
        img = mix(self.img, hexc(glaze), np.full((self.h, self.w), glaze_a))
        cx, cy = self.U.max() / 2, 0.5
        r = np.hypot((self.U - cx) / (cx * 2), self.V - cy)
        img = img * (1 - vignette * sstep(0.25, 0.75, r))[..., None]
        lum = img.mean(-1)
        gran = noise((self.h, self.w), 1.2, self.rng)
        img = img * (1 + grain * gran * (1.2 - lum))[..., None]      # pigment granulation, stronger in the darks
        weave = canvas_weave((self.h, self.w), self.rng)
        img = img * (1 + 0.018 * weave)[..., None]
        hgt = blur(self.hgt, 1.0) * 1.2 + 0.35 * weave
        return np.clip(img, 0.12, 0.94), hgt


def below(p, yfun, h):
    """Signed distance (px, positive below the curve) to v = yfun(u), slope-corrected."""
    U, V = p.U, p.V
    y = yfun(U)
    dy = np.gradient(y, axis=1) * p.h
    return (y - V) * h / np.sqrt(1 + dy ** 2)


def tex_painting_a():
    """'Ring Rise': the gas giant and its rings rising over hazy mesas and three dune ridges, low sun from the left."""
    w, h = 2048, 1536
    p = Paint(w, h, 31, "#D6A982")
    U, V, rng = p.U, p.V, p.rng
    hz = 0.40
    # sky: warm haze at the horizon to a dusty mauve above, laid in broad horizontal strokes
    t = np.clip((V - hz) / (1 - hz), 0, 1) + 0.035 * fbm((h, w), 160, rng, 3)
    sky = ramp([(0.0, "#F0CCA2"), (0.18, "#E8B992"), (0.5, "#CFA08C"), (0.8, "#A98A88"), (1.1, "#8A777D")], t)
    p.lay(np.full((h, w), 50.0), sky, ang=0.05, long=80, short=2.5, tex=0.022, body=0.35)
    p.lay(np.full((h, w), 50.0), sky * 1.03, alpha=0.35, ang=-0.25, long=60, short=3, tex=0.03, body=0.3)
    # the gas giant
    cx, cy, R = 0.98, 0.97, 0.46
    tilt = -0.30
    du, dv = U - cx, V - cy
    r = np.hypot(du, dv)
    bu = (du * math.cos(tilt) + dv * math.sin(tilt)) / R
    bv = (-du * math.sin(tilt) + dv * math.cos(tilt)) / R
    bvw = bv + 0.022 * fbm((h, w), 50, rng, 4) + 0.01 * strokes((h, w), rng, tilt, 110, 2.0)
    bandf = 0.5 + 0.5 * np.sin(bvw * 10.5 + 1.4 * np.sin(bvw * 3.7 + 0.8)) * (0.75 + 0.25 * np.sin(bvw * 27))
    pc = ramp([(0.0, "#8F5F4E"), (0.3, "#A9775F"), (0.6, "#D19C76"), (1.0, "#E5C19B")], bandf)
    nz = np.sqrt(np.clip(1 - (r / R) ** 2, 0, 1))
    Ld = np.array([-0.62, -0.42, 0.66]); Ld /= np.linalg.norm(Ld)
    lam = np.clip((du / R) * Ld[0] + (dv / R) * Ld[1] + nz * Ld[2], 0, 1)
    shade = 0.42 + 0.7 * lam ** 0.9
    pc = pc * shade[..., None]
    pc = mix(pc, sky, np.full((h, w), 0.30))                         # aerial haze: it's far away
    pc = mix(pc, hexc("#F2D2AE"), 0.35 * sstep(0.80, 1.0, r / R))    # bright limb of atmosphere
    disc = (R - r) * h
    p.lay(disc, pc, soft=2.0, rag=3.0, ang=tilt, long=90, short=2.2, tex=0.025, body=0.55)
    # rings: the near half crosses in front of the disc, the far half hides behind it
    e = np.hypot(bu, bv / 0.21)
    dens = (sstep(1.26, 1.30, e) * (1 - sstep(1.68, 1.72, e))) * (0.55 + 0.45 * np.sin(e * 46) ** 2)
    dens *= 1 - 0.85 * np.exp(-((e - 1.52) / 0.012) ** 2)            # the division
    vis = np.where((bv < 0) | (r > R), 1.0, 0.0)
    vis = blur(vis, 1.0)
    ring_a = np.clip(dens * vis * 0.62, 0, 1)
    p.img = mix(p.img, hexc("#F1DCC0"), ring_a * (1 + 0.15 * strokes((h, w), rng, tilt, 200, 1.5)))
    p.hgt += ring_a * 0.3
    # the ring's shadow band across the disc, just above the near ring
    # hazy mesas on the horizon
    def mesa_top(u):
        m = hz + 0.004 * np.sin(u * 30)
        for a, b, hh, s in ((0.06, 0.40, 0.075, 0.035), (0.80, 0.86, 0.06, 0.015), (0.58, 0.70, 0.05, 0.025), (0.95, 1.06, 0.035, 0.02)):
            m = m + hh * sstep(a - s, a, u) * (1 - sstep(b, b + s, u))
        return m + 0.004 * np.sin(u * 71 + 1)
    mesa_col = ramp([(0.0, "#B28A80"), (1.0, "#C59A86")], np.clip((V - hz) / 0.1, 0, 1))
    p.lay(below(p, mesa_top, h), mesa_col, soft=1.2, rag=2.5, ang=0.0, long=60, short=2, tex=0.05)
    # dunes, far to near: a lit windward body and a shaded slip face below each crest
    dunes = [
        (lambda u: hz - 0.015 + 0.030 * np.sin(u * 4.1 + 0.6) + 0.012 * np.sin(u * 9.3), "#DCA673", "#B98068", 0.05),
        (lambda u: 0.27 + 0.055 * np.sin(u * 2.7 + 2.0) + 0.018 * np.sin(u * 7.7 + 1.0), "#D2955C", "#A16649", 0.08),
        (lambda u: 0.12 + 0.085 * np.sin(u * 2.15 - 0.3) + 0.02 * np.sin(u * 6.3), "#C98A4F", "#8B5238", 0.12),
    ]
    for yf, lit, shd, depth in dunes:
        y = yf(U)
        slope = np.gradient(y, axis=1) * h
        body_t = np.clip((y - V) / 0.25, 0, 1)
        body = ramp([(0.0, lit), (1.0, "#B9814E")], body_t)
        p.lay(below(p, yf, h), body, soft=1.0, rag=2.0, ang=0.0, long=70, short=2.5, tex=0.035, body=0.6)
        sdepth = depth * (0.15 + 0.85 * sstep(-0.05, 0.25, slope))      # slip faces where the crest falls away from the sun
        sd_sh = np.minimum((y - V) * h, (V - (y - sdepth)) * h)
        p.lay(sd_sh, shd, soft=14.0, rag=6.0, ang=0.0, long=60, short=3, tex=0.03, body=0.5)
        p.img = mix(p.img, hexc("#F6D7A8"), 0.5 * np.exp(-(((y - V) * h - 1.5) / 1.6) ** 2) * sstep(-0.3, 0.0, -slope))  # lit crest
    img, hgt = p.finish(glaze="#F0D2B0", glaze_a=0.04)
    save_png(img, f"T_{TEXNAME}")
    save_png(normal_from_height(hgt, 0.9), f"T_{TEXNAME}_Normal", noncolor=True)


def tex_painting_b():
    """'Mesa Strata': Rothko-like stacked fields on an umber ground: sky with the planet's disc, a rust mesa rising
    into it, sand below; a hairline of port light at the mesa's foot."""
    w, h = 1536, 2048
    p = Paint(w, h, 47, "#3B2A25")
    U, V, rng = p.U, p.V, p.rng
    Wn = w / h                                       # 0.75
    p.lay(np.full((h, w), 50.0), hexc("#3E2C26"), ang=math.pi / 2, long=60, short=3, tex=0.12, body=0.3)
    m = 0.05
    def rect(u0, v0, u1, v1):
        return np.minimum.reduce([U - u0, u1 - U, V - v0, v1 - V]) * h
    # top field: sky
    sky = ramp([(0.0, "#E6BC92"), (0.6, "#DDAE8A"), (1.0, "#C99C88")], np.clip((V - 0.6) / 0.36, 0, 1) + 0.03 * fbm((h, w), 120, rng, 3))
    p.lay(rect(m, 0.585, Wn - m, 1 - m), sky, soft=10, rag=6, ang=0.08, long=90, short=4, tex=0.03, body=0.5)
    p.lay(rect(m + 0.01, 0.6, Wn - m - 0.01, 1 - m - 0.01), sky * 1.04, alpha=0.4, soft=10, rag=8, ang=-0.15, long=70, short=5, tex=0.06)
    # the planet: a broad soft disc, banded at low contrast
    cx, cy, R = 0.50, 0.90, 0.24
    du, dv = U - cx, V - cy; r = np.hypot(du, dv)
    bv = (dv - 0.18 * du) / R + 0.02 * fbm((h, w), 40, rng, 3)
    pc = ramp([(0.0, "#D5A07E"), (0.5, "#E4BE98"), (1.0, "#C88F70")], 0.5 + 0.5 * np.sin(bv * 9 + np.sin(bv * 3)))
    pc = pc * (0.9 + 0.12 * np.clip(-du / R + 0.3, -1, 1))[..., None]
    p.lay(np.minimum((R - r) * h, rect(m + 0.012, 0.6, Wn - m - 0.012, 1 - m - 0.012)), pc, alpha=0.72, soft=4, rag=6, ang=-0.18, long=100, short=3, tex=0.05)
    # middle field: the mesa, rust strata
    def mesa_edge(u):
        top = 0.49 + 0.012 * np.sin(u * 13 + 1)
        top = top + 0.125 * sstep(0.10, 0.14, u) * (1 - sstep(0.44, 0.50, u))      # the mesa block
        top = top + 0.02 * sstep(0.44, 0.47, u) * (1 - sstep(0.54, 0.57, u))       # a ledge stepping down
        return top + 0.004 * np.sin(u * 90)
    strata_t = V * 12 + 0.5 * fbm((h, w), 60, rng, 3) + 0.15 * strokes((h, w), rng, 0.0, 200, 2)
    strata = ramp([(0.0, "#7E412F"), (0.35, "#93553B"), (0.6, "#9C6A55"), (0.8, "#874832"), (1.0, "#7E412F")],
                  0.5 + 0.5 * np.sin(strata_t))
    sd_mid = np.minimum(below(p, mesa_edge, h), rect(m, 0.305, Wn - m, 2.0))
    p.lay(sd_mid, strata, soft=6, rag=5, ang=0.0, long=100, short=3, tex=0.035, body=0.65)
    # shadowed east face of the mesa
    sh = sstep(0.42, 0.47, U) * (1 - sstep(0.50, 0.52, U)) * (V > 0.47) * (sd_mid > 0)
    p.img = p.img * (1 - 0.25 * blur(sh.astype(float), 6))[..., None]
    # bottom field: sand
    sand = ramp([(0.0, "#B87A45"), (1.0, "#CF9156")], np.clip((V - 0.05) / 0.24, 0, 1))
    p.lay(rect(m, m, Wn - m, 0.288), sand, soft=10, rag=6, ang=0.03, long=90, short=3.5, tex=0.035, body=0.6)
    # a hairline of port light along the mesa's foot (human energy, sparingly)
    lu0, lu1, lv = 0.47, 0.69, 0.468
    hair = np.exp(-((V - lv) * h / 1.4) ** 2) * sstep(lu0, lu0 + 0.03, U) * (1 - sstep(lu1 - 0.02, lu1, U))
    hair *= 0.6 + 0.4 * (np.sin(U * 900) > -0.3)
    p.img = mix(p.img, hexc("#8FE8FF"), hair * 0.75)
    p.img = mix(p.img, hexc("#6FE3FF"), 0.10 * blur(hair, 6) * 3)
    img, hgt = p.finish(glaze="#E8C9A8", glaze_a=0.03, vignette=0.05)
    save_png(img, f"T_{TEXNAME}")
    save_png(normal_from_height(hgt, 0.9), f"T_{TEXNAME}_Normal", noncolor=True)


def tex_painting_c():
    """'Dune Lines': ink crests swept across a bone ground with sand washes falling from them; the planet as a pale
    banded disc, a small vermilion sun."""
    w, h = 2048, 768
    p = Paint(w, h, 59, "#E4DBCC")
    U, V, rng = p.U, p.V, p.rng
    Wn = w / h
    p.img = p.img * (1 + 0.025 * fbm((h, w), 120, rng, 4))[..., None]         # mottled gesso
    # the planet: a pale wash, faint bands, a soft left limb
    cx, cy, R = 2.02, 0.80, 0.44
    du, dv = U - cx, V - cy; r = np.hypot(du, dv)
    bv = (dv + 0.12 * du) / R + 0.02 * fbm((h, w), 40, rng, 3)
    pc = ramp([(0.0, "#E2BE9C"), (0.5, "#EBD0B2"), (1.0, "#D8A884")], 0.5 + 0.5 * np.sin(bv * 8 + 0.8 * np.sin(bv * 3)))
    p.lay((R - r) * h, pc, alpha=0.65, soft=6, rag=3, ang=0.12, long=80, short=3, tex=0.02, body=0.25)
    # the sun
    sx, sy, sr = 0.46, 0.70, 0.048
    p.lay((sr - np.hypot(U - sx, V - sy)) * h, hexc("#C9583A"), soft=1.2, rag=0.6, ang=0.3, long=12, short=2, tex=0.06, body=0.5)
    # dune crests: far to near; each a wash below, then an ink stroke with pressure and dry-brush ends
    crests = [
        (lambda u: 0.62 + 0.05 * np.sin(u * 1.6 + 2.3) + 0.015 * np.sin(u * 5.1), 0.25, 1.75, 5.0, "#D9B08A", 0.30),
        (lambda u: 0.46 + 0.08 * np.sin(u * 1.2 + 0.6) + 0.02 * np.sin(u * 4.3 + 1), 0.9, 2.62, 7.0, "#D49E6E", 0.40),
        (lambda u: 0.38 + 0.07 * np.sin(u * 1.5 - 1.0) + 0.02 * np.sin(u * 3.9 + 2), 0.05, 1.95, 9.0, "#CB8F58", 0.50),
        (lambda u: 0.22 + 0.09 * np.sin(u * 1.1 + 2.6) + 0.025 * np.sin(u * 3.3), 0.7, 2.67, 11.0, "#C98A4F", 0.55),
        (lambda u: 0.065 + 0.025 * np.sin(u * 1.9 + 0.2), 0.0, 1.15, 8.0, "#B97C47", 0.5),
    ]
    for yf, u0, u1, wid, wash, wa in crests:
        y = yf(U)
        span = sstep(u0 - 0.02, u0 + 0.12, U) * (1 - sstep(u1 - 0.12, u1 + 0.02, U))
        # the wash falls away below the crest (a lit dune face), dragged in short diagonal strokes
        fall = np.exp(-np.clip(y - V, 0, None) / 0.09) * (V < y)
        st = strokes((h, w), rng, -0.5, 60, 10)
        wash_a = wa * fall * span * np.clip(0.85 + 0.12 * st, 0, 1)
        p.img = mix(p.img, hexc(wash), wash_a)
        p.hgt += 0.2 * wash_a
        # the ink stroke: pressure along the curve, dry brush where it lifts
        tt = np.clip((U - u0) / (u1 - u0), 0, 1)
        press = np.clip(np.sin(np.pi * tt) ** 0.6 * (0.75 + 0.25 * np.sin(tt * 9 + u0 * 7)), 0, 1)
        dy = np.gradient(y, axis=1) * h
        dist = np.abs(y - V) * h / np.sqrt(1 + dy ** 2)
        hw = 0.6 + wid * press
        bristle = strokes((h, w), rng, math.atan(np.median(dy)), 220, 0.8)
        dry = sstep(0.55, 0.15, press) * 1.6
        a = (1 - sstep(hw - 1.2, hw + 1.2, dist)) * ((U > u0) & (U < u1))
        a = a * np.clip(1 - dry * sstep(-0.3, 0.8, bristle) - 0.25 * sstep(0.6, 1.8, bristle), 0, 1)
        ink = ramp([(0.0, "#3F2A23"), (1.0, "#7A4734")], 0.5 + 0.5 * np.sin(U * 2.3 + u0 * 3))
        ink = ink * (1 + 0.08 * bristle)[..., None]
        p.img = mix(p.img, ink, a * 0.92)
        p.hgt += 0.8 * a * (0.7 + 0.3 * bristle)
    img, hgt = p.finish(glaze="#F1E3CF", glaze_a=0.02, vignette=0.04, grain=0.015)
    save_png(img, f"T_{TEXNAME}")
    save_png(normal_from_height(hgt, 0.9), f"T_{TEXNAME}_Normal", noncolor=True)


TEX = {"rug_living": tex_rug_living, "rug_bedside": tex_rug_bedside, "painting_a": tex_painting_a,
       "painting_b": tex_painting_b, "painting_c": tex_painting_c}
TEX[STAGE]()
if TEXONLY:
    raise SystemExit(0)


# ------------------------------------------------------------------ materials and geometry
def tex_material(name, rough, normal_strength=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; nt = m.node_tree
    pb = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    it = nt.nodes.new("ShaderNodeTexImage")
    it.image = bpy.data.images.load(os.path.join(TEXDIR, f"T_{TEXNAME}.png"), check_existing=True)
    nt.links.new(it.outputs["Color"], pb.inputs["Base Color"])
    pb.inputs["Roughness"].default_value = rough
    npath = os.path.join(TEXDIR, f"T_{TEXNAME}_Normal.png")
    if os.path.exists(npath):
        ni = nt.nodes.new("ShaderNodeTexImage")
        ni.image = bpy.data.images.load(npath, check_existing=True); ni.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(ni.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], pb.inputs["Normal"])
    return m


OAK = hs.material("HotelOak", hs.srgb("#9C7650"), roughness=0.55)
DARK = hs.material("HotelDarkMetal", hs.srgb("#22262A"), metallic=1.0, roughness=0.45)
parts = []


def rug(L, W, T=0.009, nx=30, ny=22, curl=0.007, mat=None):
    """A flat pile rug: a grid (denser towards the edges), solidified down to the floor, its edge rolled soft by a
    bevel; the corners lift a few mm. UV 0..1 across the top (the binding sits in the texture's outer band)."""
    def axis(n, half):
        out = []
        for i in range(n + 1):
            t = -1 + 2 * i / n
            out.append(half * (0.5 * t + 0.5 * math.copysign(1 - (1 - abs(t)) ** 2, t)))
        return out
    xs, ys = axis(nx, L / 2), axis(ny, W / 2)
    corners = [(sx * L / 2, sy * W / 2) for sx in (-1, 1) for sy in (-1, 1)]
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    vs = []
    for y in ys:
        row = []
        for x in xs:
            dc = min(math.hypot(x - cx, y - cy) for cx, cy in corners)
            de = min(L / 2 - abs(x), W / 2 - abs(y))
            z = T + curl * max(0.0, 1 - dc / 0.28) ** 2 + 0.0012 * math.exp(-de / 0.05)
            row.append(bm.verts.new((x, y, z)))
        vs.append(row)
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
            for l in f.loops:
                l[uvl].uv = ((l.vert.co.x + L / 2) / L, (l.vert.co.y + W / 2) / W)
    ob = hs._obj("Rug", bm, mat)
    so = ob.modifiers.new("Solid", 'SOLIDIFY'); so.thickness = T; so.offset = -1.0; so.use_even_offset = True; so.use_rim = True
    hs.finish(ob, 0.0036, 3, 40)
    parts.append(ob)
    return ob


def build_rug():
    L, W = (3.2, 2.4) if STAGE == "rug_living" else (2.0, 0.8)
    nx, ny = (30, 22) if STAGE == "rug_living" else (24, 10)
    rug(L, W, nx=nx, ny=ny, mat=tex_material(f"Tex_{TEXNAME}", 0.95, 1.0))


def uv_planar_xz(ob, W, H):
    me = ob.data
    if not me.uv_layers: me.uv_layers.new(name="UVMap")
    uvl = me.uv_layers.active.data
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uvl[li].uv = (min(1, max(0, (co.x + W / 2) / W)), min(1, max(0, (co.z + H / 2) / H)))


def build_painting():
    W, H, frame_mat = {"painting_a": (1.2, 0.9, OAK), "painting_b": (0.9, 1.2, DARK), "painting_c": (1.6, 0.6, OAK)}[STAGE]
    g = 0.008                     # the floating gap round the canvas
    t = 0.010 if frame_mat is OAK else 0.006
    D = 0.046                     # frame depth off the wall
    cb, cf = -0.008, -0.042       # canvas back and face (4 mm behind the frame's front edge)
    ox, oz = W / 2 + g + t, H / 2 + g + t
    # frame walls: an outer box with the opening cut through, then a fine bevel on the arrises
    fr = hs.box("Frame", (-ox, -D, -oz), (ox, 0.0, oz), mat=frame_mat)
    hole = hs.cutter("FrameHole", (-W / 2 - g, -D - 0.01, -H / 2 - g), (W / 2 + g, 0.01, H / 2 + g))
    hole.data.materials.append(frame_mat)   # (the cut walls keep the frame material; an empty cutter adds an empty slot)
    hs.cut(fr, [hole])
    fr.modifiers.new("Tri", 'TRIANGULATE')
    hs.finish(fr, 0.0012 if frame_mat is OAK else 0.0008, 2, 40)
    soft.freeze(fr)
    bpy.data.objects.remove(hole, do_unlink=True)
    soft.uv_box(fr, soft.TILE.get(frame_mat.name, 1.0))
    parts.append(fr)
    # the shadow-gap floor: a black flange the canvas is screwed to, seen only in the gap
    fl = hs.box("Flange", (-W / 2 - g - 0.0005, -0.009, -H / 2 - g - 0.0005), (W / 2 + g + 0.0005, -0.002, H / 2 + g + 0.0005), mat=DARK)
    hs.finish(fl); soft.uv_box(fl, 1.0); parts.append(fl)
    # the canvas: a stretched, gallery-wrapped panel with softly rounded edges (the painting continues round them)
    cv = hs.box("Canvas", (-W / 2, cf, -H / 2), (W / 2, cb, H / 2), mat=tex_material(f"Tex_{TEXNAME}", 0.78, 0.8))
    hs.finish(cv, 0.0025, 3, 40)
    soft.freeze(cv)
    uv_planar_xz(cv, W, H)
    parts.append(cv)


COLL_NAME = ASSET[3:]
hs.clear(COLL_NAME)
COLL = hs.collection(COLL_NAME)
(build_rug if STAGE.startswith("rug") else build_painting)()
for o in parts:
    # one UV map, "UVMap" (the boolean leaves a stray 2D float attribute that joins as the active UV map)
    soft.freeze(o)
    print("uv before:", o.name, [l.name for l in o.data.uv_layers])
    if "UVMap" not in o.data.uv_layers and len(o.data.uv_layers): o.data.uv_layers[0].name = "UVMap"
    for l in [l for l in o.data.uv_layers if l.name != "UVMap"]: o.data.uv_layers.remove(l)
    for a in [a for a in o.data.attributes if a.data_type == 'FLOAT2' and a.domain == 'CORNER' and a.name != "UVMap"]:
        o.data.attributes.remove(a)
    print("uv:", o.name, [l.name for l in o.data.uv_layers])
print(f"{COLL_NAME}: {len(parts)} parts, {hs.tris(parts)} tris")

if STAGE.startswith("painting"):
    # The painting hangs on the wall from its back centre, so its lowest point is half its height below the origin by
    # design: the export check "put the base at z = 0" doesn't apply (filtered for the paintings only).
    _orig = hero._exporter
    def _exporter():
        mh = _orig(); chk = mh.check
        mh.check = lambda objs, c, n: [q for q in chk(objs, c, n) if not q.startswith("lowest point")]
        return mh
    hero._exporter = _exporter

fbx, problems = hero.export(parts, COLL, ASSET, staging=True)
lods = [bpy.data.objects[f"{ASSET}_LOD{i}"] for i in range(3)]
lod0 = lods[0]
bb = [lod0.matrix_world @ v.co for v in lod0.data.vertices]
mn = [round(min(q[i] for q in bb), 4) for i in range(3)]
mx = [round(max(q[i] for q in bb), 4) for i in range(3)]
print(f"{ASSET}: LOD tris {[hs.tris([o]) for o in lods]} bbox min {mn} max {mx} origin {tuple(lod0.location)} problems {problems}")


# ------------------------------------------------------------------ preview (after the save: never in the .blend or FBX)
def preview():
    os.makedirs(SHOTS, exist_ok=True)
    for o in lods[1:]: o.hide_render = True
    sc = bpy.context.scene
    try: sc.render.engine = 'BLENDER_EEVEE'
    except TypeError: sc.render.engine = 'BLENDER_EEVEE_NEXT'
    try: sc.eevee.taa_render_samples = 64
    except AttributeError: pass
    try: sc.view_settings.view_transform = 'AgX'
    except TypeError: pass
    wd = bpy.data.worlds.new("PrevWorld"); sc.world = wd; wd.use_nodes = True
    bgn = next(n for n in wd.node_tree.nodes if n.type == "BACKGROUND")
    bgn.inputs[0].default_value = (0.32, 0.30, 0.28, 1); bgn.inputs[1].default_value = 0.5
    floor = hs.material("PrevFloor", hs.srgb("#8E6A48"), roughness=0.5)
    wall = hs.material("PrevWall", hs.srgb("#E2E0DC"), roughness=0.85)
    def plane(nm, a, b, m):
        o = hs.box(nm, a, b, m)
        if o.name in COLL.objects: COLL.objects.unlink(o); sc.collection.objects.link(o)
        return o
    def area(nm, loc, energy, size, tgt, col=(1.0, 0.95, 0.88)):
        ld = bpy.data.lights.new(nm, 'AREA'); ld.energy = energy; ld.size = size; ld.color = col
        lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo); lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cam = bpy.data.objects.new("PrevCam", bpy.data.cameras.new("PrevCam")); sc.collection.objects.link(cam)
    cam.data.clip_start = 0.01; sc.camera = cam
    def shot(view, loc, tgt, lens, res=(1400, 900)):
        cam.location = loc; cam.data.lens = lens
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.filepath = os.path.join(SHOTS, f"{ASSET}_{view}.png")
        bpy.ops.render.render(write_still=True); print("preview:", sc.render.filepath)
    if STAGE.startswith("rug"):
        plane("PrevFloorBox", (-6, -6, -0.02), (6, 6, 0.0), floor)
        plane("PrevWallBox", (-6, 3.0, 0), (6, 3.1, 3), wall)
        area("Key", (-3.0, -2.5, 3.2), 420, 2.5, (0, 0, 0))
        area("Fill", (3.5, -1.0, 2.0), 140, 3.0, (0, 0, 0), (0.88, 0.92, 1.0))
        area("Graze", (0.0, 4.0, 0.6), 120, 3.0, (0, 0, 0))
        if STAGE == "rug_living":
            shot("overview", (-2.6, -3.6, 2.4), (0, 0, 0), 32)
            shot("top", (0, 0, 5.2), (0, 0.001, 0), 30, (1200, 900))
            shot("closeup", (-1.25, -1.45, 0.45), (-1.55, -1.15, 0.0), 40)
        else:
            shot("overview", (-1.6, -2.2, 1.6), (0, 0, 0), 32)
            shot("top", (0, 0, 3.6), (0, 0.001, 0), 30, (1400, 700))
            shot("closeup", (-0.65, -0.70, 0.40), (-0.92, -0.38, 0.0), 40)
    else:
        W, H = {"painting_a": (1.2, 0.9), "painting_b": (0.9, 1.2), "painting_c": (1.6, 0.6)}[STAGE]
        plane("PrevWallBox", (-4, 0.0, -2), (4, 0.1, 2), wall)
        plane("PrevFloorBox", (-4, -4, -1.6), (4, 0.1, -1.58), floor)
        area("Wash", (0.0, -1.2, 1.6), 80, 1.5, (0, 0, 0))
        area("Room", (-2.5, -3.0, 0.2), 100, 3.0, (0, 0, 0), (0.9, 0.93, 1.0))
        shot("front", (0, -2.2 - 0.6 * max(W, H), 0.0), (0, 0, 0), 45, (1400, 1000))
        shot("threequarter", (1.6, -1.9, 0.15), (0, 0, 0), 40, (1400, 1000))
        shot("closeup", (-W / 2 + 0.15, -0.45, H / 2 - 0.05), (-W / 2 + 0.05, 0, H / 2 - 0.12), 40, (1400, 1000))


if PREVIEW: preview()
