"""Blocky (voxel-style) 3D characters drawn with a tiny box renderer (no GPU).

Characters: ashu, professor, riya, bhaiya, uncle, rocky.  Moods: happy, shock, sad, think, explain, angry.
Props: coin, phone, bag, card, none.  Rendered with perspective, 3 shaded faces per box, painter's order.
"""
import math
import numpy as np, cv2

SKIN = (214, 164, 122); SKIN2 = (196, 146, 106)
C = dict(black=(28, 28, 30), white=(236, 236, 236), grey=(140, 144, 150), dgrey=(70, 72, 78), brown=(110, 72, 44),
         jeans=(44, 70, 120), blue=(52, 110, 205), blue2=(98, 152, 235), pink=(232, 96, 130), cream=(238, 226, 200),
         yellow=(240, 190, 60), maroon=(128, 34, 48), gold=(255, 196, 60), green=(34, 180, 110), red=(230, 70, 80),
         lab=(244, 244, 246), shoe=(60, 40, 30), hair=(30, 24, 22), whair=(225, 225, 225), olive=(96, 110, 70))

# body plan (units ~ 1 = 1 voxel); y up, z toward camera. Each part: name, x, y, z, w, h, d, colour
def _base(shirt, pants, shoes=C["shoe"], skin=SKIN, sleeves=None, belly=0):
    sl = sleeves or shirt
    return [
        ("legL", -2.1, 0, -1, 1.9, 6, 2, pants), ("legR", 0.2, 0, -1, 1.9, 6, 2, pants),
        ("footL", -2.2, 0, -1.2, 2.1, 0.9, 2.8, shoes), ("footR", 0.1, 0, -1.2, 2.1, 0.9, 2.8, shoes),
        ("body", -2.4 - belly / 2, 6, -1.3 - belly / 2, 4.8 + belly, 6, 2.6 + belly, shirt),
        ("armL", -4.1 - belly / 2, 7.2, -0.9, 1.6, 4.8, 1.8, sl), ("armR", 2.5 + belly / 2, 7.2, -0.9, 1.6, 4.8, 1.8, sl),
        ("handL", -4.1 - belly / 2, 6.1, -0.9, 1.6, 1.2, 1.8, skin), ("handR", 2.5 + belly / 2, 6.1, -0.9, 1.6, 1.2, 1.8, skin),
        ("neck", -0.8, 12, -0.6, 1.6, 0.6, 1.2, SKIN2),
        ("head", -2.2, 12.5, -2.0, 4.4, 4.4, 4.0, skin),
    ]


def model(who):
    w = (who or "ashu").lower()
    if w == "professor":
        p = _base(C["lab"], C["grey"], sleeves=C["lab"])
        p += [("hairL", -2.4, 14.3, -1.6, 0.6, 1.6, 3.4, C["whair"]), ("hairR", 1.8, 14.3, -1.6, 0.6, 1.6, 3.4, C["whair"]),
              ("hairB", -2.3, 13.4, -2.2, 4.6, 3.0, 0.6, C["whair"]), ("beard", -1.6, 12.4, 1.9, 3.2, 1.5, 0.5, C["whair"]),
              ("glassL", -1.9, 14.6, 2.0, 1.5, 0.9, 0.3, C["black"]), ("glassR", 0.4, 14.6, 2.0, 1.5, 0.9, 0.3, C["black"]),
              ("tie", -0.4, 8.5, 1.35, 0.8, 3.2, 0.2, C["maroon"])]
    elif w == "riya":
        p = _base(C["pink"], C["cream"], shoes=C["white"], sleeves=C["pink"])
        p += [("hairT", -2.4, 16.6, -2.2, 4.8, 0.7, 4.3, C["hair"]), ("hairB", -2.4, 12.6, -2.3, 4.8, 4.6, 0.7, C["hair"]),
              ("hairL", -2.5, 13.6, -2.2, 0.5, 3.4, 3.6, C["hair"]), ("hairR", 2.0, 13.6, -2.2, 0.5, 3.4, 3.6, C["hair"]),
              ("pony", -0.8, 11.0, -3.6, 1.6, 4.6, 1.4, C["hair"]), ("fringe", -2.2, 16.2, 1.6, 4.4, 0.7, 0.5, C["hair"])]
    elif w == "bhaiya":
        p = _base(C["yellow"], C["white"], sleeves=C["yellow"])
        p += [("hairT", -2.3, 16.6, -2.1, 4.6, 0.6, 4.2, C["hair"]), ("hairB", -2.3, 13.6, -2.2, 4.6, 3.2, 0.6, C["hair"]),
              ("mous", -1.2, 13.25, 2.0, 2.4, 0.5, 0.3, C["hair"]), ("towel", -2.6, 10.6, -1.5, 5.2, 0.8, 3.0, C["red"])]
    elif w == "uncle":
        p = _base(C["white"], C["white"], shoes=C["brown"], belly=1.0, sleeves=C["white"])
        p += [("hairT", -2.3, 16.6, -2.1, 4.6, 0.5, 4.2, C["grey"]), ("hairB", -2.3, 13.6, -2.2, 4.6, 3.2, 0.6, C["grey"]),
              ("mous", -1.4, 13.25, 2.0, 2.8, 0.6, 0.3, C["grey"]),
              ("glassL", -1.9, 14.6, 2.0, 1.5, 0.9, 0.3, C["brown"]), ("glassR", 0.4, 14.6, 2.0, 1.5, 0.9, 0.3, C["brown"]),
              ("vest", -2.95, 7.5, 1.6, 5.9, 4.5, 0.2, C["olive"])]
    elif w == "rocky":
        p = _base(C["black"], C["jeans"], shoes=C["white"], sleeves=C["black"])
        p += [("tee", -1.2, 7.2, 1.32, 2.4, 4.6, 0.2, C["white"]),
              ("spk1", -2.3, 16.8, -2.0, 1.4, 1.2, 4.0, C["hair"]), ("spk2", -0.7, 16.8, -2.0, 1.4, 1.6, 4.0, C["hair"]),
              ("spk3", 0.9, 16.8, -2.0, 1.4, 1.1, 4.0, C["hair"]), ("hairB", -2.3, 13.6, -2.2, 4.6, 3.4, 0.6, C["hair"]),
              ("shades", -2.0, 14.4, 2.0, 4.0, 1.1, 0.35, C["black"])]
    else:  # ashu: young man, blue checked shirt, jeans
        p = _base(C["blue"], C["jeans"], sleeves=C["blue"])
        p += [("hairT", -2.4, 16.5, -2.2, 4.8, 0.9, 4.3, C["hair"]), ("hairB", -2.4, 13.4, -2.3, 4.8, 3.8, 0.7, C["hair"]),
              ("fringe", -2.3, 16.1, 1.6, 3.2, 0.8, 0.5, C["hair"]), ("collar", -1.6, 11.4, 1.3, 3.2, 0.6, 0.25, C["white"]),
              ("chk1", -2.4, 9.0, 1.31, 4.8, 0.35, 0.1, C["blue2"]), ("chk2", -2.4, 7.4, 1.31, 4.8, 0.35, 0.1, C["blue2"]),
              ("chk3", -1.0, 6.0, 1.31, 0.35, 6.0, 0.1, C["blue2"]), ("chk4", 0.7, 6.0, 1.31, 0.35, 6.0, 0.1, C["blue2"])]
    return p


def face_parts(mood, t, blink):
    """Eyes, brows, mouth on the head front (z = 2.0)."""
    z = 2.0; out = []
    eh = 0.15 if blink else (1.4 if mood == "shock" else 1.0)
    ey = 14.5 - (eh - 0.9) / 2
    out += [("eyeL", -1.6, ey, z, 0.9, eh, 0.2, C["black"]), ("eyeR", 0.7, ey, z, 0.9, eh, 0.2, C["black"])]
    by = 15.7 if mood in ("shock", "happy") else 15.5
    if mood == "angry":
        out += [("browL", -1.7, 15.5, z, 1.2, 0.35, 0.12, C["hair"]), ("browR", 0.5, 15.5, z, 1.2, 0.35, 0.12, C["hair"])]
    elif mood in ("sad", "think"):
        out += [("browL", -1.7, by, z, 1.1, 0.3, 0.12, C["hair"]), ("browR", 0.6, by + (0.3 if mood == "think" else 0), z, 1.1, 0.3, 0.12, C["hair"])]
    else:
        out += [("browL", -1.7, by, z, 1.1, 0.3, 0.12, C["hair"]), ("browR", 0.6, by, z, 1.1, 0.3, 0.12, C["hair"])]
    if mood == "shock":
        out.append(("mouth", -0.6, 12.9, z, 1.2, 1.1, 0.12, (90, 30, 30)))
    elif mood == "sad":
        out.append(("mouth", -0.8, 13.0, z, 1.6, 0.3, 0.12, (90, 30, 30)))
    elif mood == "explain":
        o = 0.25 + 0.35 * abs(math.sin(t * 9))
        out.append(("mouth", -0.7, 13.3 - o / 2, z, 1.4, o, 0.12, (110, 40, 40)))
    else:  # happy / think / angry
        out.append(("mouth", -1.0, 13.0, z, 2.0, 0.5 if mood == "happy" else 0.3, 0.12, (110, 40, 40)))
    return out


def prop_parts(prop, t):
    """Held in the right hand (x≈3.3, y≈6.5)."""
    if prop == "coin":
        return [("coin", 2.3, 4.0, 1.0, 2.6, 2.6, 0.5, C["gold"])]
    if prop == "phone":
        return [("phone", 2.6, 5.0, 1.0, 1.6, 2.8, 0.3, C["black"]), ("screen", 2.75, 5.2, 1.31, 1.3, 2.3, 0.05, (90, 190, 255))]
    if prop == "bag":
        return [("bag", 2.0, 2.4, -0.2, 3.2, 3.2, 2.6, (190, 150, 90)), ("knot", 2.9, 5.6, 0.6, 1.4, 0.8, 1.0, (150, 110, 60))]
    if prop == "card":
        return [("card", 2.4, 5.4, 1.0, 3.0, 1.9, 0.2, (40, 40, 60)), ("chip", 2.7, 6.3, 1.21, 0.7, 0.5, 0.05, C["gold"])]
    return []


def _pose(name, mood, t, ph):
    """Per-part transform: (dx, dy, rot_x about shoulder)."""
    sw = math.sin(t * 2.2 + ph)
    if name.startswith(("armR", "handR")):
        if mood in ("explain", "happy"):
            return -0.9 - 0.25 * math.sin(t * 4 + ph)
        if mood == "think":
            return -2.2
        if mood == "shock":
            return -2.6
        return 0.05 * sw
    if name.startswith(("armL", "handL")):
        if mood == "shock":
            return -2.6
        if mood == "happy":
            return -0.5 + 0.2 * math.sin(t * 4 + 1)
        return -0.05 * sw
    return 0.0


def _boxes(who, mood, prop, t, ph):
    parts = model(who) + face_parts(mood, t, (t * 1.3 + ph) % 3.1 < 0.12)
    held = prop_parts(prop, t)
    bob = {"happy": 0.5 * abs(math.sin(t * 5 + ph)), "shock": 0.9 * max(0, math.sin(min(t, 0.6) * 5.2)),
           "sad": -0.4}.get(mood, 0.15 * math.sin(t * 2 + ph))
    out = []
    for (n, x, y, z, w, h, d, c) in parts + held:
        ang = _pose(n, mood, t, ph)
        if n in ("coin", "phone", "screen", "bag", "knot", "card", "chip"):
            ang = _pose("armR", mood, t, ph)
        lean = 0.0
        if n not in ("legL", "legR", "footL", "footR"):
            y = y + bob
            if mood == "sad":
                lean = 0.12
        out.append((n, x, y, z, w, h, d, c, ang, lean))
    return out


DECAL = ('eye', 'brow', 'mouth', 'glass', 'mous', 'beard', 'shades', 'screen', 'chk', 'tee', 'collar', 'tie', 'vest', 'chip', 'fringe', 'towel')


def _rotx(p, ang, cy, cz):
    y, z = p[1] - cy, p[2] - cz
    ca, sa = math.cos(ang), math.sin(ang)
    return (p[0], cy + y * ca - z * sa, cz + y * sa + z * ca)


def char_boxes(who="ashu", mood="happy", prop="", t=0.0, ph=0.0, ox=0.0, oy=0.0, oz=0.0):
    return [(n, x + ox, y + oy, z + oz, w, h, d, c, a, l) for (n, x, y, z, w, h, d, c, a, l) in _boxes(who, mood, prop, t, ph)]


def draw(canvas, who="ashu", mood="happy", prop="", t=0.0, cx=540, base_y=1150, scale=38.0, yaw=0.0, ph=0.0, alpha=1.0):
    """Draw one character onto canvas (H,W,3 uint8, modified in place). base_y = screen y of the feet."""
    return draw_boxes(canvas, _boxes(who, mood, prop, t, ph), cx, base_y, scale, yaw, alpha)


def box_corners(b):
    n, x, y, z, w, h, d, c, ang, lean = b
    corners = [(x + a * w, y + bb * h, z + e * d) for a in (0, 1) for bb in (0, 1) for e in (0, 1)]
    if ang:
        corners = [_rotx(q, ang, 11.8, z + d / 2) for q in corners]
    if lean:
        corners = [_rotx(q, lean, 6.0, 0.0) for q in corners]
    return corners


def draw_boxes(canvas, boxes, cx=540, base_y=1150, scale=38.0, yaw=0.0, alpha=1.0, cam_h=13.0, pitch=13, panels=(), shadow=True, ground=None):
    """boxes: (name, x, y, z, w, h, d, colour, rot_x, lean). Real 3D (three.js) when available, else CPU painter."""
    from . import gl
    if boxes and gl.available():
        # decals (eyes, vest, tie...) sit on another box's face: puff them out a hair so they never z-fight
        def puff(b):
            if b[0].startswith(DECAL):
                e = 0.06
                return (b[0], b[1] - e, b[2] - e, b[3] - e, b[4] + 2 * e, b[5] + 2 * e, b[6] + 2 * e, b[7], b[8], b[9])
            return b
        boxes = [puff(b) for b in boxes]
        return gl.render(canvas, [box_corners(b) for b in boxes], [b[7] for b in boxes], [b[0] for b in boxes],
                         cx, base_y, scale, yaw, cam_h, pitch, panels=panels, alpha=alpha, shadow=shadow, ground=ground)
    faces = []
    cyw, syw = math.cos(yaw), math.sin(yaw)
    D = 62.0; F = 62.0; pit = math.radians(pitch)
    cp, sp_ = math.cos(pit), math.sin(pit)

    def cam(p):
        x, y, z = p
        x2 = x * cyw + z * syw; z2 = -x * syw + z * cyw
        y2 = y - cam_h; zc = D - z2          # camera looks toward -z from +D
        yc = y2 * cp + zc * sp_ * 0 - 0       # keep simple: pitch applied below
        # pitch: rotate around x so the camera looks slightly down
        yy = y2 * cp - (zc) * sp_ * -1 * 0
        return x2, y2, zc

    def to_screen(c3):
        x2, y2, zc = c3
        # rotate (y, zc) by pitch: camera above, looking down
        yr = y2 * cp - zc * sp_ * 0
        yv = y2 * cp + (zc - D) * 0
        yd = y2 * cp + zc * sp_ - D * sp_
        zd = zc * cp - y2 * sp_ + 0
        return cx + F * x2 / zd * scale, base_y - (cam_h + F * yd / zd) * scale, zd

    L = np.array([0.45, 0.75, 0.5]); L = L / np.linalg.norm(L)
    eye = np.array([0.0, cam_h + D * math.tan(pit), D])
    quads = {(0, 2, 3, 1): (-1, 0, 0), (4, 5, 7, 6): (1, 0, 0), (0, 1, 5, 4): (0, 0, -1), (2, 6, 7, 3): (0, 0, 1),
             (0, 4, 6, 2): (0, -1, 0), (1, 3, 7, 5): (0, 1, 0)}
    for (n, x, y, z, w, h, d, c, ang, lean) in boxes:
        corners = [(x + a * w, y + b * h, z + e * d) for a in (0, 1) for b in (0, 1) for e in (0, 1)]
        if ang:
            sh_y, sh_z = 11.8, z + d / 2
            corners = [_rotx(q, ang, sh_y, sh_z) for q in corners]
        if lean:
            corners = [_rotx(q, lean, 6.0, 0.0) for q in corners]
        wc = [(q[0] * cyw + q[2] * syw, q[1], -q[0] * syw + q[2] * cyw) for q in corners]
        pc = [to_screen((q[0], q[1] - cam_h, D - q[2])) for q in wc]
        for q, nrm in quads.items():
            nx, ny, nz = nrm
            if ang:
                ca, sa = math.cos(ang), math.sin(ang); ny, nz = ny * ca - nz * sa, ny * sa + nz * ca
            if lean:
                ca, sa = math.cos(lean), math.sin(lean); ny, nz = ny * ca - nz * sa, ny * sa + nz * ca
            nxr = nx * cyw + nz * syw; nzr = -nx * syw + nz * cyw
            ctr = np.mean([wc[i] for i in q], axis=0)
            v = eye - ctr
            if nxr * v[0] + ny * v[1] + nzr * v[2] <= 0:
                continue
            shade = 0.55 + 0.45 * max(0.0, nxr * L[0] + ny * L[1] + nzr * L[2])
            col = tuple(int(min(255, ch * shade)) for ch in c)
            pts = np.array([[pc[i][0], pc[i][1]] for i in q], np.float32)
            depth = np.linalg.norm(eye - ctr) - (0.8 if n.startswith(DECAL) else 0)
            faces.append((-depth, pts, col))
    faces.sort(key=lambda f: f[0])
    if alpha < 1:
        layer = canvas.copy()
    else:
        layer = canvas
    for _, pts, col in faces:
        cv2.fillConvexPoly(layer, np.round(pts * 4).astype(np.int32), col[::-1] if False else col, cv2.LINE_AA, shift=2)
    if alpha < 1:
        cv2.addWeighted(layer, alpha, canvas, 1 - alpha, 0, dst=canvas)
    return canvas


SAND = (200, 146, 92)


def gl_on():
    from . import gl
    return gl.available()


def platform(canvas, cx, y, rx=230, color=(34, 197, 120), a=1.0):
    if gl_on():
        return  # real ground instead of the flat ring
    ov = canvas.copy()
    cv2.ellipse(ov, (int(cx), int(y)), (int(rx), int(rx * 0.22)), 0, 0, 360, (30, 31, 35), -1, cv2.LINE_AA)
    cv2.ellipse(ov, (int(cx), int(y)), (int(rx), int(rx * 0.22)), 0, 0, 360, color, 4, cv2.LINE_AA)
    cv2.addWeighted(ov, a, canvas, 1 - a, 0, dst=canvas)
